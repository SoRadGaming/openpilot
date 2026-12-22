"""
FORK(HONDA_ACCORD_9G_AU): radard's clutter guard (elesys_radar_guard.py), on logged frames.

fixtures/elesys_radar_guard_frames.json.gz holds seven windows of this car's drives (by route): per
modelV2 frame, the radar points this tree's RadarInterface decodes from the logged bus-1 CAN at the true 1/64 m/s
REL_SPEED scale, whether they are a new radar update (the radar reports at 10 Hz, radard runs at 20 Hz), the logged
modelV2 leads and model speed, and the carState speed, in the order radard saw them. Each window starts about 2 s early
so radard's lead-prob filter and tracks are warm. The same frames go through radard twice: as HONDA_ACCORD_9G_AU (guard
on) and as HONDA_ACCORD, another Nidec Honda (guard off: upstream's radard exactly). The windows pin what the guard must
remove (10f near range, c8, the 07 speed spike) or keep (c0, 10f creeping, c9), and what it knowingly gives up (06 at
night, where it holds the plan instead of braking), so a later change to the thresholds shows up here either way.

The fixture is stored by column, to stay under CI's 120 KB file limit, and load_windows() decodes it to the logged
values exactly: times in whole ms, the speeds and the model's leads as the shortest text of their float32 value, the
radar points as [trackId, dRel x 128, yRel x 128, vRel x 64] (the DBC's 1/128 m and 1/64 m/s steps), stored on the first
frame and on each new radar update only (radard sees the last update again in between).

fixtures/elesys_long_range_frames.json.gz holds, in the same format, the windows for the guard's long-range rule
(long_range_track()): the stopped car on route 143 that it must take, and drives where it must not (c8 and c9, a
moving car radard matches; 0e1, a moving car radard set aside on range, with clutter short of it).
"""
import gzip
import json
import math
import os
import unittest
from collections import defaultdict
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import numpy as np

from openpilot.cereal import custom, log, messaging
from opendbc.car.structs import car
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls import radard
from openpilot.selfdrive.controls.lib.drive_helpers import CONTROL_N, get_accel_from_plan, should_stop
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib import long_mpc
from openpilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlanner
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib import elesys_radar_guard as guard
from openpilot.sunnypilot.selfdrive.controls.lib import held_lead
from openpilot.sunnypilot.selfdrive.controls.lib.follow_time import get_t_follow
from openpilot.sunnypilot.selfdrive.controls.lib.stopping_tune import STOPPING_SPEED

FIXTURE = os.path.join(os.path.dirname(__file__), 'fixtures', 'elesys_radar_guard_frames.json.gz')
LONG_RANGE_FIXTURE = os.path.join(os.path.dirname(__file__), 'fixtures', 'elesys_long_range_frames.json.gz')


def _f32(x):
  return float(np.float32(x))  # the logged float32, from the shortest text that names it


def load_windows(path):
  """The fixture as frames: {window: {'route', 'radar_delay', 'frames': [{'t', 'v_ego', 'new_car_state', 'new_radar',
  'points', 'leads', 'model_v_ego'}]}}, each value exactly as logged."""
  with gzip.open(path, 'rt') as f:
    raw = json.load(f)
  assert raw['format'] == 2, raw['format']
  windows = {}
  for name, w in raw['windows'].items():
    ms = np.cumsum([w['t0_ms'], *w['dt_ms']])
    stored = iter(w['points'])
    frames, points = [], []
    for n, t_ms in enumerate(ms):
      new_radar = w['new_radar'][n] == '1'
      if n == 0 or new_radar:
        points = [[tid, d / 128, y / 128, v / 64] for tid, d, y, v in next(stored)]
      leads = [_f32(x) for x in w['leads'][n]]
      frames.append({'t': int(t_ms) / 1000, 'v_ego': _f32(w['v_ego'][n]), 'new_car_state': w['new_car_state'][n] == '1',
                     'new_radar': new_radar, 'points': points, 'leads': [leads[:8], leads[8:]],
                     'model_v_ego': _f32(w['model_v_ego'][n])})
    assert next(stored, None) is None, name
    windows[name] = {'route': w['route'], 'radar_delay': w['radar_delay'], 'frames': frames}
  return windows


WINDOWS = {**load_windows(FIXTURE), **load_windows(LONG_RANGE_FIXTURE)}

ELESYS = 'HONDA_ACCORD_9G_AU'
OTHER_HONDA = 'HONDA_ACCORD'


class _SubMaster(dict):
  def __init__(self):
    super().__init__()
    self.seen = defaultdict(bool)
    self.recv_frame = defaultdict(int)
    self.logMonoTime = defaultdict(int)

  def all_checks(self):
    return True


def _lead(x, x_std, y, y_std, v, v_std, a, prob):
  return SimpleNamespace(x=[x], xStd=[x_std], y=[y], yStd=[y_std], v=[v], vStd=[v_std], a=[a], prob=prob)


def _track(identifier, vLead, vLeadK=None, dRel=5.0):
  return SimpleNamespace(identifier=identifier, dRel=dRel, yRel=0.0, vLead=vLead, vLeadK=vLead if vLeadK is None else vLeadK)


class _Radar:
  """Feeds a guard as radard does: one radar update, then the same update again on the next radard frame."""
  def __init__(self, g):
    self.g = g
    self.frame = 0

  def update(self, tracks, v_ego=0.0):
    self.frame += 1
    for _ in range(2):
      self.g.update_tracks(tracks, self.frame, v_ego)


def car_params(fingerprint, brand='honda', op_long=True):
  # this car runs openpilot longitudinal; the long-range rule needs it (elesys_radar_guard.long_range_applies())
  return car.CarParams.new_message(brand=brand, carFingerprint=fingerprint, openpilotLongitudinalControl=op_long).as_reader()


def is_hold(r):
  """A held lead: marked as held, the refused track at the car's speed and the MPC's desired distance for it."""
  return (r.held and r.present and r.radar and abs(r.v_lead - r.v_ego) < 1e-6 and
          abs(r.d - (guard.STOP_DISTANCE + guard.HOLD_T_FOLLOW * r.v_ego)) < 1e-6)


def replay(window, fingerprint=ELESYS, op_long=True, sp_flags=0):
  """radard over one window. One row per frame: the camera lead, radard's filtered prob for it, and leadOne."""
  w = WINDOWS[window]
  rd = radard.RadarD(car_params(fingerprint, op_long=op_long), SimpleNamespace(flags=sp_flags), w['radar_delay'])
  sm = _SubMaster()
  rows = []
  for n, fr in enumerate(w['frames']):
    sm['carState'] = SimpleNamespace(vEgo=fr['v_ego'])
    if fr['new_car_state']:
      sm.recv_frame['carState'] += 1
    if fr['new_radar']:
      sm.recv_frame['radarTracks'] += 1
    sm['modelV2'] = SimpleNamespace(velocity=SimpleNamespace(x=[fr['model_v_ego']]),
                                    leadsV3=[_lead(*ld) for ld in fr['leads']])
    sm.seen['modelV2'] = True
    sm.logMonoTime['modelV2'] = n + 1
    points = [SimpleNamespace(trackId=i, dRel=d, yRel=y, vRel=v) for i, d, y, v in fr['points']]
    rd.update(cast(Any, sm), SimpleNamespace(points=points, errors={}))
    lo = rd.radar_state.leadOne
    cam = fr['leads'][0]
    cam_lead = sm['modelV2'].leadsV3[0]
    prob = rd.lead_prob_filters[0].x
    # the tracks the long-range rule's geometry takes on this frame, if its other gates are open (whatever radard did)
    far = rd.v_ego > guard.LR_V_EGO and prob >= guard.LR_PROB and guard.camera_distance(cam_lead) >= guard.LR_D_MIN
    agree = {c.identifier for c in rd.tracks.values() if guard.long_range_agrees(c, cam_lead)} if far else set()
    moving = {c.identifier for c in rd.tracks.values() if guard.long_range_moving_near(c, cam_lead)} if far else set()
    rows.append(SimpleNamespace(t=fr['t'], v_ego=fr['v_ego'], cam_d=cam[0] - radard.RADAR_TO_CAMERA, cam_v=cam[4],
                                cam_prob=prob, present=lo.present, radar=lo.radar,
                                held=held_lead.is_held(lo), d=lo.dRel, v_lead=lo.vLead,
                                track=held_lead.held_track_id(lo) if held_lead.is_held(lo) else lo.radarTrackId,
                                lr_agree=agree, lr_moving=moving))
  return rows


