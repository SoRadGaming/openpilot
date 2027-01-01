"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(NSW-ZONES): the builder CLI end to end on synthetic GeoJSON + schoolzones.zip: the three published files,
the manifest the device verifies, and every gate that must stop a publish.

Contains data from Transport for NSW, CC BY 4.0, modified. (The fixtures here are synthetic.)
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

from openpilot.sunnypilot.mapd.nsw_zones import build_index as bi
from openpilot.sunnypilot.mapd.nsw_zones import index as nzi
from openpilot.sunnypilot.mapd.nsw_zones.tests.synth import feat, school_rec

FEATS = [
  feat([(0, 0), (500, 0)], 60, 'Ordinary Permanent'),
  feat([(500, 0), (1000, 0)], 80, 'Ordinary Permanent'),
  feat([(0, 50), (1000, 50)], 50),
  feat([(200, 0), (300, 0)], 40, 'School'),
  feat([(0, -300), (1000, -300)], 90, 'Variable', 'One Way'),
  feat([(0, -300), (1000, -300)], 80, 'Ordinary Permanent'),
]


class TestBuilderCli(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.mkdtemp(prefix='nswz_build_')
    self.gj = os.path.join(self.tmp, 'speed_zones.geojson')
    self.write_geojson(FEATS)
    self.zip = os.path.join(self.tmp, 'schoolzones.zip')
    with zipfile.ZipFile(self.zip, 'w') as z:
      recs = [{'generated': '2026-09-07T00:00:00'}, school_rec(111, 'CLI TEST SCHOOL', 180, 320, -15, 15)]
      z.writestr('SchoolZones.json', json.dumps(recs))
    self.out = os.path.join(self.tmp, 'out')

  def tearDown(self):
    shutil.rmtree(self.tmp, ignore_errors=True)

  def write_geojson(self, feats):
    with open(self.gj, 'w', encoding='utf-8') as f:
      json.dump({'type': 'FeatureCollection', 'features': feats}, f)

  def main(self, *extra, today='2026-09-29'):
    argv = [
      '--speedzones',
      self.gj,
      '--schoolzones',
      self.zip,
      '--out',
      self.out,
      '--min-base-parts',
      '1',
      '--min-schools',
      '1',
      '--self-test-points',
      '20',
      '--today',
      today,
      *extra,
    ]
    with contextlib.redirect_stdout(io.StringIO()):
      return bi.main(argv)

  def test_build_writes_the_three_files_and_they_verify(self):
    self.assertEqual(self.main('--data-version', '2026-09-29'), 0)
    for n in (nzi.INDEX_NAME, nzi.MANIFEST_NAME, nzi.ATTRIBUTION_NAME, 'build_report.json'):
      self.assertTrue(os.path.exists(os.path.join(self.out, n)), n)
    with open(os.path.join(self.out, nzi.MANIFEST_NAME), encoding='utf-8') as f:
      man = json.load(f)
    for k in nzi.MANIFEST_REQUIRED + ('feature_count', 'calendar_coverage', 'sources', 'gates'):
      self.assertTrue((k) in (man))
    self.assertEqual(man['format_version'], nzi.FORMAT_VERSION)
    self.assertEqual(man['feature_count'], len(FEATS))
    self.assertTrue(man['gates']['passed'])
    self.assertNotIn(self.tmp, json.dumps(man))  # no local paths are published
    info = nzi.verify_index(os.path.join(self.out, nzi.INDEX_NAME), os.path.join(self.out, nzi.MANIFEST_NAME))
    self.assertEqual(info.data_version, '2026-09-29')
    with open(os.path.join(self.out, nzi.ATTRIBUTION_NAME), encoding='utf-8') as f:
      txt = f.read()
    self.assertTrue(('Contains data from Transport for NSW (Speed Zones, School Zones), licensed CC BY 4.0.') in (txt))
    self.assertTrue(('Not endorsed by Transport for NSW.') in (txt))
    a = nzi.load_index(os.path.join(self.out, nzi.INDEX_NAME))
    cal = json.loads(bytes(a['calendar_json']).decode('utf-8'))
    self.assertEqual(cal['format'], 'nsw_school_days')
    self.assertEqual(nzi.read_meta(a)['data_version'], '2026-09-29')

  def test_previous_manifest_feature_count_gate(self):
    prev = os.path.join(self.tmp, 'prev.json')
    with open(prev, 'w') as f:
      json.dump({'feature_count': len(FEATS)}, f)
    self.assertEqual(self.main('--previous-manifest', prev), 0)
    with open(prev, 'w') as f:
      json.dump({'feature_count': 1000}, f)
    shutil.rmtree(self.out)
    self.assertEqual(self.main('--previous-manifest', prev), 2)
    self.assertFalse(os.path.exists(os.path.join(self.out, nzi.INDEX_NAME)))  # nothing to publish
    with open(os.path.join(self.out, 'build_report.json'), encoding='utf-8') as f:
      rep = json.load(f)
    self.assertFalse(rep['gates']['passed'])
    self.assertTrue(('feature count') in (' '.join(rep['gates']['failures'])))
    with open(prev, 'w') as f:
      f.write('garbage')
    self.assertEqual(self.main('--previous-manifest', prev), 2)

  def test_review_gates_stop_a_raise_until_a_person_allows_it(self):
    """Changes that could RAISE a published limit (SLA follows a new limit >= 80 by itself) or drop school zones fail
    the automatic publish; --allow-review (the Action's manual force) lets them through, recorded in the manifest."""
    self.assertEqual(self.main('--data-version', '2026-09-22'), 0)
    prev = os.path.join(self.tmp, 'prev')
    shutil.copytree(self.out, prev)
    shutil.rmtree(self.out)
    pm, pi = os.path.join(prev, nzi.MANIFEST_NAME), os.path.join(prev, nzi.INDEX_NAME)

    def run(feats, *extra):
      self.write_geojson(feats)
      shutil.rmtree(self.out, ignore_errors=True)
      rc = self.main('--previous-manifest', pm, '--previous-index', pi, *extra)
      with open(os.path.join(self.out, 'build_report.json'), encoding='utf-8') as f:
        return rc, json.load(f)

    rc, rep = run(FEATS)
    self.assertEqual(rc, 0, rep['gates'])
    self.assertEqual(rep['review']['limit_diff']['raised_km'], 0.0)
    # a small raise below 90: reported, not blocked
    small = [feat([(0, 0), (500, 0)], 70, 'Ordinary Permanent')] + FEATS[1:]
    rc, rep = run(small)
    self.assertEqual(rc, 0, rep['gates'])
    self.assertAlmostEqual(rep['review']['limit_diff']['raised_km'], 0.5, delta=0.01)
    # a raise to 90+: blocked, nothing written ...
    fast = FEATS[:1] + [feat([(500, 0), (1000, 0)], 90, 'Ordinary Permanent')] + FEATS[2:]
    rc, rep = run(fast)
    self.assertEqual(rc, 2)
    self.assertFalse(os.path.exists(os.path.join(self.out, nzi.INDEX_NAME)))
    self.assertTrue(any(g.startswith(bi.REVIEW) and '90+' in g for g in rep['gates']['failures']), rep['gates'])
    # ... unless a person allowed it
    rc, rep = run(fast, '--allow-review')
    self.assertEqual(rc, 0)
    with open(os.path.join(self.out, nzi.MANIFEST_NAME), encoding='utf-8') as f:
      man = json.load(f)
    self.assertTrue(man['review']['allowed_by_hand'] and man['review']['flagged'])
    self.assertGreater(man['review']['raised_fast_km'], 0.4)
    # a new Variable line (the owner's rule publishes it over the static zone below): blocked
    rc, rep = run(FEATS + [feat([(0, 50), (1000, 50)], 60, 'Variable')])
    self.assertEqual(rc, 2)
    self.assertTrue(any('Variable lines 1 -> 2' in g for g in rep['gates']['failures']), rep['gates'])
    # School lines halved: blocked
    rc, rep = run([f for f in FEATS if f['properties']['Type'] != 'School'])
    self.assertEqual(rc, 2)
    self.assertTrue(any('School lines 1 -> 0' in g for g in rep['gates']['failures']), rep['gates'])

  def test_limit_diff_matches_lines_by_geometry(self):
    B0 = bi.build_arrays(FEATS, [school_rec(111, 'X', 180, 320, -15, 15)], 1.0, log=lambda s: None, data_version='a')
    moved = FEATS[:2] + [feat([(0, 55), (1000, 55)], 90)] + FEATS[3:]  # the 50 street re-drawn 5 m away, now 90
    B1 = bi.build_arrays(moved, [school_rec(111, 'X', 180, 320, -15, 15)], 1.0, log=lambda s: None, data_version='b')
    d = bi.limit_diff(B0['arrays'], B1['arrays'])
    self.assertEqual(d['raised_km'], 0.0)  # not the same geometry: a new line ...
    self.assertAlmostEqual(d['new_fast_km'], 1.0, delta=0.01)  # ... counted as new 90+ km
    d = bi.limit_diff(B0['arrays'], B0['arrays'])
    self.assertEqual((d['raised_km'], d['new_km'], d['lowered_km']), (0.0, 0.0, 0.0))

  def redrawn(self, before, after):
    """The limit diff of two sets of features and the gate's findings on it."""
    rec = [school_rec(111, 'X', 180, 320, -15, 15)]
    B0 = bi.build_arrays(before, rec, 1.0, log=lambda s: None, data_version='a')
    B1 = bi.build_arrays(after, rec, 1.0, log=lambda s: None, data_version='b')
    p = os.path.join(self.tmp, 'before.npz')
    bi.write_index(B0['arrays'], p)
    return bi.limit_raise_gates(p, B1['arrays'])

  def test_a_road_drawn_again_at_the_same_limit_is_no_finding(self):
    """60 km of a 100 road split up, shifted, drawn the other way and with more points: the old gate called all of it new
    90+ km/h lines and stopped nine weekly publishes (2026-10..12)."""
    old = [feat([(0, 0), (60000, 0)], 100), feat([(0, 0), (0, 900)], 50)]
    new = [
      feat([(x, 6 + (x // 100 % 2)) for x in range(0, 25001, 100)], 100),
      feat([(x, -7) for x in range(60000, 24999, -500)], 100),
      feat([(4, 0), (4, 900)], 50),
    ]
    fails, d = self.redrawn(old, new)
    self.assertEqual(fails, [])
    self.assertGreater(d['new_fast_km'], bi.REVIEW_NEW_FAST_KM)  # what the old gate looked at
    r = d['redrawn']
    self.assertAlmostEqual(r['same_fast_km'], 60.0, delta=0.1)
    self.assertEqual((r['raised_km'], r['lowered_km'], r['new_road_km']), (0.0, 0.0, 0.0))
    self.assertAlmostEqual(r['offset_median_m'], 7.0, delta=0.5)

  def test_a_raise_on_a_line_drawn_again_is_found(self):
    old = [feat([(0, 0), (5000, 0)], 80), feat([(5000, 0), (9000, 0)], 100)]
    # the 100 zone starts 260 m earlier: the lines differ in shape, so only the position shows it
    fails, d = self.redrawn(old, [feat([(0, 2), (4740, 2)], 80), feat([(4740, 2), (9000, 2)], 100)])
    self.assertEqual(d['raised_km'], 0.0)
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 0.26, delta=0.021)
    self.assertTrue(any('raised to 90+' in f for f in fails), fails)
    ex = d['redrawn']['raised_examples']
    self.assertEqual([(x['from'], x['to']) for x in ex], [(80, 100)])
    # 60 m earlier: the change point moved, reported and not blocked
    fails, d = self.redrawn(old, [feat([(0, 2), (4940, 2)], 80), feat([(4940, 2), (9000, 2)], 100)])
    self.assertEqual(fails, [])
    self.assertAlmostEqual(d['redrawn']['edge_fast_km'], 0.06, delta=0.021)
    # the whole road raised, in pieces each too short to count alone
    fails, d = self.redrawn(old, [feat([(x, 2), (x + 80, 2)], 100) for x in range(0, 5000, 80)] + old[1:])
    self.assertTrue(any('raised to 90+' in f for f in fails), fails)
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 5.0, delta=0.05)
    # lowered: reported only
    fails, d = self.redrawn(old, [feat([(0, 2), (9000, 2)], 80)])
    self.assertEqual(fails, [])
    self.assertAlmostEqual(d['redrawn']['lowered_km'], 4.0, delta=0.03)

  def test_a_raise_beside_or_across_a_fast_road_is_not_hidden_by_it(self):
    main, side, cross = feat([(0, 0), (3000, 0)], 100), feat([(0, 12), (3000, 12)], 50), feat([(1490, -900), (1490, 900)], 60)
    moved = [feat([(0, 2), (1500, 2), (3000, 2)], 100), feat([(0, 13), (1500, 13), (3000, 13)], 50), feat([(1491, -900), (1491, 900)], 60)]
    fails, d = self.redrawn([main, side, cross], moved)
    self.assertEqual((fails, d['redrawn']['raised_km']), ([], 0.0))
    # moved 12 m, the slower road it crosses is nearer than its own old line: still not compared with it
    _, d = self.redrawn([main, cross], [feat([(0, 12), (1500, 12), (3000, 12)], 100), moved[2]])
    self.assertEqual((d['redrawn']['raised_km'], d['redrawn']['edge_km']), (0.0, 0.0))
    fails, d = self.redrawn([main, side, cross], [moved[0], feat([(0, 13), (1500, 13), (3000, 13)], 100), moved[2]])
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 3.0, delta=0.03)  # the service road
    self.assertTrue(fails)
    fails, d = self.redrawn([main, side, cross], moved[:2] + [feat([(1491, -900), (1491, 900)], 110)])
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 1.8, delta=0.03)  # the cross road, not compared with the main one
    # a second, faster line on or close beside a road that is still there
    for y in (13, 22):
      fails, d = self.redrawn([side], [side, feat([(0, y), (1500, y), (3000, y)], 90)])
      self.assertTrue(any('raised to 90+' in f for f in fails), (y, fails))

  def test_a_raise_on_a_slow_road_that_stays_is_not_hidden_by_a_redrawn_fast_road_beside_it(self):
    main, side = feat([(0, 0), (3000, 0)], 100), feat([(0, 12), (3000, 12)], 50)
    again = feat([(0, 1), (1500, 1), (3000, 1)], 100)  # the old one is gone, 12 m from the slow road
    fails, _ = self.redrawn([main, side], [again, side])
    self.assertEqual(fails, [])
    fails, d = self.redrawn([main, side], [again, side, feat([(0, 13), (1400, 13), (3000, 13)], 100)])
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 3.0, delta=0.03)
    self.assertTrue(any('raised to 90+' in f for f in fails), fails)
    # nor by a fast line that stays and almost touches the one that was raised
    fast = feat([(0, 2), (3000, 2)], 100)
    fails, d = self.redrawn([feat([(0, 0), (3000, 0)], 50), fast], [feat([(0, 0.5), (3000, 0.5)], 100), fast])
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 3.0, delta=0.03)

  def test_a_one_way_line_turned_round_is_no_new_road(self):
    def one_way(pts, kph):
      f = feat(pts, kph)
      f['properties']['Direction'] = f['properties']['sz_direction'] = 'One Way'
      return f

    old = [one_way([(0, 0), (1000, 0)], 80)]
    fails, d = self.redrawn(old, [one_way([(1000, 0), (0, 0)], 80)])
    self.assertEqual((fails, d['redrawn']['new_road_km'], d['redrawn']['raised_km']), ([], 0.0, 0.0))
    fails, d = self.redrawn(old, [one_way([(1000, 0), (0, 0)], 100)])
    self.assertAlmostEqual(d['redrawn']['raised_fast_km'], 1.0, delta=0.02)
    self.assertTrue(fails)
    # the other carriageway stays: a new one-way line beside it is a road that was not there
    fails, d = self.redrawn(old, old + [one_way([(1000, 10), (0, 10)], 100)])
    self.assertAlmostEqual(d['redrawn']['new_road_fast_km'], 1.0, delta=0.02)

  def test_a_fast_road_crossing_at_a_flat_angle_does_not_break_a_raise_in_two(self):
    ramp, cross = feat([(0, 0), (130, 0)], 60), feat([(-400, -169.3), (530, 169.2)], 110)  # 20 deg, crosses at x = 65
    again = feat([(-400, -168.3), (530, 170.2)], 110)
    fails, d = self.redrawn([ramp, cross], [feat([(0, 0), (60, 1.5), (130, 0)], 100), again])
    self.assertGreater(d['redrawn']['raised_fast_km'], 0.1)
    self.assertTrue(any('raised to 90+' in f for f in fails), fails)
    self.assertEqual(len(d['redrawn']['raised_examples']), 1)

  def test_raises_below_90_and_short_pieces_add_up(self):
    old = [feat([(0, 400 * i), (5000, 400 * i)], 50) for i in range(5)]
    fails, d = self.redrawn(old, [feat([(0, 400 * i + 1), (5000, 400 * i + 1)], 60) for i in range(5)])
    self.assertEqual((d['raised_km'], d['redrawn']['raised_fast_km']), (0.0, 0.0))
    self.assertTrue(any('25.0 km of speed-zone lines now have a HIGHER limit' in f for f in fails), fails)
    # 90 places where the 100 zone starts 60 m earlier: each is no finding, 5.4 km of them together are
    for n, found in ((20, 0), (90, 1)):
      old = [f for i in range(n) for f in (feat([(0, 400 * i), (500, 400 * i)], 80), feat([(500, 400 * i), (900, 400 * i)], 100))]
      new = [f for i in range(n) for f in (feat([(0, 400 * i), (440, 400 * i)], 80), feat([(440, 400 * i), (900, 400 * i)], 100))]
      fails, d = self.redrawn(old, new)
      self.assertEqual((len(fails), d['redrawn']['raised_km']), (found, 0.0), fails)
    self.assertIn('short pieces', fails[0])

  def test_a_road_drawn_twice_is_not_called_lowered_when_it_is_drawn_again(self):
    old = [feat([(0, 0), (1000, 0)], 100), feat([(0, 0), (500, 0), (1000, 0)], 80, 'Variable')]
    new = [feat([(0, 1), (600, 1), (1000, 1)], 100), feat([(0, 1), (400, 1), (1000, 1)], 80, 'Variable')]
    fails, d = self.redrawn(old, new)
    self.assertEqual((fails, d['redrawn']['lowered_km'], d['redrawn']['raised_km']), ([], 0.0, 0.0))
    _, d = self.redrawn(old, [new[0], feat([(0, 1), (400, 1), (1000, 1)], 60, 'Variable')])
    self.assertAlmostEqual(d['redrawn']['lowered_km'], 1.0, delta=0.01)

  def test_a_school_zone_above_40_needs_a_person(self):
    before = [feat([(0, 0), (1000, 0)], 50), feat([(-10, 0), (10, 0)], 40, 'School')]
    self.assertEqual(self.redrawn(before, before)[0], [])
    fails, d = self.redrawn(before, [before[0], feat([(-10, 0), (10, 0)], 60, 'School')])
    self.assertEqual(d['school_above'], [0, 1])
    self.assertTrue(any('School lines or school zones above 40' in f for f in fails), fails)

  def test_a_road_moved_further_is_compared_with_the_line_that_went(self):
    for y, km in ((30, (3.0, 0.0)), (60, (0.0, 3.0))):  # 30 m: the same road drawn more exactly; 60 m: a new one
      _, d = self.redrawn([feat([(0, 0), (3000, 0)], 100)], [feat([(0, y), (1500, y), (3000, y)], 100)])
      r = d['redrawn']
      self.assertEqual((round(r['same_km'], 1), round(r['new_road_km'], 1)), km, y)

  def test_new_fast_roads_need_a_person_above_the_limit(self):
    old = [feat([(0, 0), (1000, 0)], 100)]
    fails, d = self.redrawn(old, old + [feat([(0, 300), (40000, 300)], 110)])
    self.assertEqual(fails, [])
    self.assertAlmostEqual(d['redrawn']['new_road_fast_km'], 40.0, delta=0.05)
    self.assertEqual([(x['to'], round(x['km'])) for x in d['redrawn']['new_road_examples']], [(110, 40)])  # listed all the same
    fails, d = self.redrawn(old, old + [feat([(0, 300), (52000, 300)], 110)])
    self.assertTrue(any('no road' in f for f in fails), fails)

  def test_only_an_index_held_back_for_review_is_kept_for_the_person_who_looks(self):
    self.assertEqual(self.main('--data-version', '2026-09-22'), 0)
    prev = os.path.join(self.tmp, 'prev')
    shutil.copytree(self.out, prev)
    pi = os.path.join(prev, nzi.INDEX_NAME)
    held = os.path.join(self.out, bi.REVIEW_DIR, nzi.INDEX_NAME)
    fast = FEATS[:1] + [feat([(500, 3), (750, 3), (1000, 3)], 100, 'Ordinary Permanent')] + FEATS[2:]
    self.write_geojson(fast)
    shutil.rmtree(self.out)
    self.assertEqual(self.main('--previous-index', pi), 2)
    self.assertEqual(sorted(os.listdir(self.out)), ['build_report.json', bi.REVIEW_DIR])  # no release file, no manifest
    self.assertIn(100, nzi.load_index(held)['b_part_speed'])
    with open(os.path.join(self.out, 'build_report.json'), encoding='utf-8') as f:
      rep = json.load(f)
    self.assertTrue(any('raised, re-drawn: Ordinary Permanent 80 -> 100' in m for m in rep['log']), rep['log'])
    # any other gate: nothing is kept
    self.write_geojson(fast + [feat([(0, 900), (100, 900)], 50, 'Hover Car Lane')])
    shutil.rmtree(self.out)
    self.assertEqual(self.main('--previous-index', pi), 2)
    self.assertEqual(os.listdir(self.out), ['build_report.json'])

  def test_feature_count_gate_function(self):
    self.assertTrue(bi.feature_count_gate(100, None)[0])
    tmp = os.path.join(self.tmp, 'p.json')
    for prev, ok in ((100, True), (104, True), (106, False), (94, False)):
      with open(tmp, 'w') as f:
        json.dump({'feature_count': prev}, f)
      self.assertEqual(bi.feature_count_gate(100, tmp)[0], ok, prev)

  def test_calendar_gate(self):
    ok, _cov, msg = bi.calendar_gate(__import__('datetime').date(2026, 9, 29))
    self.assertTrue(ok, msg)
    ok, _cov, msg = bi.calendar_gate(__import__('datetime').date(2028, 1, 20))
    self.assertFalse(ok)
    self.assertTrue(('update school_days.py') in (msg))
    self.assertEqual(self.main(today='2028-01-20'), 2)

  def test_unknown_values_fail(self):
    bad = FEATS + [feat([(0, 900), (100, 900)], 50, 'Hover Car Lane')]
    self.write_geojson(bad)
    self.assertEqual(self.main(), 2)
    bad = FEATS + [feat([(0, 900), (100, 900)], 50, 'Default', 'Sideways')]
    self.write_geojson(bad)
    self.assertEqual(self.main(), 2)
    f = feat([(0, 900), (100, 900)], 50)
    f['properties']['Speed'] = '500 km/h'
    self.write_geojson(FEATS + [f])
    self.assertEqual(self.main(), 2)

  def test_size_gates(self):
    with contextlib.redirect_stdout(io.StringIO()):
      rc = bi.main(['--speedzones', self.gj, '--schoolzones', self.zip, '--out', self.out, '--today', '2026-09-29', '--self-test-points', '20'])
    self.assertEqual(rc, 2)  # 6 lines, 1 school: far below the real-data sizes

  def test_not_a_feature_collection(self):
    with open(self.gj, 'w') as f:
      json.dump([1, 2, 3], f)
    with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
      self.main()

  def test_self_test_on_a_small_index(self):
    B = bi.build_arrays(FEATS, [school_rec(111, 'X', 180, 320, -15, 15)], 1.0, log=lambda s: None, data_version='t')
    p = os.path.join(self.tmp, 'x.npz')
    bi.write_index(B['arrays'], p)
    ok, rep = bi.self_test(B['arrays'], p, n=20, log=lambda s: None)
    self.assertTrue(ok, rep)
    self.assertEqual(rep['round_trip_mismatch'], [])
    # a file that does not decode to the arrays built fails
    B['arrays']['b_part_speed'] = B['arrays']['b_part_speed'] + np.uint8(1)
    ok, rep = bi.self_test(B['arrays'], p, n=5, log=lambda s: None)
    self.assertFalse(ok)
    self.assertTrue(('b_part_speed') in (rep['round_trip_mismatch']))

  def test_runs_standalone_without_openpilot(self):
    """The Action runs build_index.py from a sparse checkout: it must not need the openpilot package."""
    here = os.path.dirname(os.path.abspath(bi.__file__))
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    code = (
      'import sys, runpy; sys.modules["openpilot"] = None; '  # any "import openpilot..." now fails
      + f'sys.argv = ["build_index.py", "--speedzones", {self.gj!r}, "--schoolzones", {self.zip!r}, "--out", {self.out!r}, '
      + '"--min-base-parts", "1", "--min-schools", "1", "--self-test-points", "10", "--today", "2026-09-29"]; '
      + f'runpy.run_path({os.path.join(here, "build_index.py")!r}, run_name="__main__")'
    )
    r = subprocess.run([sys.executable, '-c', code], cwd=self.tmp, env=env, capture_output=True, text=True, timeout=300)
    self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
    self.assertTrue(os.path.exists(os.path.join(self.out, nzi.INDEX_NAME)))


if __name__ == '__main__':
  unittest.main()