def between(rows, lo, hi):
  out = [r for r in rows if lo <= r.t <= hi]
  assert len(out), (lo, hi)
  return out


class TestGate(unittest.TestCase):
  def test_on_for_honda_elesys_only(self):
    self.assertIsInstance(radard.RadarD(car_params(ELESYS), SimpleNamespace(flags=0)).clutter_guard, guard.ElesysRadarGuard)
    self.assertIsNone(radard.RadarD(car_params(OTHER_HONDA), SimpleNamespace(flags=0)).clutter_guard)
    self.assertIsNone(radard.RadarD(car_params('TOYOTA_COROLLA_TSS2', 'toyota'), SimpleNamespace(flags=0)).clutter_guard)
    self.assertIsNone(radard.RadarD(car_params(ELESYS, 'toyota'), SimpleNamespace(flags=0)).clutter_guard)

  def test_the_long_range_rule_needs_openpilot_longitudinal_and_not_stock_acc_mode(self):
    # round 8 review: in stock ACC mode the rule could still change radarState and the planner's FCW, and selfdrived
    # raises the planner FCW alert whenever openpilot is enabled. It now has the re-entry ramp's gate
    from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP
    stock_acc = HondaFlagsSP.ELESYS_STOCK_ACC.value
    self.assertTrue(radard.RadarD(car_params(ELESYS), SimpleNamespace(flags=0)).long_range)
    self.assertFalse(radard.RadarD(car_params(ELESYS, op_long=False), SimpleNamespace(flags=0)).long_range)
    self.assertFalse(radard.RadarD(car_params(ELESYS), SimpleNamespace(flags=stock_acc)).long_range)
    self.assertFalse(radard.RadarD(car_params(OTHER_HONDA), SimpleNamespace(flags=0)).long_range)
    self.assertFalse(guard.long_range_applies(SimpleNamespace(), SimpleNamespace(flags=0)))   # never raises
    # the clutter guard itself stays on in stock ACC mode, as before round 8
    self.assertIsNotNone(radard.RadarD(car_params(ELESYS), SimpleNamespace(flags=stock_acc)).clutter_guard)
    # and on route 143's stopped car, stock ACC mode's radard is the guard without the rule
    def key(r):
      return r.present, r.radar, r.track, r.d, r.v_lead
    with mock.patch.object(guard, 'LR_FRAMES', 10 ** 6):
      plain = replay('stopped_car_143')
    self.assertEqual([key(r) for r in replay('stopped_car_143', sp_flags=stock_acc)], [key(r) for r in plain])
    self.assertEqual([key(r) for r in replay('stopped_car_143', op_long=False)], [key(r) for r in plain])

  def test_constants_are_radards_and_the_mpcs(self):
    self.assertEqual(guard.RADAR_TO_CAMERA, radard.RADAR_TO_CAMERA)
    self.assertEqual(guard.DT, DT_MDL)
    self.assertEqual(guard.STOP_DISTANCE, long_mpc.STOP_DISTANCE)
    personalities = log.LongitudinalPersonality.schema.enumerants.values()
    self.assertEqual(guard.HOLD_T_FOLLOW, min(long_mpc.get_T_FOLLOW(p) for p in personalities))
    # and the shortest of this car's (follow_time.py: relaxed kept at 1.75 s, sync1207)
    self.assertEqual(guard.HOLD_T_FOLLOW, min(get_t_follow(p, elesys=True) for p in personalities))

  def test_guard_off_is_upstream(self):
    # get_lead's default is upstream's path: the override and the match see every track
    lead = _lead(20.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 8.0, 1.0, 0.0, 0.9)
    trk = radard.Track(1, 0.0, radard.KalmanParams(radard.DT_MDL))
    trk.update(20.0, 0.0, -8.0, 0.0)
    cp_sp = cast(Any, SimpleNamespace(flags=0))
    got = radard.get_lead(8.0, True, {1: trk}, lead, 8.0, 0.9, car_params(OTHER_HONDA), cp_sp)
    self.assertTrue(got['radar'])


class TestThresholds(unittest.TestCase):
  def test_speed_tolerance_grows_with_camera_range(self):
    for d, tol in [(5, 3.0), (20, 3.0), (40, 6.0), (60, 9.0), (67, 10.0), (120, 10.0)]:
      lead = _lead(d + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 0.0, 1.0, 0.0, 1.0)
      self.assertAlmostEqual(guard.speed_tolerance(lead), tol, places=6, msg=d)

  def test_only_slow_tracks_slower_than_the_camera_are_rejected(self):
    lead = _lead(10.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 6.5, 1.0, 0.0, 1.0)
    self.assertFalse(guard.match_agrees(SimpleNamespace(vLead=0.2, dRel=10.0), lead))   # stationary, camera 6.3 faster
    self.assertTrue(guard.match_agrees(SimpleNamespace(vLead=3.6, dRel=10.0), lead))    # within 3 m/s
    self.assertTrue(guard.match_agrees(SimpleNamespace(vLead=3.0, dRel=10.0), lead))    # moving: upstream's
    slow_cam = _lead(10.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 0.3, 1.0, 0.0, 1.0)
    self.assertTrue(guard.match_agrees(SimpleNamespace(vLead=2.9, dRel=10.0), slow_cam))  # faster than the camera

  def test_override_needs_a_confident_camera_lead_that_agrees(self):
    trk = _track(1, vLead=0.1)
    near_stopped = _lead(5.8 + radard.RADAR_TO_CAMERA, 0.3, 0.0, 0.3, 0.2, 0.1, 0.0, 1.0)
    far_moving = _lead(12.0 + radard.RADAR_TO_CAMERA, 0.5, 0.0, 0.3, 2.5, 0.3, 0.0, 1.0)
    g = guard.ElesysRadarGuard()
    _Radar(g).update({1: trk})
    self.assertFalse(g.override_confirmed(trk, near_stopped))  # no confident camera lead yet
    g.update_camera(0.9)
    self.assertTrue(g.override_confirmed(trk, near_stopped))
    self.assertFalse(g.override_confirmed(trk, far_moving))
    g.update_camera(0.3)
    self.assertFalse(g.override_confirmed(trk, near_stopped))

  def test_camera_confidence_has_hysteresis(self):
    # the prob of route 06 t=1303.4: one frame at 0.53-0.55 between frames under 0.45 must not let the override take a
    # stationary track. Once confident, the camera stays so down to radard's own 0.5, never below it
    g = guard.ElesysRadarGuard()
    for prob, confident in [(0.3, False), (0.53, False), (0.44, False), (0.56, True), (0.51, True), (0.53, True),
                            (0.5, False), (0.53, False), (0.55, False), (0.551, True), (0.2, False)]:
      g.update_camera(prob)
      self.assertEqual(g.camera_confident, confident, prob)


class TestMoving(unittest.TestCase):
  CAM = _lead(30.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 8.0, 1.0, 0.0, 0.1)  # far, fast, not confident

  def test_counted_in_radar_updates_not_radard_frames(self):
    # radard runs at 20 Hz on a 10 Hz radar: a reading it sees twice is one update
    g = guard.ElesysRadarGuard()
    trk = _track(7, vLead=1.2)
    for _ in range(6):
      g.update_tracks({7: trk}, 1, 0.0)
    self.assertEqual(g.state[7].updates, 1)
    self.assertEqual(g.state[7].run_ahead, 1)
    radar = _Radar(g)
    radar.frame = 1
    radar.update({7: trk})
    self.assertEqual(g.state[7].run_ahead, 2)

  def test_a_track_seen_moving_latches_once_its_range_agrees(self):
    # a vehicle pulling away at 1.2 m/s with the car stopped: its range grows 0.12 m per radar update. It has read
    # 1 m/s for MOVING_UPDATES updates after the third, but its range history needs WORLD_SPAN (0.5 s) to confirm it
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    trk = _track(7, vLead=1.2, vLeadK=1.2, dRel=5.0)
    for n in range(1, 7):
      trk.dRel = 5.0 + 0.12 * n
      radar.update({7: trk})
      self.assertEqual(g.override_confirmed(trk, self.CAM), n >= 6, n)
    self.assertEqual(g.moving, {7})
    trk.vLead = trk.vLeadK = 0.0
    radar.update({7: trk})
    radar.update({7: trk})
    self.assertTrue(g.override_confirmed(trk, self.CAM))  # a vehicle that stopped stays a vehicle
    radar.update({})
    radar.update({7: trk})
    self.assertFalse(g.override_confirmed(trk, self.CAM))  # a new track with the same id starts again

  def test_a_speed_spike_its_range_does_not_follow_does_not_latch(self):
    # route 07 t=1128.2-1128.8 (track 1796) and route 120 t=17.7 (track 74): a stationary return reads 2-3.9 m/s for
    # three to six radar updates while its range closes at the car's speed. No latch, and not moving now either
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    trk = _track(74, vLead=0.1, vLeadK=0.1, dRel=12.0)
    for n, (v, vk) in enumerate([(0.1, 0.1)] * 6 + [(3.7, 1.7), (3.7, 2.6), (3.8, 3.3), (3.8, 3.7), (3.9, 4.1),
                                                     (3.9, 4.3), (0.2, 3.7), (0.2, 3.1), (0.2, 2.1)]):
      trk.vLead, trk.vLeadK, trk.dRel = v, vk, 12.0 - 0.27 * n  # the car at 2.7 m/s
      radar.update({74: trk}, v_ego=2.7)
      self.assertFalse(g.override_confirmed(trk, self.CAM), n)
    self.assertEqual(g.moving, set())

  def test_a_clearly_moving_new_track_counts_after_two_updates(self):
    # route c9 t=288.79: track 946 appears in the lane at 8.8 m doing 2.1 m/s. Too new for a range history, it is
    # taken on its speed once raw and filtered speed have both said so for MOVING_NOW_UPDATES radar updates
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    cam = _lead(13.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 7.0, 1.0, 0.0, 0.97)
    g.update_camera(0.97)
    trk = _track(946, vLead=2.1, vLeadK=2.1, dRel=8.8)
    radar.update({946: trk}, v_ego=3.9)
    self.assertFalse(g.override_confirmed(trk, cam))  # one update, and the camera's lead is 4 m on
    trk.dRel = 8.6
    radar.update({946: trk}, v_ego=3.9)
    self.assertTrue(g.override_confirmed(trk, cam))
    trk.vLead = 0.9
    radar.update({946: trk}, v_ego=3.9)
    self.assertFalse(g.override_confirmed(trk, cam))  # the raw speed fell under 1 m/s, and it is not latched

  def test_a_vehicle_coming_toward_the_car_is_not_moving(self):
    # Given up: only moving away counts. A track closing on the car in world terms (reversing, rolling back,
    # oncoming) is stationary to the guard, whatever its range history says
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    trk = _track(5, vLead=-1.5, vLeadK=-1.5, dRel=10.0)
    for n in range(10):
      trk.dRel = 10.0 - 0.15 * n
      radar.update({5: trk})
    self.assertFalse(g.override_confirmed(trk, self.CAM))
    self.assertEqual(g.moving, set())


class TestHold(unittest.TestCase):
  def test_hold_lead_is_at_the_cars_speed_and_the_mpcs_distance(self):
    held = guard.hold_lead({'dRel': 14.2, 'yRel': 0.1, 'vRel': -2.9, 'vLead': 0.1, 'vLeadK': 0.0, 'aLeadK': -0.4,
                            'radar': True, 'radarTrackId': 2633, 'present': True}, 2.9)
    self.assertAlmostEqual(held['dRel'], long_mpc.STOP_DISTANCE + 1.25 * 2.9)
    self.assertEqual((held['vLead'], held['vLeadK'], held['vRel'], held['aLeadK']), (2.9, 2.9, 0.0, 0.0))
    self.assertEqual((held['radarTrackId'], held['present']), (-2635, True))  # marked: -2 - the track's id
    self.assertTrue(held_lead.is_held(held))
    self.assertEqual(held_lead.held_track_id(held), 2633)
    self.assertFalse(held_lead.real_lead(held))

  def _get_lead(self, updates, cam_prob):
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    trk = radard.Track(3, 0.0, radard.KalmanParams(radard.DT_MDL))
    trk.update(8.0, 0.2, -3.0, 0.0)
    for _ in range(updates):
      radar.update({3: trk}, v_ego=3.0)
    cam = _lead(30.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 8.0, 1.0, 0.0, cam_prob)
    g.update_camera(cam_prob)
    cp_sp = cast(Any, SimpleNamespace(flags=0))
    return radard.get_lead(3.0, True, {3: trk}, cam, 3.0, cam_prob, car_params(ELESYS), cp_sp, clutter_guard=g)

  def test_a_refused_track_holds_the_plan_only_with_no_other_lead(self):
    got = self._get_lead(guard.HOLD_UPDATES, 0.1)  # stationary at 8 m, no camera: refused by the override
    self.assertTrue(got['present'] and got['radar'])
    self.assertEqual(got['radarTrackId'], held_lead.held_id(3))
    self.assertEqual((got['vLead'], got['aLeadK']), (3.0, 0.0))
    self.assertAlmostEqual(got['dRel'], guard.STOP_DISTANCE + guard.HOLD_T_FOLLOW * 3.0)
    self.assertFalse(self._get_lead(guard.HOLD_UPDATES - 1, 0.1)['present'])  # not seen long enough
    got = self._get_lead(guard.HOLD_UPDATES, 0.9)  # the camera's confident lead, 30 m on at 8 m/s, is the lead
    self.assertTrue(got['present'] and not got['radar'])
    self.assertAlmostEqual(got['vLead'], 8.0)


  @staticmethod
  def _a_mpc(personality, v_ego):
    """The planner's MPC output (get_accel_from_plan, as longitudinal_planner.py) with a held lead at v_ego: this car's
    follow time (follow_time.py), and no model leads (the planner's mpc_radar_only; a held lead's modelProb is 0 too)."""
    mpc = long_mpc.LongitudinalMpc(dt=DT_MDL)
    mpc.set_weights(True, personality=personality)
    t_idxs = ModelConstants.T_IDXS[:CONTROL_N]
    rs = log.RadarState.new_message()
    rs.leadOne = guard.hold_lead({'dRel': 9.0, 'yRel': 0.0, 'vRel': 0.0, 'vLead': 0.0, 'vLeadK': 0.0, 'aLeadK': 0.0,
                                  'aLeadTau': 1.5, 'present': True, 'radar': True, 'radarTrackId': 4, 'modelProb': 0.0}, v_ego)
    a = 0.0
    for _ in range(20):
      mpc.set_cur_state(v_ego, 0.0)
      mpc.update(None, rs.as_reader(), personality=personality, t_follow=get_t_follow(personality, elesys=True))
      a = get_accel_from_plan(np.interp(t_idxs, long_mpc.T_IDXS, mpc.v_solution),
                              np.interp(t_idxs, long_mpc.T_IDXS, mpc.a_solution), t_idxs, action_t=0.25)
    return a

  def test_the_hold_holds_speed_and_below_the_stopping_speed_stops(self):
    # Pinned, intended: the MPC neither accelerates toward a held lead nor brakes for it (within 0.05 m/s^2 of 0).
    # Below the car's stopping speed (0.8 m/s) that output is under should_stop()'s 0.1, so the planner asks to stop
    # and, from standstill, does not launch while the track stays held, whatever its real range (the old decode, which
    # braked for these tracks at their range, asked for the same stops in the replay). At 0.8 m/s and over it never
    # asks to stop
    v_stopping = STOPPING_SPEED[ELESYS]
    for p in log.LongitudinalPersonality.schema.enumerants.values():
      for v_ego in (0.0, 0.3, 0.5, 0.79, 0.8, 1.0, 2.0, 3.0, 3.9):
        a = self._a_mpc(p, v_ego)
        self.assertLess(abs(a), 0.05, (p, v_ego, a))
        self.assertEqual(should_stop(v_ego, a, v_stopping), v_ego < v_stopping, (p, v_ego, a))


class TestHeldLeadConsumers(unittest.TestCase):
  """A held lead's kinematics are made up: it is a lead for the MPC only (held_lead.py)."""
  @staticmethod
  def _leads(v_ego=2.0):
    real = {'dRel': 9.0, 'yRel': 0.0, 'vRel': 0.0, 'vLead': 0.0, 'vLeadK': 0.0, 'aLeadK': 0.0, 'aLeadTau': 1.5,
            'present': True, 'radar': True, 'radarTrackId': 4, 'modelProb': 0.0}
    return real, guard.hold_lead(dict(real), v_ego)

  def test_the_mark(self):
    real, held = self._leads()
    self.assertEqual(held_lead.HELD_ID_BASE, -2)
    for tid in (0, 1, 4, 2633, 2 ** 31 - 3):
      self.assertLessEqual(held_lead.held_id(tid), held_lead.HELD_ID_BASE)
      self.assertEqual(held_lead.held_track_id({'radarTrackId': held_lead.held_id(tid)}), tid)
    rs = log.RadarState.new_message()
    self.assertEqual(rs.leadOne.radarTrackId, -1)  # cereal's default, a vision-only lead's: not held
    self.assertFalse(held_lead.is_held(rs.leadOne) or held_lead.real_lead(rs.leadOne))
    rs.leadOne = held
    self.assertTrue(held_lead.is_held(rs.leadOne) and rs.leadOne.present and not held_lead.real_lead(rs.leadOne))
    rs.leadOne = real
    self.assertTrue(held_lead.real_lead(rs.leadOne) and held_lead.real_lead(real))
    self.assertFalse(held_lead.real_lead(None) or held_lead.is_held(None))
    self.assertTrue(held_lead.real_lead(SimpleNamespace(present=True)))  # a stub without radarTrackId is a real lead

  def test_has_lead_is_false_for_a_held_lead(self):
    # longitudinalPlan.hasLead: the dash's lead icon (HUD_LEAD), 0x500 LEAD_VISIBLE and shadow_learn's launch bins
    pl = LongitudinalPlanner(car_params(ELESYS), custom.CarParamsSP.new_message().as_reader())
    sm = _SubMaster()
    out = []
    pm = SimpleNamespace(send=lambda name, msg: out.append(msg))
    for lead, want in zip(self._leads(), (True, False), strict=True):
      rs = messaging.new_message('radarState')
      rs.radarState.leadOne = lead
      sm['radarState'] = rs.radarState
      with mock.patch.object(pl, 'publish_longitudinal_plan_sp'):  # sunnypilot's own plan: not what this tests
        pl.publish(cast(Any, sm), cast(Any, pm))
      plan = next(m for m in reversed(out) if m.which() == 'longitudinalPlan')  # FORK(LEAD-BRAKE) also publishes customReserved13
      self.assertEqual(plan.longitudinalPlan.hasLead, want)

  # sync1207: test_dec_does_not_switch_to_acc_for_a_held_lead is retired with DEC itself (sunnypilot #2056 removed
  # Dynamic Experimental Control, and chill mode with it): there is no mode choice left for a held lead to sway.

  def test_a_held_lead_never_takes_the_model_leads_trajectory(self):
    # sync1207 (S-A6): upstream's MPC (#39445) pairs a radar lead whose modelProb is over 0.5 with the camera's lead
    # trajectory. A held lead stands for no car the camera saw: its modelProb is 0 whatever the dict it was made from
    # says, so the MPC keeps the held lead's made-up radar-only trajectory even beside a confident, fast-accelerating
    # (or hard-braking) model lead. (For now the planner gives this car's MPC no model leads at all, mpc_radar_only,
    # test_radar_only_lead_elesys.py; this is what keeps a held lead right when it does again)
    real, held = self._leads()
    self.assertEqual(held['modelProb'], 0.0)
    self.assertEqual(guard.hold_lead(dict(real, modelProb=0.97), 2.0)['modelProb'], 0.0)
    rs = log.RadarState.new_message()
    rs.leadOne = held
    mpc = long_mpc.LongitudinalMpc(dt=DT_MDL)
    mpc.set_cur_state(2.0, 0.0)
    for a_model in (2.0, -4.0):
      model_lead = SimpleNamespace(a=[a_model] * len(ModelConstants.LEAD_T_IDXS))
      np.testing.assert_array_equal(mpc.process_lead(model_lead, rs.leadOne), mpc.process_lead(None, rs.leadOne))
    # (a real lead with the camera's prob is fused: the pairing this guards against is live in upstream's MPC)
    rs.leadOne = dict(real, modelProb=0.97)
    self.assertFalse(np.array_equal(mpc.process_lead(SimpleNamespace(a=[2.0] * 6), rs.leadOne),
                                    mpc.process_lead(None, rs.leadOne)))

  def test_radard_publishes_a_held_lead_with_modelprob_0(self):
    # through radard's get_lead, with the camera's lead just under radard's 0.5 (so radard has no lead and the guard holds)
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    trk = radard.Track(3, 0.0, radard.KalmanParams(radard.DT_MDL))
    trk.update(8.0, 0.2, -3.0, 0.0)
    for _ in range(guard.HOLD_UPDATES):
      radar.update({3: trk}, v_ego=3.0)
    cam = _lead(8.0 + radard.RADAR_TO_CAMERA, 1.0, 0.0, 0.5, 3.0, 1.0, 0.0, 0.49)
    g.update_camera(0.49)
    got = radard.get_lead(3.0, True, {3: trk}, cam, 3.0, 0.49, car_params(ELESYS), cast(Any, SimpleNamespace(flags=0)),
                          clutter_guard=g)
    self.assertTrue(held_lead.is_held(got))
    self.assertEqual(got['modelProb'], 0.0)


class TestOdometer(unittest.TestCase):
  def test_a_non_finite_v_ego_does_not_poison_the_range_tests(self):
    # One NaN vEgo used to leave the odometer at nan for the rest of the drive: no track latched as moving again
    g = guard.ElesysRadarGuard()
    radar = _Radar(g)
    radar.update({}, v_ego=float('nan'))
    radar.update({}, v_ego=float('inf'))
    self.assertTrue(math.isfinite(g.odometer))
    trk = _track(7, vLead=2.0, dRel=6.0)
    for _ in range(10):
      trk.dRel += 0.2  # moving away at 2 m/s (radar updates at 10 Hz) while the car stands still
      radar.update({7: trk}, v_ego=0.0)
    self.assertEqual(g.moving, {7})


class TestLongRange(unittest.TestCase):
  """The long-range rule (long_range_track()): where radard fell back to the camera's lead, a stationary track the
  camera's far, confident lead confirms for LR_FRAMES frames. Route 143 t=168.3-170.1 in numbers: the car at 16 m/s, the
  camera's lead 80 m ahead doing 12 m/s, a stopped car on the radar at 84 m."""
  V_EGO = 16.0
  CP_SP = cast(Any, SimpleNamespace(flags=0))

  @staticmethod
  def _cam(d=80.0, y=0.3, v=12.0, prob=0.95):
    # yRel = y; the model's saturated xStd/vStd, as on routes 10f-143
    return _lead(d + radard.RADAR_TO_CAMERA, 59874.0, -y, 0.5, v, 8000.0, 0.0, prob)

  @classmethod
  def _trk(cls, identifier, d=84.0, y=0.0, v_lead=0.0):
    trk = radard.Track(identifier, v_lead, radard.KalmanParams(radard.DT_MDL))
    trk.update(d, y, v_lead - cls.V_EGO, v_lead)
    return trk

  def _leads(self, frames, fingerprint=ELESYS, long_range=True, g=None, v_ego=V_EGO):
    """get_lead for leadOne, once per radard frame. frames: a list of (tracks, camera lead)."""
    if g is None and fingerprint == ELESYS:
      g = guard.ElesysRadarGuard()
    return [radard.get_lead(v_ego, True, tracks, cam, v_ego, cam.prob, car_params(fingerprint), self.CP_SP,
                            clutter_guard=g, long_range=long_range) for tracks, cam in frames]

  def test_takes_the_stopped_car_after_six_frames(self):
    stopped, cam = self._trk(272), self._cam()
    self.assertIsNone(radard.match_vision_to_track(self.V_EGO, cam, {272: stopped}))  # upstream's vel_sane sets it aside
    self.assertEqual(guard.match_candidates({272: stopped}, cam), {})                 # and so does the guard
    self.assertEqual(guard.LR_FRAMES, 6)  # 0.3 s of radard frames
    for n, ld in enumerate(self._leads([({272: stopped}, cam)] * 10)):
      if n < guard.LR_FRAMES - 1:
        self.assertTrue(ld['present'] and not ld['radar'], n)  # the camera's lead, doing 12 m/s
        self.assertAlmostEqual(ld['vLead'], 12.0, places=4)
      else:
        self.assertTrue(ld['present'] and ld['radar'], n)      # the stopped car, from the sixth frame on
        self.assertEqual((ld['radarTrackId'], ld['dRel'], ld['vLead']), (272, 84.0, 0.0))

  def test_upstream_other_cars_and_lead_two_are_unchanged(self):
    stopped, cam = self._trk(272), self._cam()
    for fingerprint, long_range in ((OTHER_HONDA, True), (ELESYS, False)):
      g = guard.ElesysRadarGuard() if fingerprint == ELESYS else None
      for ld in self._leads([({272: stopped}, cam)] * 10, fingerprint, long_range, g):
        self.assertTrue(ld['present'] and not ld['radar'], fingerprint)
      if g is not None:
        self.assertEqual((g.lr_track, g.lr_frames), (None, 0))  # leadTwo never touches the rule's state

  def test_only_where_radard_fell_back_to_the_camera(self):
    # The condition that makes the rule narrow. Following a car the radar matches (track 9, at the camera's range and
    # speed) with a stationary return 4 m beyond it, 0.3 m off: the return meets every other condition of the rule, and
    # without this one it would replace the car radard follows (in the replay of 18 routes: 8 times while engaged, at
    # 42-110 km/h, 6 of them with plans of -1.8 to -3.5 m/s^2)
    car, stopped, cam = self._trk(9, d=80.5, y=0.3, v_lead=12.0), self._trk(272), self._cam()
    self.assertTrue(guard.long_range_agrees(stopped, cam))
    self.assertIs(radard.match_vision_to_track(self.V_EGO, cam, {9: car, 272: stopped}), car)
    g = guard.ElesysRadarGuard()
    for ld in self._leads([({9: car, 272: stopped}, cam)] * 20, g=g):
      self.assertTrue(ld['radar'] and ld['radarTrackId'] == 9)
      self.assertEqual(g.lr_frames, 0)
    # the car gone, radard falls back to the camera's lead: only then does the run start
    got = self._leads([({272: stopped}, cam)] * guard.LR_FRAMES, g=g)
    self.assertFalse(any(ld['radar'] for ld in got[:-1]))
    self.assertTrue(got[-1]['radar'] and got[-1]['radarTrackId'] == 272)

  def test_each_condition(self):
    base = {'d': 80.0, 'y': 0.3, 'v': 12.0, 'prob': 0.95}
    outside = {  # (camera lead, the stationary track, v_ego): each just outside one condition
      'camera prob under 0.9': ({**base, 'prob': 0.89}, {'d': 84.0}, self.V_EGO),
      'camera lead under 50 m': ({**base, 'd': 49.9}, {'d': 52.0}, self.V_EGO),
      'track more than 20% beyond': (base, {'d': 96.1}, self.V_EGO),
      'track more than 20% short': (base, {'d': 63.9}, self.V_EGO),
      'track 1.1 m to the side': (base, {'d': 84.0, 'y': 1.4}, self.V_EGO),
      'track moving away at 1.5 m/s': (base, {'d': 84.0, 'v_lead': 1.5}, self.V_EGO),
      'track coming at 1.5 m/s': (base, {'d': 84.0, 'v_lead': -1.5}, self.V_EGO),
      'car at 5 m/s': (base, {'d': 84.0}, 5.0),
    }
    for name, (cam_kw, trk_kw, v_ego) in outside.items():
      with self.subTest(name):
        for ld in self._leads([({272: self._trk(272, **trk_kw)}, self._cam(**cam_kw))] * 12, v_ego=v_ego):
          self.assertFalse(ld['radar'], name)
    inside = [({**base, 'prob': 0.9}, {'d': 84.0}), ({**base, 'd': 50.0}, {'d': 52.0}), (base, {'d': 95.9}),
              (base, {'d': 64.1}), (base, {'d': 84.0, 'y': 1.29}), (base, {'d': 84.0, 'v_lead': 1.49}),
              (base, {'d': 84.0, 'v_lead': -1.49})]
    for cam_kw, trk_kw in inside:  # and just inside each, at 5.01 m/s
      with self.subTest(str((cam_kw, trk_kw))):
        got = self._leads([({272: self._trk(272, **trk_kw)}, self._cam(**cam_kw))] * guard.LR_FRAMES, v_ego=5.01)
        self.assertTrue(got[-1]['radar'] and got[-1]['radarTrackId'] == 272)
        self.assertFalse(any(ld['radar'] for ld in got[:-1]))

  def test_the_run_must_be_unbroken_and_on_one_track(self):
    stopped, cam = self._trk(272), self._cam()
    g = guard.ElesysRadarGuard()
    seq = [({272: stopped}, cam)] * 5 + [({272: stopped}, self._cam(prob=0.8))] + [({272: stopped}, cam)] * 5
    self.assertFalse(any(ld['radar'] for ld in self._leads(seq, g=g)))      # 5, a frame under 0.9, 5: never six
    self.assertTrue(self._leads([({272: stopped}, cam)], g=g)[0]['radar'])  # the sixth in a row
    g = guard.ElesysRadarGuard()
    seq = [({272: stopped}, cam)] * 3 + [({273: self._trk(273, d=86.0)}, cam)] * 3  # 272 gone: 273 starts its own run
    self.assertFalse(any(ld['radar'] for ld in self._leads(seq, g=g)))
    self.assertEqual((g.lr_track, g.lr_frames), (273, 3))
    # with two in the window the run stays on its own track, though the other is nearer the camera's range
    near = self._trk(274, d=80.5)
    got = self._leads([({272: stopped}, cam)] * 3 + [({272: stopped, 274: near}, cam)] * 3)
    self.assertEqual([ld['radarTrackId'] for ld in got], [-1] * 5 + [272])
    got = self._leads([({272: stopped, 274: near}, cam)] * guard.LR_FRAMES)  # a new run takes the nearer one
    self.assertEqual(got[-1]['radarTrackId'], 274)

  def test_a_moving_track_near_the_camera_lead_vetoes_the_rule(self):
    # round 8 review: radard falls back to the camera when its one best match fails upstream's range check, and at long
    # range the camera's range runs short, so a real moving car can be set aside with it still there. Route 0e1
    # t=887.2: a car at 101 m doing 18 m/s, the camera's lead at 79 m doing 18 m/s, clutter at 74 m. A track moving
    # faster than LR_V_MOVING within LR_MOVING_D_SHARE of the camera's range and LR_MOVING_Y_TOL of its side vetoes
    stopped, cam = self._trk(272, d=74.0), self._cam(d=79.0, v=18.0)
    moving = self._trk(15, d=101.5, y=0.5, v_lead=18.0)
    self.assertIsNone(radard.match_vision_to_track(self.V_EGO, cam, {272: stopped, 15: moving}))   # dist_sane
    g = guard.ElesysRadarGuard()
    for ld in self._leads([({272: stopped, 15: moving}, cam)] * 20, g=g):
      self.assertFalse(ld['radar'])
      self.assertEqual(g.lr_frames, 0)
    # the moving car gone: a fresh run, LR_FRAMES frames, as without it
    got = self._leads([({272: stopped}, cam)] * guard.LR_FRAMES, g=g)
    self.assertEqual([ld['radar'] for ld in got], [False] * (guard.LR_FRAMES - 1) + [True])
    # one moving frame inside a run resets it
    seq = [({272: stopped}, cam)] * 4 + [({272: stopped, 15: moving}, cam)] + [({272: stopped}, cam)] * 5
    self.assertFalse(any(ld['radar'] for ld in self._leads(seq)))
    self.assertEqual((guard.LR_V_MOVING, guard.LR_MOVING_D_SHARE, guard.LR_MOVING_Y_TOL), (3.0, 0.30, 1.5))
    # each limit: just inside vetoes, just outside does not (all beyond upstream's 25% range check, so radard falls back
    # to the camera's lead either way; the camera lead's side is 0.3 m)
    d_cam = 79.0
    inside = {'30% beyond': {'d': d_cam * 1.299, 'y': 0.3, 'v_lead': 18.0}, '30% short': {'d': d_cam * 0.701, 'y': 0.3, 'v_lead': 18.0},
              '1.5 m to the side': {'d': 101.0, 'y': 1.49 + 0.3, 'v_lead': 18.0}, 'just over 3 m/s': {'d': 101.0, 'y': 0.3, 'v_lead': 3.01}}
    outside = {'31% beyond': {'d': d_cam * 1.31, 'y': 0.3, 'v_lead': 18.0}, '1.6 m to the side': {'d': 101.0, 'y': 1.61 + 0.3, 'v_lead': 18.0},
               'at 3 m/s': {'d': 101.0, 'y': 0.3, 'v_lead': 3.0}, 'coming toward us': {'d': 101.0, 'y': 0.3, 'v_lead': -18.0}}
    for name, kw in {**inside, **outside}.items():
      with self.subTest(name):
        trk = self._trk(15, **kw)
        candidates = guard.match_candidates({272: stopped, 15: trk}, cam)
        self.assertTrue(not candidates or radard.match_vision_to_track(self.V_EGO, cam, candidates) is None, name)
        got = self._leads([({272: stopped, 15: trk}, cam)] * guard.LR_FRAMES)
        self.assertEqual(got[-1]['radar'] and got[-1]['radarTrackId'] == 272, name in outside, name)
        self.assertFalse(any(ld['radar'] for ld in got[:-1]), name)

  def test_radards_own_match_carries_the_run(self):
    # Route 143 t=169.71: the camera's speed dips under 10 m/s for a frame and upstream matches the stopped car itself
    stopped = self._trk(272)
    seq = [({272: stopped}, self._cam())] * 3 + [({272: stopped}, self._cam(v=9.5))] * 2 + [({272: stopped}, self._cam())]
    got = self._leads(seq)
    self.assertEqual([ld['radar'] for ld in got], [False, False, False, True, True, True])
    self.assertEqual({ld['radarTrackId'] for ld in got[3:]}, {272})


class TestLoggedFrames(unittest.TestCase):
  def test_10f_near_range_stationary_returns_at_walking_pace(self):
    # Route 10f t=2740.25-2745.55, 2.7-3.3 m/s: the camera's lead fades (filtered prob 0.12-0.58, at 3-13 m, under
    # 2.5 m/s) while near-range stationary returns close from 13 m to 3.7 m and jump back
    off = between(replay('near_range_10f', OTHER_HONDA), 2740.25, 2745.55)
    on = between(replay('near_range_10f'), 2740.25, 2745.55)
    self.assertTrue(all(r.radar and abs(r.v_lead) < 1.0 for r in off))
    self.assertGreater(sum(r.d < 6.0 for r in off), 40)  # upstream's low-speed override braking for them

    for r in on:
      self.assertTrue(r.present, r.t)
      if r.cam_prob <= guard.CAMERA_OFF:
        self.assertTrue(is_hold(r), r.t)  # no confident camera lead: the returns only hold the plan
      elif r.radar and not is_hold(r):
        self.assertLess(abs(r.v_lead), 1.0, r.t)             # none of these returns is moving
        self.assertLessEqual(r.cam_v - r.v_lead, 3.0, r.t)  # a slow camera lead, which the track agrees with
        self.assertGreater(r.d, r.cam_d, r.t)                # and no closer than it
    radar_on = [r for r in on if r.radar and not is_hold(r)]
    self.assertLessEqual(len(radar_on), 5)
    self.assertEqual({r.track for r in radar_on}, {6539})   # t=2741.11-2741.31: 7.5-7.9 m, camera at 3-4 m doing 1.4-2

  def test_c8_false_fcw_frames(self):
    # Route c8 t=2320.39-2321.14, 6.7-7.3 m/s, disengaged: returns 5743/5744/5746 at 11 -> 5 m, stationary, matched to a
    # camera lead at 5-9 m doing 5.3-6.8 m/s. The car drove through them; replayed, the planner raised a false FCW
    off = between(replay('false_fcw_c8', OTHER_HONDA), 2320.39, 2321.14)
    on = between(replay('false_fcw_c8'), 2320.39, 2321.14)
    self.assertTrue(all(r.radar and r.track in (5743, 5744, 5746) and abs(r.v_lead) < 0.5 for r in off))
    for r in on:
      self.assertTrue(r.present and not r.radar, r.t)  # the camera's lead instead
      self.assertGreater(r.v_lead, 5.0, r.t)
      self.assertAlmostEqual(r.d, r.cam_d, places=3)

    # t=2321.19 on: a real car (track 5751, 7.8-8.0 m/s) cuts in at 8 m; both match it
    on_after = between(replay('false_fcw_c8'), 2321.19, 2322.5)
    off_after = between(replay('false_fcw_c8', OTHER_HONDA), 2321.19, 2322.5)
    for a, b in zip(on_after, off_after, strict=True):
      self.assertEqual((a.radar, a.track, a.v_lead), (b.radar, b.track, b.v_lead))
      self.assertEqual(a.track, 5751)
      self.assertTrue(7.5 < a.v_lead < 9.0, a.t)

  def test_c0_stop_behind_a_stopped_queue(self):
    # Route c0 t=252-265.2, engaged: closing from 15 m/s on a stopped queue, then stopping behind its last car.
    # Track 809 is that car, at 117 m to 5.1 m, -0.2 to +0.4 m/s. The camera reads it at 8-12 m/s beyond 65 m and
    # 0.1-0.4 m/s from 50 m in; the guard keeps every frame upstream matched to it, from 4 m/s down through the
    # low-speed override as well
    on, off = replay('stopped_queue_c0'), replay('stopped_queue_c0', OTHER_HONDA)
    kept = [(a, b) for a, b in zip(on, off, strict=True) if b.radar and b.track == 809 and a.t <= 265.2]
    self.assertGreater(len(kept), 230)
    for a, b in kept:
      self.assertEqual((a.radar, a.track, a.d, a.v_lead), (b.radar, b.track, b.d, b.v_lead), a.t)
      self.assertLess(abs(a.v_lead), 0.5, a.t)
    self.assertGreater(sum(a.v_ego < 4.0 for a, _ in kept), 50)
    self.assertTrue(any(a.cam_v - a.v_lead > 8.0 for a, _ in kept))  # the camera still lagging at range
    stop = between(on, 264.9, 265.2)
    self.assertTrue(all(r.radar and r.track == 809 and r.d < 5.5 and abs(r.d - r.cam_d) < 1.0 for r in stop))
    # Without the long-range rule every frame but one is identical. At t=253.96 the camera reads 10.1 m/s at 87 m, so
    # track 809 is out of the guard's 10 m/s (upstream's vel_sane rejected it too and took the camera); with it out,
    # another stationary track of the queue, at 68.8 m, is radard's best match and passes upstream's checks
    def key(r):
      return r.radar, r.track, r.d, r.v_lead
    with mock.patch.object(guard, 'LR_FRAMES', 10 ** 6):
      plain = replay('stopped_queue_c0')
    self.assertLessEqual(sum(key(a) != key(b) for a, b in zip(plain, off, strict=True)), 1)
    # The rule fills in the frames where radard still fell back to the camera's lead (doing 9.9-10.9 m/s) with track
    # 809, the stopped car, at 64-84 m (t=254.46-255.96)
    filled = [(a, b) for a, b in zip(on, plain, strict=True) if key(a) != key(b)]
    self.assertTrue(1 <= len(filled) <= 8, len(filled))
    for a, b in filled:
      self.assertTrue(a.radar and a.track == 809 and 60.0 < a.d < 85.0 and abs(a.v_lead) < 0.5, a.t)
      self.assertTrue(b.present and not b.radar and b.v_lead > 8.0, a.t)

  def test_10f_vehicle_creeping_close_ahead(self):
    # Route 10f t=2756.4-2757.5, daylight, 3.0-4.0 m/s: a vehicle creeps 4-5 m ahead (tracks 6568, 6566, then 6567,
    # rising from 0.2 to 1.4 m/s) and the camera rates it 0.26-0.48. Once a track has read 1 m/s or more for
    # MOVING_UPDATES radar updates and its range agrees it is a vehicle, and the low-speed override takes it with no
    # camera, exactly as upstream does
    on = replay('creeping_10f')
    off = replay('creeping_10f', OTHER_HONDA)
    taken = [(a, b) for a, b in zip(on, off, strict=True) if 2757.25 <= a.t <= 2757.47]
    self.assertGreaterEqual(len(taken), 4)
    for a, b in taken:
      self.assertLess(a.cam_prob, 0.5, a.t)  # the camera is not confident: this is the moving-track path
      self.assertTrue(a.radar and a.track == 6567 and a.v_lead > 1.0 and a.d < 4.5, a.t)
      self.assertEqual((a.radar, a.track, a.d, a.v_lead), (b.radar, b.track, b.d, b.v_lead), a.t)
    # Given up: before then the tracks read 0.2-1.2 m/s and count as stationary, so with the camera unsure they only
    # hold the plan (upstream brakes for tracks 6568, 6566 and 6567 here)
    for r in between(on, 2756.40, 2757.21):
      self.assertTrue(is_hold(r) and r.track in (6566, 6567, 6568), r.t)

  def test_c9_car_in_lane_closer_than_the_camera_lead(self):
    # Route c9 t=288.79-289.39, 3.8-3.9 m/s: track 946 appears in the lane at 8.8 m doing 2.1 m/s while the camera is
    # sure (prob 0.93-0.97) of a car 9-20 m ahead doing 6-9 m/s. The driver braked at t=289.29. Moving, so the
    # override takes it as upstream does, although the camera's lead is elsewhere: from its second radar update
    on = between(replay('cut_in_c9'), 288.79, 289.39)
    off = between(replay('cut_in_c9', OTHER_HONDA), 288.79, 289.39)
    for a, b in zip(on, off, strict=True):
      self.assertTrue(b.radar and b.track == 946 and 2.0 < b.v_lead < 2.2 and b.d < 9.0, b.t)
      self.assertGreater(a.cam_prob, 0.9, a.t)
      if a.t < 288.87:
        self.assertTrue(a.present and not a.radar, a.t)  # its first update: the camera's lead
      else:
        self.assertEqual((a.radar, a.track, a.d, a.v_lead), (b.radar, b.track, b.d, b.v_lead), a.t)
        self.assertGreater(a.cam_d - a.d, 0.8, a.t)

  def test_07_speed_spike_on_a_stationary_return(self):
    # Route 07 t=1128.23-1128.78, 2.6 m/s, disengaged: a new return (track 1796) at 7-9 m reads 3.7-3.9 m/s for six
    # radar updates while its range closes at the car's speed; the car later drove through its point. Upstream takes
    # it (and, once it reads 0.2 m/s again, brakes for it to -3.5 in the plan replay). The guard never counts it as
    # moving: at most it holds the plan
    on = between(replay('speed_spike_07'), 1128.2, 1129.6)
    off = between(replay('speed_spike_07', OTHER_HONDA), 1128.2, 1129.6)
    self.assertTrue(any(b.radar and b.track in (1796, 1797) and b.v_lead > 3.5 for b in off))
    self.assertTrue(all(b.radar and b.track in (1796, 1797) for b in off))
    for a in on:
      self.assertTrue(is_hold(a), a.t)

  def test_06_known_give_up_stopped_vehicle_at_night(self):
    # Route 06 t=1306.35-1309.30, engaged, at night, 2.6-3.4 m/s: something wide and stopped in the path (tracks 2633,
    # 2634, 2650, 2652; 20 m closing to 10 m) that only the radar sees; the camera reads junk at prob 0.04-0.45.
    # Upstream brakes for it. The guard cannot tell it from clutter (stationary, no confident camera lead), so it
    # does not brake for it: it holds the plan (the plan replay: -0.5 to 0.0 where the first guard went to +1.0) until
    # track 2652 starts moving off at t=1309.75; the driver stopped about 6 m behind it. This is the documented give-up
    # (CAR doc 5.3): if a change brings the radar's stop back here, check that it does not bring back route 10f's
    # near-range clutter too
    on = between(replay('night_stop_06'), 1306.35, 1309.30)
    off = between(replay('night_stop_06', OTHER_HONDA), 1306.35, 1309.30)
    for a, b in zip(on, off, strict=True):
      self.assertTrue(is_hold(a) and a.track in (2633, 2650, 2652), a.t)
      self.assertLess(a.cam_prob, guard.CAMERA_ON, a.t)
      self.assertTrue(b.radar and b.track in (2633, 2650, 2652) and abs(b.v_lead) < 1.0, b.t)
    # once 2652 moves, the guard follows it like upstream
    for a in between(replay('night_stop_06'), 1309.75, 1310.80):
      self.assertTrue(a.radar and a.track == 2652 and a.v_lead > 1.4, a.t)

  def test_143_stopped_car_at_night_taken_at_long_range(self):
    # Route 143 t=168.3-170.1 (Mon 00:46:03), engaged, at night, 16 m/s: a vehicle stopped in the lane, on the radar from
    # t=168.32 at 94 -> 73 m, stationary (-0.4 to +0.2 m/s; track 272 in the route, 14 in this window). The camera reads
    # its lead at 10-16 m/s, so upstream's vel_sane sets the track aside and radard keeps the camera's lead, but for
    # single frames where the camera's speed dips under 10 m/s (t=168.68, 169.08), until t=169.68. The long-range rule
    # takes the track from t=169.13 (radard's filtered prob reached 0.9 at t=168.88): in the plan replay -1.0 m/s^2 comes
    # 0.4 s and -1.5 m/s^2 0.55 s earlier. It changes only frames where radard fell back to the camera's lead
    on = replay('stopped_car_143')
    with mock.patch.object(guard, 'LR_FRAMES', 10 ** 6):
      plain = replay('stopped_car_143')  # the guard without the rule: radard as it was
    changed = [(a, b) for a, b in zip(on, plain, strict=True)
               if (a.present, a.radar, a.track, a.d, a.v_lead) != (b.present, b.radar, b.track, b.d, b.v_lead)]
    self.assertTrue(changed)
    first = changed[0][0]
    self.assertTrue(169.10 < first.t < 169.15, first.t)
    stopped = first.track
    for a, b in changed:
      # only ever the camera's lead, radard's fallback, given up for that track: stopped, at the camera's range and side
      self.assertTrue(b.present and not b.radar and b.cam_prob >= guard.LR_PROB and b.cam_d >= guard.LR_D_MIN, a.t)
      self.assertGreater(b.v_lead, 7.0, a.t)
      self.assertTrue(a.radar and a.track == stopped and abs(a.v_lead) < guard.LR_V_STATIONARY and 65.0 < a.d < 84.0, a.t)
      self.assertTrue(stopped in a.lr_agree, a.t)  # the rule's own geometry
      self.assertLess(a.t, 170.1, a.t)
    self.assertGreaterEqual(len(changed), 12)
    # from the first frame it is taken to radard's own steady match, every frame has the stopped car
    for r in between(on, 169.12, 169.75):
      self.assertTrue(r.radar and r.track == stopped, r.t)
    self.assertEqual(sum(b.radar for b in between(plain, 169.12, 169.65)), 0)
    # Upstream's own radard (no guard) keeps the camera's lead there too
    self.assertEqual(sum(r.radar for r in between(replay('stopped_car_143', OTHER_HONDA), 169.12, 169.65)), 0)

  def test_0e1_a_moving_car_beyond_the_camera_range_with_clutter_short_of_it(self):
    # Route 0e1 t=887.18-887.28, engaged, 16.2 m/s, the gas override just ended: radard followed the moving car (route
    # track 2094, here 15) at 101 m doing 18 m/s, but where the camera put its lead at 79-80 m it failed upstream's 25%
    # range check and radard fell back to the camera's lead. A stationary return (route track 2090, here 11) at 72-74 m,
    # 0.7 m off the camera lead's side, met the rule's geometry on 3 frames in a row; the car drove through its point
    # 4.4 s later at 16.4 m/s. At 6 frames it would have been a stopped car 74 m ahead at 16 m/s: full brake. The veto,
    # not the frame count, must keep it out: with the run cut to 3 frames radard is still unchanged
    def key(r):
      return r.present, r.radar, r.track, r.d, r.v_lead
    with mock.patch.object(guard, 'LR_FRAMES', 10 ** 6):
      plain = replay('moving_lead_0e1')
    for frames in (guard.LR_FRAMES, 3, 2):
      with self.subTest(frames=frames), mock.patch.object(guard, 'LR_FRAMES', frames):
        self.assertEqual([key(r) for r in replay('moving_lead_0e1')], [key(r) for r in plain])
    near = [r for r in between(replay('moving_lead_0e1'), 887.15, 887.30) if 11 in r.lr_agree]
    self.assertGreaterEqual(len(near), 3)                     # the clutter met the rule's geometry ...
    for r in near:
      self.assertTrue(15 in r.lr_moving, r.t)                 # ... with the moving car beside the camera's lead
      self.assertFalse(r.radar, r.t)                          # where radard had fallen back to the camera
    # without the veto, a 3-frame run would have taken the clutter for a stopped car
    with mock.patch.object(guard, 'LR_FRAMES', 3), mock.patch.object(guard, 'LR_V_MOVING', math.inf):
      taken = [r for r in replay('moving_lead_0e1') if r.radar and r.track == 11]
    self.assertTrue(taken)
    self.assertTrue(all(abs(r.v_lead) < guard.LR_V_STATIONARY and 70.0 < r.d < 75.0 for r in taken))

  def test_following_a_moving_car_with_a_stationary_return_near_it(self):
    # Routes c8 t=1157.8-1158.3 and c9 t=1104.6-1105.0, engaged at 99 and 87 km/h: radard follows a car the radar
    # matches, 70-93 m ahead at the camera's speed, while a stationary return sits within 20% of the camera's range and
    # 1 m of its side for 0.3 s or more. Every other condition of the long-range rule holds there; only the fallback
    # condition keeps it out (without it, in the plan replay: -3.5 m/s^2 at both, against -1.2 and -0.1)
    def key(r):
      return r.present, r.radar, r.track, r.d, r.v_lead
    for window in ('moving_car_c8', 'moving_car_c9'):
      on = replay(window)
      with mock.patch.object(guard, 'LR_FRAMES', 10 ** 6):
        plain = replay(window)
      self.assertEqual([key(a) for a in on], [key(b) for b in plain], window)
      run = longest = 0
      for r in on:  # radard on a moving radar track while a stationary one meets the rule's geometry and gates
        run = run + 1 if r.radar and r.v_lead > 15.0 and r.lr_agree and r.track not in r.lr_agree else 0
        longest = max(longest, run)
      self.assertGreaterEqual(longest, guard.LR_FRAMES, window)


if __name__ == '__main__':
  unittest.main()
