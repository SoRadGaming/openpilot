"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4 HUD's rules, settings, sunnylink items and markers - everything that needs no window. The
pixels are tested in test_hud_render.py (a headless raylib child process).

hud_model.py and hud_settings.py import no raylib, so they are imported here; the drawing files are only parsed (hud_alerts
is imported for FrameAlert alone, which draws nothing).
"""
import base64
import dataclasses
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from openpilot.cereal import messaging
from openpilot.common.params import ParamKeyFlag, Params, UnknownKeyName
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_settings as HS
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import (Approach, ApproachState,
                                                                     approach_now, approach_text, next_window_m,
                                                                     MAP_EXTRAPOLATE_MAX_S)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_model as HM

ROOT = Path(__file__).parents[3]   # openpilot/
REPO = ROOT.parent
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PARAMS_KEYS = ROOT / "common/params_keys.h"
ROAD_VIEW = ROOT / "selfdrive/ui/mici/onroad/augmented_road_view.py"
BALL = ROOT / "selfdrive/ui/mici/onroad/confidence_ball.py"
ALERTS = ROOT / "selfdrive/ui/mici/onroad/alert_renderer.py"
UI_ALERTS = ROOT / "selfdrive/ui/onroad/alert_renderer.py"   # the UI's own alerts, shared by both UIs since sync1207
MICI_SETTINGS = ROOT / "selfdrive/ui/sunnypilot/mici/layouts/settings.py"
BOARD = ROOT / "selfdrive/ui/sunnypilot/mici/layouts/board.py"
VISUALS_YAML = ROOT / "sunnypilot/sunnylink/settings_ui_src/pages/visuals.yaml"
SETTINGS_JSON = ROOT / "sunnypilot/sunnylink/settings_ui.json"
GATEWAY_ICON = ROOT / "sunnypilot/selfdrive/assets/icons_mici/gateway.png"
HUD_RENDERER = ROOT / "selfdrive/ui/mici/onroad/hud_renderer.py"
HUD_RENDERER_SP = ROOT / "selfdrive/ui/sunnypilot/mici/onroad/hud_renderer.py"
HUD_ALERTS = ROOT / "selfdrive/ui/sunnypilot/mici/onroad/hud_alerts.py"
HUD_BAR = ROOT / "selfdrive/ui/sunnypilot/mici/onroad/hud_bar.py"
LONG_INDICATOR = ROOT / "selfdrive/ui/mici/onroad/long_indicator.py"
MODEL_VIEW = ROOT / "selfdrive/ui/mici/onroad/model_renderer.py"
KPH = 3.6

DEFAULTS = {**dict.fromkeys(HS.ALL_PARAMS, True), HS.PARAM_RADAR_DOTS: False, HS.PARAM_DISTANCE_BARS: False}
# round 5 (2026-10-09, option A) took these off the screen with what they switched, and 2026-12-27 the last three: nothing
# may read them any more
RETIRED = ("HudSpeedCluster", "HudCurrentSpeed", "HudLimitSign", "HudSchoolZoneCue", "HudVariableLimitSign",
           "HudNextLimit", "HudConfirmLimit", "HudStoppedTimer", "HudPlannedStop", "HudLimitStyle")
RETIRED_RE = re.compile(r"\b(" + "|".join(RETIRED) + r")\b")


# ------------------------------------------------------------------------------------------- a SubMaster stand-in
class FakeSM:
  """Real capnp messages, SubMaster's bookkeeping (seen / alive / recv_frame) by hand."""
  def __init__(self):
    self.data = {}
    self.seen = defaultdict(bool)
    self.alive = defaultdict(bool)
    self.recv_frame = defaultdict(int)

  def __getitem__(self, svc):
    if svc not in self.data:
      self.data[svc] = getattr(messaging.new_message(svc), svc)
    return self.data[svc]

  def put(self, svc, frame=10, alive=True):
    self.seen[svc] = True
    self.alive[svc] = alive
    self.recv_frame[svc] = frame
    return self[svc]


def drive(v=110 / KPH, limit=110, valid=True, last_valid=True, source='map', ahead=100, ahead_dist=339.0,
          ahead_valid=True, nsw_state=2, standstill=False, lp=True, lmd=True, lmd_alive=True, lp_alive=True, offset=0,
          cs_alive=True):
  sm = FakeSM()
  cs = sm.put('carState', alive=cs_alive)
  cs.vEgo = v
  cs.vEgoCluster = v
  cs.standstill = standstill
  if lp:
    res = sm.put('longitudinalPlanSP', alive=lp_alive).speedLimit.resolver
    res.speedLimit = res.speedLimitLast = limit / KPH
    res.speedLimitOffset = offset / KPH
    res.speedLimitFinal = res.speedLimitFinalLast = (limit + offset) / KPH
    res.speedLimitValid = valid
    res.speedLimitLastValid = last_valid
    res.source = source
  if lmd:
    m = sm.put('liveMapDataSP', alive=lmd_alive)
    m.speedLimitValid = True
    m.speedLimit = limit / KPH
    m.speedLimitAheadValid = ahead_valid
    m.speedLimitAhead = ahead / KPH
    m.speedLimitAheadDistance = ahead_dist
    m.nswZone.mode = 2
    m.nswZone.state = nsw_state
    m.nswZone.speedLimit = limit / KPH
  return sm


def raw(sm, *, metric=True, limit=None, map_age_s=0.0, started_frame=5) -> Approach | None:
  if limit is None:
    limit = HM.resolver_map_limit(sm, started_frame, KPH if metric else 2.23694)
  return approach_now(sm, started_frame=started_frame, is_metric=metric, limit=limit, map_age_s=map_age_s)


def with_(**kw) -> HS.HudSettings:
  return dataclasses.replace(HS.ALL_ON, **kw)


class FakeParams:
  def __init__(self, values=None, fail=False):
    self.v = dict(values or {})
    self.fail = fail

  def get(self, key, block=False, return_default=False):
    if self.fail:
      raise RuntimeError("UnknownKeyName")
    if key in self.v:
      return self.v[key]
    return DEFAULTS.get(key) if return_default else None


# ------------------------------------------------------------------------------------------- params
class TestHudParams(OpenpilotTestCase):
  def test_every_setting_is_registered_backed_up_and_on_by_default(self):
    keys = PARAMS_KEYS.read_text()
    for key in HS.KEYS:
      m = re.search(r'\{"' + key + r'",\s*\{([^}]*)\}\}', keys)
      assert m, f"{key} is not in params_keys.h; Params would raise UnknownKeyName"
      flags = m.group(1)
      assert "PERSISTENT" in flags and "BACKUP" in flags, f"{key}: a setting, kept and backed up"
      if key == HS.PARAM_RADAR_DOTS:
        assert "BOOL" in flags and '"0"' in flags, f"{key}: the diagnostic defaults to off (test_radar_dots.py)"
      elif key == HS.PARAM_DISTANCE_BARS:
        assert "BOOL" in flags and '"0"' in flags, f"{key}: hidden unless he asks for them"
      else:
        assert "BOOL" in flags and '"1"' in flags, f"{key} defaults to on"
    assert set(HS.FIELDS) == set(HS.ALL_PARAMS) and len(HS.ALL_PARAMS) == 9  # FORK(NSW-CAMERAS) + HudCameraAlerts, FORK(CLOSE-FOLLOW) + HudCloseFollow
    assert HS.KEYS == HS.ALL_PARAMS + (HS.PARAM_RADAR_DOTS, HS.PARAM_DISTANCE_BARS)
    assert {f.name for f in dataclasses.fields(HS.HudSettings)} == set(HS.FIELDS.values()) | {"radar_dots", "distance_bars"}

  def test_the_built_params_library_knows_them(self):
    params = Params()
    for key, value in DEFAULTS.items():
      assert params.get(key, return_default=True) == value, key
    assert HS.read_settings(params) == HS.ALL_ON

  def test_each_param_switches_only_its_piece(self):
    params = Params()
    for key, field in HS.FIELDS.items():
      params.put_bool(key, False, block=True)
      s = HS.read_settings(params)
      assert getattr(s, field) is False
      assert s == with_(**{field: False}), key
      params.put_bool(key, True, block=True)

  def test_unreadable_params_draw_the_stock_screen(self):
    # a build whose params library predates the keys: everything off, not half a HUD
    assert HS.read_settings(FakeParams(fail=True)) == HS.ALL_OFF
    assert HS.read_settings(FakeParams()) == HS.ALL_ON

  def test_the_distance_bars_are_the_one_key_whose_off_is_not_stock(self):
    # 2026-12-27: hidden as installed; the stock screen has them, and so has a build that cannot read the key
    assert not HS.ALL_ON.distance_bars and HS.ALL_OFF.distance_bars and HS.HudSettings().distance_bars
    params = Params()
    try:
      params.put_bool(HS.PARAM_DISTANCE_BARS, True, block=True)
      assert HS.read_settings(params) == with_(distance_bars=True), "and it switches nothing else"
    finally:
      params.remove(HS.PARAM_DISTANCE_BARS)
    stock = {**dict.fromkeys(HS.ALL_PARAMS, False), HS.PARAM_DISTANCE_BARS: True}
    assert HS.read_settings(FakeParams(stock)) == HS.ALL_OFF, "every piece off and the bars on: the stock screen"

  def test_params_are_read_at_most_once_a_second(self):
    t = [0.0]
    params = FakeParams()
    r = HS.HudSettingsReader(params_fn=lambda: params, clock=lambda: t[0])
    assert r.get() == HS.ALL_ON and r.reads == 1
    params.v[HS.PARAM_APPROACHING_LIMIT] = False
    for dt in (0.016, 0.5, 0.99):
      t[0] = dt
      assert r.get().approaching_limit and r.reads == 1, "re-read inside a second"
    t[0] = 1.0
    assert not r.get().approaching_limit and r.reads == 2
    params.v[HS.PARAM_APPROACHING_LIMIT] = True
    assert r.get(force=True).approaching_limit and r.reads == 3

  def test_the_reader_starts_with_everything_off(self):
    # before its first read (the first frame) nothing is drawn
    assert HS.HudSettingsReader(params_fn=FakeParams).settings == HS.ALL_OFF


class TestRetiredKeys(OpenpilotTestCase):
  """Round 5 removed the live speed, the sign, its zone styling, the next lower limit and the old confirm drawing, and
  2026-12-27 the stop timer, the planned stop's distance and the choice between two cards for the limit. A retired key read
  anywhere would raise UnknownKeyName (a read with no default) or silently do nothing: it must not appear in code, the
  params table, or sunnylink's settings."""
  def test_no_removed_key_is_read_anywhere(self):
    me = Path(__file__).resolve()
    hits = []
    for pattern in ("**/*.py", "**/*.h", "**/*.cc", "**/*.yaml", "**/*.json"):
      for path in ROOT.glob(pattern):
        if path.resolve() == me or ".venv" in path.parts or "third_party" in path.parts:
          continue
        try:
          text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
          continue
        for i, line in enumerate(text.splitlines(), 1):
          if RETIRED_RE.search(line):
            hits.append(f"{path.relative_to(ROOT)}:{i}: {line.strip()[:120]}")
    assert not hits, "a removed HUD key is still used:\n" + "\n".join(hits)

  def test_the_guard_finds_one(self):
    assert RETIRED_RE.search('params.get("HudLimitSign")') and RETIRED_RE.search("{\"HudStoppedTimer\", {PERSISTENT}}")
    assert not RETIRED_RE.search("HudStoppedBanner HudApproachingLimit HudCompactLimitPrompts")
    assert not set(RETIRED) & set(HS.KEYS)

  def test_a_value_the_device_still_has_does_no_harm(self):
    # his comma has files for the removed keys. The manager deletes what is not in the key table when it starts
    # (Params::clearAll); until then the file is read by nothing, and the settings read as if it were not there
    params = Params()
    # (HudLimitStyle was an INT, and may hold the second card's 1)
    for key in ("HudStoppedTimer", "HudPlannedStop", "HudLimitStyle"):
      assert key.encode() not in params.all_keys() and key not in params.all_keys(), key
      with self.assertRaises(UnknownKeyName):
        params.get_bool(key)
    left = [Path(params.get_param_path(key)) for key in ("HudStoppedTimer", "HudLimitStyle")]
    left[0].parent.mkdir(parents=True, exist_ok=True)
    for f in left:
      f.write_text("1")
    kept = Path(params.get_param_path(HS.PARAM_CURVE))
    params.put_bool(HS.PARAM_CURVE, True, block=True)
    assert HS.read_settings(params) == HS.ALL_ON
    params.clear_all(ParamKeyFlag.CLEAR_ON_MANAGER_START)
    assert not any(f.exists() for f in left) and kept.exists(), "the removed keys' files are gone, a setting's stays"

  def test_a_backup_or_an_app_that_still_has_one_does_no_harm(self):
    # a sunnylink backup made before the update has the key, and an app that has not reloaded the page may still set it:
    # both skip a key this build does not have, and the settings beside it land
    from openpilot.sunnypilot.sunnylink.athena import sunnylinkd
    from openpilot.sunnypilot.sunnylink.backups.manager import BackupManagerSP
    params = Params()
    off, on, style = (base64.b64encode(v).decode() for v in (b"0", b"1", b"1"))
    for how, value in ((lambda v: BackupManagerSP._apply_config(SimpleNamespace(params=params), v), off),
                       (sunnylinkd.saveParams, on)):
      how({"HudLimitStyle": style, HS.PARAM_CURVE: value})
      assert params.get_bool(HS.PARAM_CURVE) == (value == on)
      assert not Path(params.get_param_path("HudLimitStyle")).exists()


# ------------------------------------------------------------------------------------------- the coming limit
class ApproachSim:
  """An ApproachState on a 20 Hz sim clock, as HudBar drives it; put() bumps liveMapDataSP's recv_frame like a
  new 1 Hz message."""
  def __init__(self, settings=HS.ALL_ON, metric=True, sl_mode_on=True):
    self.st, self.t, self.settings, self.metric, self.sl_mode_on = ApproachState(), 100.0, settings, metric, sl_mode_on
    self.map_frame = 10

  def step(self, sm, seconds=0.05, new_map=True) -> Approach | None:
    if new_map:
      self.map_frame += 1
    sm.recv_frame['liveMapDataSP'] = self.map_frame
    a = None
    for _ in range(max(1, int(round(seconds / 0.05)))):
      self.t += 0.05
      a = self.st.update(sm, self.settings, started_frame=5, now=self.t, is_metric=self.metric,
                         speed_limit_mode_on=self.sl_mode_on)
    return a


class TestApproachRules(OpenpilotTestCase):
  def test_a_lower_limit_within_the_window(self):
    a = raw(drive(v=30.3))
    assert a == Approach(limit=100, lower=True, dist=339.0, frac=a.frac) and abs(a.frac - 339.0 / (30.3 * 15)) < 1e-3

  def test_a_higher_limit_too(self):
    # route 10f t 182-194, Bringelly Rd: 50 -> 70 was never shown before round 5
    a = raw(drive(v=50 / KPH, limit=50, ahead=70, ahead_dist=60.0))
    assert a is not None and a.limit == 70 and not a.lower
    assert raw(drive(ahead=110)) is None, "the same limit is not a change"

  def test_outside_15_s_or_500_m_is_hidden(self):
    assert next_window_m(0.0) == 15.0 and next_window_m(10.0) == 150.0 and next_window_m(40.0) == 500.0
    assert raw(drive(v=40.0, ahead_dist=510.0)) is None
    assert raw(drive(v=40.0, ahead_dist=499.0)).limit == 100
    assert raw(drive(v=10.0, ahead_dist=160.0)) is None
    assert raw(drive(v=10.0, ahead_dist=140.0)).limit == 100
    assert raw(drive(ahead_dist=0.0)) is None

  def test_never_at_a_standstill(self):
    assert raw(drive(v=0.0, standstill=True, ahead_dist=10.0)) is None

  def test_only_what_mapd_published_and_never_in_a_tunnel(self):
    # dead reckoning: mapd publishes no next limit; nswZone keeps its own look-ahead for the logs only
    sm = drive(ahead_valid=False, ahead=0, ahead_dist=0.0, nsw_state=4)
    sm['liveMapDataSP'].nswZone.speedLimitAhead = 60 / KPH
    sm['liveMapDataSP'].nswZone.speedLimitAheadDistance = 250.0
    assert raw(sm) is None
    # and should mapd ever publish one there: still nothing (dead reckoning, or GPS still lost after it)
    for state in HM.NSW_NO_LOOKAHEAD:
      assert raw(drive(nsw_state=state)) is None, state
    for state in (0, 1, 2, 3, 5, 6):
      assert raw(drive(nsw_state=state)) is not None, state

  def test_only_while_the_limit_in_force_is_from_the_map(self):
    assert raw(drive(source='map')).limit == 100
    for source in ('car', 'none'):
      assert raw(drive(source=source)) is None, source
    assert raw(drive(valid=False, last_valid=True)).limit == 100, "a held map limit is still the one in force"
    assert raw(drive(valid=False, last_valid=False)) is None

  def test_missing_or_stale_messages(self):
    for kw in ({'lp': False}, {'lp_alive': False}, {'lmd': False}, {'lmd_alive': False}, {'cs_alive': False}):
      assert raw(drive(**kw)) is None, kw

  def test_the_distance_runs_down_between_map_messages(self):
    sm = drive(v=30.0, ahead_dist=339.0)
    assert raw(sm, map_age_s=0.0).dist == 339.0
    assert abs(raw(sm, map_age_s=0.5).dist - (339.0 - 15.0)) < 1e-3
    assert abs(raw(sm, map_age_s=MAP_EXTRAPOLATE_MAX_S).dist - 309.0) < 1e-3
    assert abs(raw(sm, map_age_s=5.0).dist - 309.0) < 1e-3, "a late message: held, not run down further"
    assert raw(sm, map_age_s=-1.0).dist == 339.0
    assert raw(sm, map_age_s=0.5).frac < raw(sm).frac, "the pill drains in between"
    assert raw(drive(v=30.0, ahead_dist=20.0), map_age_s=1.0) is None, "passed it before the next message"

  def test_imperial(self):
    a = raw(drive(v=30.0, limit=100, ahead=90, ahead_dist=300.0), metric=False)
    assert a.limit == round(90 / KPH * 2.23694) == 56 and a.lower

  def test_the_words(self):
    assert approach_text("300 m", False) == "300 m" and approach_text("1.2 km", False) == "1.2 km"
    assert approach_text("Near", False) == "now", "sunnypilot's 'Near' is drawn 'now'"
    assert approach_text("300 m", True) == "now", "held past the look-ahead"
    assert approach_text("600 ft", False) == "600 ft"

  def test_the_setting_and_speed_limit_mode(self):
    assert ApproachSim().step(drive()) is not None
    assert ApproachSim(with_(approaching_limit=False)).step(drive()) is None
    assert ApproachSim(sl_mode_on=False).step(drive()) is None
    assert ApproachSim(HS.ALL_OFF).step(drive()) is None

  def test_held_until_the_limit_in_force_becomes_it(self):
    # route 10f, the M4: the look-ahead ends at 773.75 (11 m), MAX 100 at 774.8 - nothing on screen in between, before
    s = ApproachSim()
    a = s.step(drive(ahead_dist=200.0), 1.0)
    assert a.limit == 100 and not a.held
    assert s.step(drive(ahead_dist=11.0)).dist == 11.0, "the last look-ahead, at the change"
    gone = drive(ahead_valid=False, ahead=0, ahead_dist=0.0)   # mapd stopped publishing it; the resolver still has 110
    for _ in range(int(HM.APPROACH_HOLD_S / 0.05) - 1):
      h = s.step(gone, new_map=False)
      assert h == Approach(limit=100, lower=True, dist=0.0, frac=0.0, held=True)
    assert s.step(drive(limit=100, ahead_valid=False, ahead=0, ahead_dist=0.0)) is None, "the resolver took it: hand-over"
    assert s.step(gone) is None, "and it does not come back"

  def test_held_only_once_the_change_is_reached(self):
    # reached: within APPROACH_NEAR_S of travel, or under 'Near' (50 m; 100 ft imperial)
    assert HM.reached(49.0, 5.0, True) and not HM.reached(51.0, 5.0, True)
    assert HM.reached(60.0, 30.6, True) and not HM.reached(62.0, 30.6, True), "2 s at 110 km/h"
    assert HM.reached(30.0, 5.0, False) and not HM.reached(31.0, 5.0, False), "100 ft"
    # the look-ahead lost 80 m out at 110 km/h: a distance, running down - never a jump to 'now'
    s = ApproachSim()
    s.step(drive(ahead_dist=80.0))
    gone = drive(ahead_valid=False, ahead=0, ahead_dist=0.0)
    a = s.step(gone, new_map=False)
    assert a is not None and not a.held and abs(a.dist - (80.0 - 110 / KPH * 0.05)) < 1e-6, a
    # ... until it is within 2 s of travel: then held 'now'
    seen = [s.step(gone, new_map=False) for _ in range(30)]
    first_held = next(i for i, x in enumerate(seen) if x.held)
    assert all(not x.held and x.dist > 110 / KPH * HM.APPROACH_NEAR_S for x in seen[:first_held]), seen
    assert all(x.held for x in seen[first_held:])

  def test_the_hold_ends(self):
    def held_then(after, seconds=0.05):
      s = ApproachSim()
      s.step(drive(ahead_dist=200.0), 1.0)
      s.step(drive(ahead_dist=20.0))
      assert s.step(drive(ahead_valid=False, ahead=0, ahead_dist=0.0), 0.5).held
      return s.step(after, seconds)
    none = {"ahead_valid": False, "ahead": 0, "ahead_dist": 0.0}
    assert held_then(drive(**none), HM.APPROACH_HOLD_S) is None, "after APPROACH_HOLD_S at most"
    assert held_then(drive(limit=90, **none)) is None, "another limit came"
    assert held_then(drive(v=0.0, standstill=True, **none)) is None, "stopped"
    assert held_then(drive(nsw_state=4, **none)) is None, "into a tunnel"
    assert held_then(drive(lp=False, **none)) is None, "the plan gone"
    assert held_then(drive(source='car', **none)) is None, "a car-sourced limit now"

  def test_a_gap_in_the_look_ahead_runs_the_distance_down_and_a_new_value_replaces_it(self):
    s = ApproachSim()
    s.step(drive(ahead_dist=300.0))
    a = s.step(drive(ahead_valid=False, ahead=0, ahead_dist=0.0), 1.0)
    assert a is not None and not a.held and abs(a.dist - (300.0 - 110 / KPH * 1.0)) < 1e-6, \
      f"one message without it, 300 m out: still a distance, run down by the car's speed - not 'now' {a}"
    a = s.step(drive(ahead_dist=250.0))
    assert a.limit == 100 and not a.held and a.dist == 250.0
    a = s.step(drive(ahead=90, ahead_dist=240.0))
    assert a.limit == 100 and a.dist < 250.0, "FORK(SPEED-LIMIT): another number counts once the map has said it twice"
    a = s.step(drive(ahead=90, ahead_dist=235.0))
    assert a.limit == 90 and a.lower
    # lost for longer than APPROACH_GAP_S, still far out: it goes (and the tunnel, the stop and the hand-over end it too)
    s = ApproachSim()
    s.step(drive(ahead_dist=440.0))
    gone = drive(ahead_valid=False, ahead=0, ahead_dist=0.0)
    assert s.step(gone, HM.APPROACH_GAP_S - 0.05) is not None
    assert s.step(gone, 0.2) is None
    for after in (drive(nsw_state=4, ahead_valid=False), drive(v=0.0, standstill=True, ahead_valid=False),
                  drive(limit=100, ahead_valid=False)):
      s = ApproachSim()
      s.step(drive(ahead_dist=300.0))
      assert s.step(after) is None, "into a tunnel / stopped / the resolver took it"

  def test_the_window_shrinking_as_the_car_slows_is_a_gap(self):
    # 70 at 66 m at 37 km/h (window 154 m); the car brakes to 14 km/h (window 58 m): out of the window, not reached
    s, kw = ApproachSim(), {"limit": 50, "ahead": 70}
    assert s.step(drive(v=37 / KPH, ahead_dist=66.0, **kw)).dist == 66.0
    a = s.step(drive(v=14 / KPH, ahead_dist=66.0, **kw))
    assert a is not None and not a.held and 64.0 < a.dist < 66.0 and a.frac == 1.0, a
    assert s.step(drive(v=14 / KPH, ahead_dist=66.0, **kw), HM.APPROACH_GAP_S + 0.1) is None

  def test_route_10f_braking_for_a_red_light_with_the_70_ahead(self):
    # route 10f t 192.7-201.7 (Bringelly Rd, limit 50 in force throughout): mapd's 1 Hz look-ahead and the car's speed,
    # as logged. Before fix round 1 it drew '70 now' from 194.2 to 202.2 - held over the gap, then the distance clamped
    # under 50 m while mapd said 65 m. Now: 'now' only where mapd's own figure is under 50 m (sunnypilot's 'Near') and
    # the hold after it (3 s at most), then 'in 65 m' as soon as mapd says 65 m, and nothing once the limit in force is
    # no longer the map's
    log = [(37.2, 66.3), (38.0, 54.8), (35.7, 50.8), (33.5, 39.0), (31.2, None), (29.7, None), (27.8, None),
           (25.9, 65.4), (20.9, 60.4), (15.0, 41.2)]
    s, words = ApproachSim(), []
    for k, (v, d) in enumerate(log):
      src = 'none' if k == len(log) - 1 else 'map'
      sm = drive(v=v / KPH, limit=50, ahead=70, ahead_dist=d or 0.0, ahead_valid=d is not None, source=src)
      for i in range(20):
        a = s.step(sm, new_map=i == 0)
        words.append(None if a is None else "now" if a.held or a.dist < HM.NEAR_M else f"in {a.dist:.0f}")
    sec = [words[k * 20:(k + 1) * 20] for k in range(len(log))]
    assert all(w.startswith("in ") for w in sec[0]), sec[0]
    assert sec[3] == ["now"] * 20, f"39 m: 'Near' {sec[3]}"
    held = sum(w == "now" for k in (4, 5, 6) for w in sec[k])
    assert held <= HM.APPROACH_HOLD_S / 0.05, f"held at most APPROACH_HOLD_S after the look-ahead went: {sec[4:7]}"
    assert sec[7][0] == "in 65" and all(w is not None and w.startswith("in ") for w in sec[7]), \
      f"mapd's 65 m is news, not clamped to 'now': {sec[7]}"
    assert all(w.startswith("in ") for w in sec[8]), sec[8]
    assert all(w is None for w in sec[9]), "the limit in force is not the map's any more"

  def test_the_distance_only_counts_down(self):
    # route 10f t 194.2-194.8: the run-down passed 50 m, the next 1 Hz message said 50.8 - 'now', 'in 50 m', 'now'
    s, kw = ApproachSim(), {"v": 50 / KPH, "limit": 50, "ahead": 70}
    assert s.step(drive(ahead_dist=49.0, **kw)).dist == 49.0
    a = s.step(drive(ahead_dist=50.8, **kw))
    assert a.dist == 49.0 and abs(a.frac - 49.0 / next_window_m(50 / KPH)) < 1e-6
    assert s.step(drive(ahead_dist=40.0, **kw)).dist == 40.0
    s.step(drive(v=50 / KPH, limit=50, ahead=60, ahead_dist=81.0))  # FORK(SPEED-LIMIT): said once, not yet
    assert s.step(drive(v=50 / KPH, limit=50, ahead=60, ahead_dist=80.0)).dist == 80.0, "another change: its own distance"
    # ... but only by what a period's run-down could explain, + APPROACH_JUMP_M: more is news (route 10f t 199.7)
    s = ApproachSim()
    s.step(drive(ahead_dist=40.0, **kw))
    slack = 50 / KPH * MAP_EXTRAPOLATE_MAX_S + HM.APPROACH_JUMP_M
    assert s.step(drive(ahead_dist=40.0 + slack - 0.5, **kw)).dist == 40.0
    assert abs(s.step(drive(ahead_dist=40.0 + slack + 0.5, **kw)).dist - (40.0 + slack + 0.5)) < 1e-4

  def test_idempotent_within_a_frame(self):
    s, sm = ApproachSim(), drive(ahead_dist=200.0)
    s.step(sm, 1.0)
    gone = drive(ahead_valid=False, ahead=0, ahead_dist=0.0)
    first = s.st.update(gone, HS.ALL_ON, started_frame=5, now=s.t, is_metric=True, speed_limit_mode_on=True)
    assert first is not None and not first.held, "the same frame: the answer already given"


# ------------------------------------------------------------------------------------------- sla-flash: a speed not set yet
class TestArmFlash(OpenpilotTestCase):
  """FORK(SPEED-LIMIT): sla-flash. A new speed that is not set yet flashes in the side panel at the Elesys radar's own rhythm
  (lit 0.4 s, dim 0.2 s), as on the dash (hud_bar.HudBar; test_hud_bar.py)."""
  def test_the_rhythm(self):
    assert (HM.ARM_FLASH_ON_S, HM.ARM_FLASH_OFF_S) == (0.4, 0.2)
    assert all(HM.arm_flash(i / 1000) == 1.0 for i in range(400)), "lit on [0, 0.4)"
    assert all(HM.arm_flash(i / 1000) == HM.ARM_FLASH_FLOOR for i in range(400, 600)), "dim on [0.4, 0.6)"
    assert HM.arm_flash(0.6) == 1.0 and HM.arm_flash(1.0) == HM.ARM_FLASH_FLOOR and HM.arm_flash(1.2) == 1.0, "period 0.6"
    assert HM.arm_flash(-1.0) == 1.0, "lit from the first frame"
    assert 1.0 / (HM.ARM_FLASH_ON_S + HM.ARM_FLASH_OFF_S) < 3.0, "under the 3 Hz photosensitivity line"
    assert 0.0 < HM.ARM_FLASH_FLOOR < 0.5, "dim, never gone"
    # the cluster's: 4 sends lit, 2 blank at 10 Hz - the same 0.4 s / 0.2 s
    from opendbc.car.honda import hondacan
    assert hondacan.NOW_FLASH_ON / 10 == HM.ARM_FLASH_ON_S
    assert (hondacan.NOW_FLASH_PERIOD - hondacan.NOW_FLASH_ON) / 10 == HM.ARM_FLASH_OFF_S
    assert [hondacan.now_flash_speed(80, k) for k in range(7)] == [80] * 4 + [255] * 2 + [80]

  def test_the_reference_words(self):
    # not drawn any more (the panel's box has the key): what the planner's own offer is tested against
    assert HM.press_words(True, 50) == "press - to set 50" and HM.press_words(False, 80) == "press + to set 80"
    assert HM.press_words(True, 0) == ""
    assert HM.now_prompt(50, 60, is_metric=True) == HM.press_words(True, 50)
    assert HM.prompt_parts("press - to set 100") == ("press", "to set 100") and HM.prompt_parts("sets 80 at sign") is None

  def test_what_flashes(self):
    assert HM.flash_speed(None) == 0.0
    assert HM.flash_speed(SimpleNamespace(armedSpeed=0.0, flashSpeed=22.2)) == 22.2, "the plan's own field, when it has one"
    assert HM.flash_speed(SimpleNamespace(armedSpeed=22.2, flashSpeed=0.0)) == 0.0, "and its 0 is steady"
    assert HM.flash_speed(SimpleNamespace(armedSpeed=22.2)) == 22.2, "a plan without it: the press held before the sign"


# ------------------------------------------------------------------------------------------- the curve's rules
def curve_sm(v=50 / KPH, long_active=True, scc=None, scc_src=None, v_target=37 / KPH, map_turning=False, yaw=-0.1, missing=()):
  """Every message the curve reads, this drive's and arriving; `missing` leaves services out. The car at 50 km/h, so the
  default 37 km/h curve target is one it is slowing for."""
  sm = FakeSM()
  if 'carState' not in missing:
    cs = sm.put('carState')
    cs.vEgo = cs.vEgoCluster = v
  if 'modelV2' not in missing:
    m = sm.put('modelV2')
    m.velocity.x = [8.0] * len(ModelConstants.T_IDXS)
    m.orientationRate.z = [yaw * min(1.0, t) for t in ModelConstants.T_IDXS]
  if 'carControl' not in missing:
    sm.put('carControl').longActive = long_active
  if 'longitudinalPlanSP' not in missing:
    p = sm.put('longitudinalPlanSP')
    if scc is not None:
      p.smartCruiseControl.vision.state = scc
      p.smartCruiseControl.vision.active = scc in ('entering', 'turning', 'leaving')
      p.smartCruiseControl.vision.vTarget = v_target
    if map_turning:
      p.smartCruiseControl.map.state = 'turning'
      p.smartCruiseControl.map.active = True
      p.smartCruiseControl.map.vTarget = v_target
    p.longitudinalPlanSource = scc_src or ('sccVision' if scc else 'sccMap' if map_turning else 'cruise')
  return sm


class Curve:
  """A CurveState driven at 20 Hz on a sim clock, as HudBar drives it."""
  def __init__(self, settings=HS.ALL_ON, metric=True):
    self.s, self.t, self.settings, self.metric = HM.CurveState(), 100.0, settings, metric

  def step(self, sm, seconds=0.05) -> HM.CurveFrame | None:
    f = None
    for _ in range(max(1, int(round(seconds / 0.05)))):
      self.t += 0.05
      f = self.s.update(sm, self.settings, started_frame=STARTED, now=self.t, is_metric=self.metric)
    return f

  def frames(self, sm, seconds) -> list[HM.CurveFrame | None]:
    return [self.step(sm) for _ in range(int(round(seconds / 0.05)))]


STARTED = 5  # the drive's started_frame; FakeSM.put() receives at frame 10


class TestCurveRules(OpenpilotTestCase):
  def test_a_curve(self):
    f = Curve().step(curve_sm(scc='entering'), 1.0)
    assert f is not None and abs(f.v - 37 / KPH) < 1e-4 and f.left
    assert (f.num, f.unit) == ("35", "km/h"), "5 km/h steps"
    f = Curve().step(curve_sm(scc='turning', yaw=0.1), 1.0)
    assert f is not None and not f.left, "a positive yaw rate (z down) is a right curve"
    f = Curve(metric=False).step(curve_sm(scc='entering', v_target=38 / KPH), 1.0)
    assert (f.num, f.unit) == ("25", "mph"), "38 km/h = 23.6 mph: 5 mph steps"

  def test_a_curve_only_while_the_car_is_slowing_for_it(self):
    # route 10f t 2050: the motorway, a lane change, smart cruise control limiting with a target AT or over the car's speed ('87 km/h'
    # at 83 km/h, accelerating) - nothing to slow for, nothing shown
    for target in (83, 84, 87, 89):
      assert Curve().step(curve_sm(scc='entering', v=83 / KPH, v_target=target / KPH), 2.0) is None, target
    # it appears 2 km/h under the car's speed ...
    r = Curve()
    assert r.step(curve_sm(scc='entering', v=50 / KPH, v_target=49 / KPH), 1.0) is None
    assert r.step(curve_sm(scc='entering', v=50 / KPH, v_target=47 / KPH), 1.0) is not None
    # ... stays while the car settles on the target and a little over (turning) ...
    assert all(f is not None for f in r.frames(curve_sm(scc='turning', v=47 / KPH, v_target=49.5 / KPH), 2.0))
    # ... and goes, after the debounce, once the target is 3 km/h or more over the car's speed
    held = r.frames(curve_sm(scc='turning', v=47 / KPH, v_target=51 / KPH), HM.CURVE_OFF_S - 0.05)
    assert all(f is not None for f in held)
    assert r.step(curve_sm(scc='turning', v=47 / KPH, v_target=51 / KPH), 0.1) is None

  def test_the_curve_figure_holds_between_steps(self):
    assert [HM.curve_figure(v / KPH, True, None) for v in (37.4, 37.6, 2.0, 112.4)] == [35, 40, 5, 110]
    assert HM.curve_figure(58.0 / KPH, True, 55) == 55 and HM.curve_figure(59.1 / KPH, True, 55) == 60
    assert HM.curve_figure(51.6 / KPH, True, 55) == 55 and HM.curve_figure(51.4 / KPH, True, 55) == 50
    assert HM.curve_figure(38 / KPH, False, None) == 25, "mph"
    # route 10f t 336: the target ran 58-57-58-57 within half a second, and the whole-unit figure with it
    r, figures = Curve(), []
    for target in (55.0, 58.0, 57.0, 58.4, 57.2, 59.0, 56.9, 58.2) * 3:
      f = r.step(curve_sm(scc='entering', v=62 / KPH, v_target=target / KPH), 0.1)
      if f is not None:
        figures.append(f.num)
    assert figures and set(figures) == {"55"}, figures

  def test_a_curve_only_while_it_is_the_limit(self):
    for state in ('disabled', 'enabled', 'leaving', 'overriding'):
      assert Curve().step(curve_sm(scc=state, scc_src='sccVision'), 1.0) is None, state
    for src in ('cruise', 'speedLimitAssist', 'sccMap'):
      assert Curve().step(curve_sm(scc='entering', scc_src=src), 1.0) is None, f"{src} is the limit"
    sm = curve_sm(scc='entering')
    sm['longitudinalPlanSP'].smartCruiseControl.vision.active = False
    assert Curve().step(sm, 1.0) is None
    assert Curve().step(curve_sm(scc='entering', v_target=255.0), 1.0) is None, "the 'unset' target"
    assert Curve().step(curve_sm(scc='entering', v_target=0.0), 1.0) is None

  def test_a_map_curve(self):
    f = Curve().step(curve_sm(map_turning=True, v_target=45 / KPH), 1.0)
    assert f is not None and (f.num, f.unit) == ("45", "km/h") and abs(f.v - 45 / KPH) < 1e-4
    assert Curve().step(curve_sm(map_turning=True, scc_src='cruise'), 1.0) is None

  def test_the_curve_keeps_its_direction_when_the_model_sees_none(self):
    r = Curve()
    assert r.step(curve_sm(scc='entering', yaw=0.1), 1.0).left is False
    assert r.step(curve_sm(scc='entering', yaw=0.0), 0.5).left is False
    assert Curve().step(curve_sm(scc='entering', missing=('modelV2',)), 1.0) is not None, \
      "the curve needs no model: the arrow just keeps its last direction"

  def test_the_driver_taking_the_speed_hides_the_curve_on_the_frame(self):
    # route 10f: the gas at t 338.0, the brake at t 2285.4 - it used to stay 0.5 s
    r = Curve()
    assert r.step(curve_sm(scc='entering'), 1.0) is not None
    assert r.step(curve_sm(scc='overriding', scc_src='cruise')) is None, "the gas: smart cruise overriding"
    r = Curve()
    assert r.step(curve_sm(scc='entering'), 1.0) is not None
    assert r.step(curve_sm(scc='entering', long_active=False)) is None, "the brake: openpilot lets go"
    sm = curve_sm(map_turning=True)
    sm['longitudinalPlanSP'].smartCruiseControl.map.state = 'overriding'
    assert Curve().step(sm, 1.0) is None, "the map's own override state too"
    # back only through the debounce, as at first
    assert r.step(curve_sm(scc='entering')) is None
    assert r.step(curve_sm(scc='entering'), HM.CURVE_ON_S) is not None
    # stale carControl says nothing about the driver: the curve stays
    sm = curve_sm(scc='entering', long_active=False)
    sm.alive['carControl'] = False
    assert Curve().step(sm, 1.0) is not None

  def test_a_moment_out_of_its_states_does_not_flash_the_curve(self):
    r = Curve()
    assert r.step(curve_sm(scc='entering'), 1.0) is not None
    assert all(f is not None for f in r.frames(curve_sm(scc='enabled', scc_src='cruise'), 0.4))
    assert r.step(curve_sm(scc='entering')) is not None
    assert r.step(curve_sm(scc='enabled', scc_src='cruise'), HM.CURVE_OFF_S + 0.05) is None

  def test_it_shows_after_the_debounce(self):
    r, sm = Curve(), curve_sm(scc='entering')
    assert all(f is None for f in r.frames(sm, HM.CURVE_ON_S)), "not before it has held 0.3 s"
    assert r.step(sm) is not None

  def test_the_toggle(self):
    sm, off = curve_sm(scc='entering'), dataclasses.replace(HS.ALL_ON, curve=False)
    assert Curve(off).step(sm, 1.0) is None
    assert Curve(HS.ALL_OFF).step(sm, 1.0) is None
    # switched off mid-curve: gone on the frame, and back on it starts over (the debounce again)
    r = Curve()
    assert r.step(sm, 1.0) is not None
    r.settings = off
    assert r.step(sm) is None
    r.settings = HS.ALL_ON
    assert r.step(sm) is None and r.step(sm, HM.CURVE_ON_S) is not None

  def test_missing_or_stale_messages_never_raise(self):
    assert Curve().step(FakeSM(), 1.0) is None, "nothing received"
    for svc in ('carState', 'modelV2', 'carControl', 'longitudinalPlanSP'):
      frames = [Curve().step(curve_sm(scc='entering', missing=(svc,)), 1.0)]
      sm = curve_sm(scc='entering')
      sm.alive[svc] = False
      frames.append(Curve().step(sm, 1.0))
      sm = curve_sm(scc='entering')
      sm.recv_frame[svc] = STARTED - 1   # last drive's
      frames.append(Curve().step(sm, 1.0))
      needed = svc in ('carState', 'longitudinalPlanSP')
      assert all((f is None) == needed for f in frames), f"{svc}: {frames}"

  def test_the_planned_stop_is_the_road_views(self):
    # 2026-12-27: the distance top right is gone, and nothing of the plan's stop is read here; openpilot 1.0's own white
    # bar on the road shows it, on this car as on any other (sync1207's D9 had hidden it here), with three corrections -
    # across the path on a bend, no blinking while the plan hovers, over the bottom fade - and faint while openpilot does not
    # brake for it (test_hud_road.py)
    for gone in ("plan_stop_m", "stop_figure", "fmt_stop_dist", "RAIL_STOP", "HudFrame", "build_frame", "TIMER_DELAY_S"):
      assert not hasattr(HM, gone), gone
    src = MODEL_VIEW.read_text(encoding="utf-8")
    assert "_stop_bar_hidden" not in src and "HONDA_ELESYS" not in src
    forks = [line for line in src.splitlines() if "FORK(HUD)" in line and "radar" not in line.lower()]
    ours = ("STOP_HOLD_SPEED", "red light", "at the path", "bar stays up", "openpilot brakes for", "STOP_BRAKE_HOLD", "draw_stop_bar", "fade")
    assert len(forks) == 12 and all(any(word in f for word in ours) for f in forks), \
      f"the radar dots and the stop bar's three corrections and strength are all of the HUD there: {forks}"
    assert "visible = available and planning_stop and d_stop < MAX_DRAW_DISTANCE and len(lane) > 0\n    # FORK(HUD): brighter" in src
    # drawn once a frame, over the fade and under everything else: the dots, the alerts, the HUD
    marked(ROAD_VIEW, ("self._model_renderer.draw_stop_bar()",), window=0)
    road = ROAD_VIEW.read_text(encoding="utf-8")
    order = [road.index(x) for x in ("rl.draw_texture_ex(self._fade_texture", "self._model_renderer.draw_stop_bar()", ".radar_dots.draw(",
                                     "self._alert_renderer.render(", "self._hud_renderer.render(")]
    assert order == sorted(order) and road.count("draw_stop_bar") == 1, order

  def test_the_owners_text_does_not_promise_the_whole_stop(self):
    # on the owner's recordings the driver finished most of the approaches with a bright bar himself
    features = (REPO / "FEATURES-elesys.md").read_text(encoding="utf-8")
    bar = next(" ".join(p.split()) for p in features.split("\n- ") if p.startswith("**A white bar across your lane"))
    assert "Bright means that it is braking for it now, not that it will manage the whole stop" in bar, bar

  def test_the_owners_text_explains_every_word_on_the_panel(self):
    # 'now' stands there where no key is asked for: the owner's text says that there is nothing to press then
    features = " ".join((REPO / "FEATURES-elesys.md").read_text(encoding="utf-8").split())
    limits = features[features.index("A new speed limit, in the order you see it"):features.index("Nothing of this covers the road")]
    for word in ("'still 80'", "'press'", "'at sign'", "'now'"):
      assert word in limits, word
    assert "say 'now' and there is no box, there is nothing to press" in limits, limits


# ------------------------------------------------------------------------------------------- FORK(CLOSE-FOLLOW): the mark
def cf_sm(live=True, tightening=True, active=True, requested=True, enabled=True, standstill=None):
  sm = FakeSM()
  c = sm.put(HM.CLOSE_FOLLOW_SERVICE)
  c.mode, c.live, c.switchOn = 2 if live else 1, live, live
  c.tightening, c.active, c.requested = tightening, active, requested
  sm.put('selfdriveState').enabled = enabled
  if standstill is not None:
    sm.put('carState').standstill = standstill
  return sm


class TestCloseFollowCue(OpenpilotTestCase):
  def run_cue(self, cue, sm, seconds, t):
    out = []
    for _ in range(int(round(seconds / 0.05))):
      t[0] += 0.05
      out.append(cue.update(sm, HS.ALL_ON, started_frame=STARTED, now=t[0]))
    return out

  def test_debounced_while_close_follow_is_in(self):
    cue, t = HM.CloseFollowCue(), [100.0]
    on = self.run_cue(cue, cf_sm(), 1.0, t)
    assert not any(on[:9]) and all(on[10:]), f"on after {HM.CUE_ON_S} s {on}"
    # still in, just not raising the plan this moment: held CUE_OFF_S
    held = self.run_cue(cue, cf_sm(tightening=False), 1.5, t)
    assert all(held[:19]) and not any(held[20:]), f"held {HM.CUE_OFF_S} s {held}"

  def test_gone_on_the_frame_close_follow_drops_out_or_openpilot_disengages(self):
    # the release13 review: 1.15 s after a trip or a disengage, and back alone on a disengaged screen
    for why, kw in (("a trip (close follow does nothing)", {'tightening': False, 'active': False}),
                    ("a stale tightening flag with close follow out", {'active': False}),
                    ("the planner's disengage", {'tightening': False, 'active': False, 'requested': False}),
                    ("openpilot disengaged", {'enabled': False}),
                    ("shadow", {'live': False})):
      cue, t = HM.CloseFollowCue(), [100.0]
      assert self.run_cue(cue, cf_sm(), 1.0, t)[-1]
      out = self.run_cue(cue, cf_sm(**kw), 2.0, t)
      assert not any(out), f"{why}: gone on the first frame and never back {out}"
      back = self.run_cue(cue, cf_sm(), 1.0, t)
      assert not any(back[:9]) and back[-1], f"{why}: back in again only after the on-debounce {back}"

  def test_never_at_a_standstill(self):
    # release13 verification, round 2: the mark showed at a standstill. The planner no longer sets tightening there, and
    # the car standing (a fresh carState) hides it on the frame - the off-debounce does not carry it into the stop - even
    # with a stale tightening flag; moving again, it is back only after the on-debounce
    cue, t = HM.CloseFollowCue(), [100.0]
    assert self.run_cue(cue, cf_sm(standstill=False), 1.0, t)[-1]
    for kw in ({'tightening': False}, {}):
      out = self.run_cue(cue, cf_sm(standstill=True, **kw), 1.5, t)
      assert not any(out), f"standing {kw}: gone on the first frame {out}"
    back = self.run_cue(cue, cf_sm(standstill=False), 1.0, t)
    assert not any(back[:9]) and back[-1], back
    stale = cf_sm(standstill=True)
    stale.recv_frame['carState'] = STARTED - 1   # last drive's carState: not this drive's standstill
    assert self.run_cue(HM.CloseFollowCue(), stale, 1.0, [100.0])[-1]


# ------------------------------------------------------------------------------------------- the alerts' rules
def prompt(name, status=1, visual=None, et="warning", text1="take control", text2="") -> SimpleNamespace:
  """manualRestart or steerSaturated as the UI gets it; visual None: the one it is raised with."""
  visual = int(HM.PROMPT_TYPES[name][1]) if visual is None else visual
  return SimpleNamespace(alert_type=f"{name}/{et}", text1=text1, text2=text2, status=status, visual_alert=visual)


class TestTakeControlPrompts(OpenpilotTestCase):
  """HudStoppedBanner (2026-12-26): the standstill prompt is upstream's orange wheel alone, the steering limit a small banner
  and the wheel."""
  NAMES = {'manualRestart': HM.COMPACT_STANDSTILL_KIND, 'steerSaturated': HM.COMPACT_STEER_KIND}

  def test_the_two_and_their_setting(self):
    assert set(HM.PROMPT_TYPES) == set(self.NAMES)
    for name, kind in self.NAMES.items():
      assert HM.compact_kind(prompt(name), HS.ALL_ON) == kind, name
      assert HM.compact_kind(prompt(name), with_(stopped_banner=False)) == HM.COMPACT_NONE, f"{name}: off, the stock alert"
      assert HM.compact_kind(prompt(name), HS.ALL_OFF) == HM.COMPACT_NONE, name
      only = dataclasses.replace(HS.ALL_OFF, stopped_banner=True)
      assert HM.compact_kind(prompt(name), only) == kind, f"{name}: by this setting alone"

  def test_the_standstill_prompt_draws_nothing_whatever_the_car_ahead_does(self):
    # nothing over the road, so the MAX number is free to show; and no state, no radar: nothing can bring the full-screen
    # prompt back (until 2026-12-26 the car ahead moving off did)
    assert HM.frees_top_icons(prompt('manualRestart'), HS.ALL_ON)
    assert not HM.frees_top_icons(prompt('manualRestart'), with_(stopped_banner=False))
    for gone in ("StandstillBanner", "LEAD_DEPART_S", "LEAD_DEPART_V", "short_line2"):
      assert not hasattr(HM, gone), gone
    for src in (HUD_ALERTS, HUD_RENDERER_SP, ROAD_VIEW):
      assert "standstill_banner" not in src.read_text(encoding="utf-8"), src.name
    assert "radarState" not in HUD_ALERTS.read_text(encoding="utf-8")

  def test_the_steering_limit_is_one_word_from_the_wheel_alone(self):
    src = Path(HM.__file__).read_text(encoding="utf-8")
    assert src.count("\nSTEER_LIMIT_ALERT = ") == 1 and HM.STEER_LIMIT_ALERT in ("banner", "wheel")
    chosen = HM.STEER_LIMIT_ALERT
    try:
      for how, free in (("banner", False), ("wheel", True)):
        HM.STEER_LIMIT_ALERT = how
        assert HM.compact_kind(prompt('steerSaturated'), HS.ALL_ON) == HM.COMPACT_STEER_KIND, how
        assert HM.frees_top_icons(prompt('steerSaturated'), HS.ALL_ON) == free, f"{how}: a banner has the place, the wheel not"
    finally:
      HM.STEER_LIMIT_ALERT = chosen
    assert HM.compact_text(prompt('steerSaturated', text2="turn exceeds limit")) == ("TAKE CONTROL", "turn exceeds limit")

  def test_SAFETY_only_as_they_are_raised_today(self):
    # any other type, status or visual under the same name - a critical one above all - is drawn as stock
    for name in self.NAMES:
      for et in ("noEntry", "softDisable", "immediateDisable", "userDisable", "permanent", "enable", ""):
        assert HM.compact_kind(prompt(name, et=et), HS.ALL_ON) == HM.COMPACT_NONE, f"{name}/{et}"
      for status in (0, 2):
        assert HM.compact_kind(prompt(name, status=status), HS.ALL_ON) == HM.COMPACT_NONE, (name, status)
      for visual in (0, *VISUALS):
        if visual != int(HM.PROMPT_TYPES[name][1]):
          assert HM.compact_kind(prompt(name, visual=visual), HS.ALL_ON) == HM.COMPACT_NONE, (name, visual)
      for t1, t2 in (("openpilot Unavailable", "x"), ("x", "openpilot unavailable")):
        assert HM.compact_kind(prompt(name, text1=t1, text2=t2), HS.ALL_ON) == HM.COMPACT_NONE, (name, t1, t2)

  def test_the_wheel_is_upstreams(self):
    # what is left of the prompt is upstream's own: it must still turn the wheel orange for both of them
    road = ROAD_VIEW.read_text(encoding="utf-8")
    assert "self._hud_renderer.set_wheel_critical_icon(warning and event not in DM_ALERTS)" in road
    warning = road[road.index("    warning = showing"):road.index("    self._hud_renderer.set_wheel_critical_icon(warning")]
    assert "alert_to_render.status != log.SelfdriveState.AlertStatus.normal" in warning and \
      "alert_to_render.visual_alert == VisualAlert.steerRequired" in warning
    assert "FORK" not in warning

  def test_the_wheel_is_orange_whatever_openpilots_status(self):
    # upstream colors its wheel's warning only as strongly as openpilot steers (ENGAGED, LAT_ONLY): stopped with cruise on
    # and lane centering off (LONG_ONLY), or with the driver overriding, the small prompt would show nothing at all
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_renderer import PromptStatus
    from openpilot.selfdrive.ui.ui_state import UIStatus

    class Fade:
      def __init__(self, now):
        self.now = now
      def weight(self, status):
        return float(status == self.now)
      def color(self, colors):
        return colors.get(self.now)
    for now, want in ((UIStatus.ENGAGED, 1.0), (UIStatus.LAT_ONLY, 1.0), (UIStatus.LONG_ONLY, 1.0), (UIStatus.OVERRIDE, 1.0),
                      (UIStatus.DISENGAGED, 0.0)):
      s = PromptStatus(Fade(now), 1.0)
      assert s.weight(UIStatus.ENGAGED) + s.weight(UIStatus.LAT_ONLY) == want, now
      assert s.weight(UIStatus.DISENGAGED) == (now == UIStatus.DISENGAGED) and s.color({now: "its own"}) == "its own", now
      faded = PromptStatus(Fade(now), 0.0)
      assert all(faded.weight(st) == Fade(now).weight(st) for st in UIStatus), f"{now}: no warning, upstream's wheel"
    src = HUD_RENDERER_SP.read_text(encoding="utf-8")
    wheel = src[src.index("  def _draw_steering_wheel"):src.index("  def _draw_set_speed")]
    assert "if self._wheel_prompt:" in wheel and "self._status = status" in wheel[wheel.index("finally:"):], "put back at once"

  def test_only_the_two_small_prompts_change_the_wheel(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_alerts import small_prompt
    for name in self.NAMES:
      assert small_prompt(prompt(name), HS.ALL_ON) and not small_prompt(prompt(name), with_(stopped_banner=False)), name
      assert not small_prompt(prompt(name, status=2), HS.ALL_ON), f"{name}: critical, the stock screen and wheel"
    assert not small_prompt(None, HS.ALL_ON)
    for name, et, a in every_alert():
      if name not in self.NAMES:
        assert not small_prompt(ui_alert(name, et, a), HS.ALL_ON), f"{name}/{et}"


class TestTheSpeedAPressSets(OpenpilotTestCase):
  def test_it_is_what_the_confirm_stores_and_max_then_shows(self):
    # cruise_ext.py: v_cruise_kph = clip(round(speed_limit_final_last_kph, 1), v_cruise_min, V_CRUISE_MAX); the MAX number
    # then shows round(v_cruise * KM_TO_MILE) in mph. The constants are the ones the confirm and the MAX number use.
    from openpilot.sunnypilot.selfdrive.car import cruise_ext
    from openpilot.sunnypilot.selfdrive.car.intelligent_cruise_button_management.helpers import get_minimum_set_speed
    from openpilot.selfdrive.ui.mici.onroad import hud_renderer
    assert (HM.CRUISE_MIN_KPH, HM.CRUISE_MAX_KPH) == (cruise_ext.V_CRUISE_MIN, cruise_ext.V_CRUISE_MAX)
    assert HM.KM_TO_MILE == hud_renderer.KM_TO_MILE
    for metric in (True, False):
      assert HM.cruise_min_kph(metric, False) == get_minimum_set_speed(metric) and HM.cruise_min_kph(metric, True) == 8

    def target(limit, metric=True, percent=0.0, pcm=True):
      return HM.confirm_target(limit, is_metric=metric, offset_type=HM.OFFSET_PERCENT, offset_value=percent, pcm_cruise_speed=pcm)
    assert target(50) == 50 and target(0) == 0
    assert HM.confirm_target(50, is_metric=True, offset_type=HM.OFFSET_FIXED, offset_value=-3) == 47
    # a .5 tie in mph: 50 mph + 5 % is 84.49 km/h, stored as 84.5 = 52.506 mph -> MAX shows 53 (not round(52.50) = 52)
    assert target(50, metric=False, percent=5) == 53
    # under the floor: a 10 km/h shared zone on a button-managed car sets 30; with pcmCruiseSpeed 8 is the floor
    assert target(10, pcm=False) == 30 and target(10) == 10 and target(5) == 8
    # over the top: no more than V_CRUISE_MAX
    assert target(160) == 145
    # a % offset: 45 km/h + 10 % = 49.5, stored 49.5, shown 50 (round half even: 50)
    assert target(45, percent=10) == 50

  def test_the_question_has_one_place(self):
    # the panel's box is the planner's question (assist.askKey, askTarget), never read from the alert's words; the alert
    # over the road is drawn as nothing exactly when a key takes it - or as the banner no box stands for
    bar = HUD_BAR.read_text(encoding="utf-8")
    assert "assist.askKey" in bar and "assist.askTarget" in bar and "confirm_lower" not in bar and "frame_alert" not in bar
    for gone in ("pending_max", "confirm_target(", "def box_alert", "def _draw_confirm", "confirm_banner"):
      assert gone not in HUD_ALERTS.read_text(encoding="utf-8"), gone


# ------------------------------------------------------------------------------------------- compact alerts
def ui_alert(name, et, a):
  """The alert as the UI gets it from selfdriveState (alert_renderer.get_alert)."""
  return SimpleNamespace(alert_type=f"{name}/{et}", text1=a.alert_text_1, text2=a.alert_text_2, size=int(a.alert_size),
                         status=int(a.alert_status), visual_alert=int(a.visual_alert), priority=int(a.priority))


def pre_active_alerts():
  """speedLimitPreActive's alert is a callback: both its branches (non-PCM: '+', '-', none; PCM long), metric and not."""
  from openpilot.sunnypilot.selfdrive.selfdrived import events as ev_sp
  out = []
  for pcm in (False, True):
    for set_kph, limit_kph in ((50, 80), (80, 50), (60, 60)):
      for metric in (True, False):
        cp = SimpleNamespace(openpilotLongitudinalControl=True, pcmCruise=pcm)
        cs = SimpleNamespace(vCruiseCluster=float(set_kph))
        res = SimpleNamespace(speedLimitFinalLast=limit_kph / KPH)
        sm = {'longitudinalPlanSP': SimpleNamespace(speedLimit=SimpleNamespace(resolver=res)),
              'controlsState': SimpleNamespace(deprecated=SimpleNamespace(vCruise=0.0))}
        for mici in (True, False):
          saved, ev_sp.IS_MICI = ev_sp.IS_MICI, mici
          try:
            out.append(ev_sp.speed_limit_pre_active_alert(cp, cs, sm, metric, 0, None))
          finally:
            ev_sp.IS_MICI = saved
  return out


def every_alert():
  """(event name, event type, Alert) for every alert of every event, openpilot's and sunnypilot's - the callbacks
  only where they can be evaluated without a car (speedLimitPreActive's, the one on the lists)."""
  from openpilot.selfdrive.selfdrived.events import EVENTS, EVENT_NAME
  from openpilot.sunnypilot.selfdrive.selfdrived.events import EVENTS_SP, EVENT_NAME_SP
  from openpilot.sunnypilot.selfdrive.selfdrived.events_base import Alert
  out = []
  for table, names in ((EVENTS, EVENT_NAME), (EVENTS_SP, EVENT_NAME_SP)):
    for ev, by_type in table.items():
      for et, a in by_type.items():
        if isinstance(a, Alert):
          out.append((names[ev], et, a))
        elif names[ev] == HM.CONFIRM_EVENT:
          out += [(names[ev], et, x) for x in pre_active_alerts()]
  return out


LISTED = HM.COMPACT_LIMIT | HM.COMPACT_DISENGAGE | HM.COMPACT_TURN
PROMPTS = {'manualRestart', 'steerSaturated'}   # the two take-control prompts: the only ones above normal ever drawn small
VISUALS = [v for k, v in HM.VisualAlert.schema.enumerants.items() if k != 'none']   # fcw, steerRequired, ...


class TestCompactAlerts(OpenpilotTestCase):
  def test_the_lists(self):
    assert HM.COMPACT_LIMIT == {'speedLimitPreActive', 'speedLimitActive', 'speedLimitChanged', 'speedLimitPending'}
    assert HM.COMPACT_QUIET == HM.COMPACT_LIMIT - {HM.CONFIRM_EVENT}
    assert HM.COMPACT_DISENGAGE == {'manualLongitudinalRequired', 'manualSteeringRequired'}
    assert HM.COMPACT_TURN == {'laneTurnLeft', 'laneTurnRight'}
    names = {n for n, _, _ in every_alert()}
    assert LISTED <= names, f"a listed event no longer exists: {LISTED - names}"
    assert set(HM.COMPACT_TYPES) == LISTED
    assert set(HM.PROMPT_TYPES) == PROMPTS <= names and not PROMPTS & LISTED

  def test_SAFETY_each_listed_name_has_exactly_its_recorded_type(self):
    # the allow-list is keyed by the full alert type: an upstream table giving a listed name a new type (a '/noEntry'
    # 'openpilot Unavailable' is normal / LOW / none too) must fail here, not go compact unnoticed
    from openpilot.selfdrive.selfdrived.events import EVENTS, EVENT_NAME
    from openpilot.sunnypilot.selfdrive.selfdrived.events import EVENTS_SP, EVENT_NAME_SP
    types = defaultdict(set)
    for table, names in ((EVENTS, EVENT_NAME), (EVENTS_SP, EVENT_NAME_SP)):
      for ev, by_type in table.items():
        if names[ev] in LISTED | PROMPTS:
          types[names[ev]] |= set(by_type)
    recorded = {**HM.COMPACT_TYPES, **{n: et for n, (et, _) in HM.PROMPT_TYPES.items()}}
    assert {n: {t} for n, t in recorded.items()} == dict(types), dict(types)

  def test_SAFETY_a_new_type_of_a_listed_name_is_drawn_as_stock(self):
    from openpilot.sunnypilot.selfdrive.selfdrived.events_base import ET, NoEntryAlert
    ets = [v for k, v in vars(ET).items() if k.isupper()]
    assert len(ets) == 10, ets
    for name in LISTED:
      for et in ets:
        a = SimpleNamespace(alert_type=f"{name}/{et}", status=0, visual_alert=0, text1="Some Text", text2="")
        if et == HM.COMPACT_TYPES[name]:
          assert HM.compact_kind(a, HS.ALL_ON) != HM.COMPACT_NONE, f"{name}/{et}: the recorded type is compact"
        else:
          assert HM.compact_kind(a, HS.ALL_ON) == HM.COMPACT_NONE, f"{name}/{et}: a new type is drawn as stock"
      # a no-entry under the recorded type itself, either way round (events_base swaps its lines on the comma 4)
      ne = NoEntryAlert("Speed Limit Assist Active")
      for t1, t2 in ((ne.alert_text_1, ne.alert_text_2), (ne.alert_text_2, ne.alert_text_1)):
        a = SimpleNamespace(alert_type=f"{name}/{HM.COMPACT_TYPES[name]}", status=int(ne.alert_status),
                            visual_alert=int(ne.visual_alert), text1=t1, text2=t2)
        assert HM.compact_kind(a, HS.ALL_ON) == HM.COMPACT_NONE, f"{name}: {t1!r} / {t2!r}"

  def test_SAFETY_every_listed_alert_is_normal_low_and_asks_for_no_visual(self):
    from openpilot.sunnypilot.selfdrive.selfdrived.events_base import AlertStatus, Priority, VisualAlert
    seen = set()
    for name, et, a in every_alert():
      if name not in LISTED:
        continue
      seen.add(name)
      assert a.alert_status == AlertStatus.normal, f"{name}/{et}: {a.alert_status}"
      assert a.priority <= Priority.LOW, f"{name}/{et}: {a.priority}"
      assert a.visual_alert == VisualAlert.none, f"{name}/{et}: {a.visual_alert}"
    assert seen == LISTED

  def test_SAFETY_the_two_prompts_are_low_and_no_more(self):
    # what they are today, both of openpilot's tables (the comma 4's words are shorter): a prompt of LOW priority, warning
    from openpilot.sunnypilot.selfdrive.selfdrived.events_base import AlertStatus, Priority, VisualAlert
    seen = defaultdict(int)
    for name, et, a in every_alert():
      if name in PROMPTS:
        seen[name] += 1
        assert (et, a.alert_status) == ('warning', AlertStatus.userPrompt) and a.priority <= Priority.LOW, f"{name}/{et}"
        assert a.visual_alert == {'manualRestart': VisualAlert.none, 'steerSaturated': VisualAlert.steerRequired}[name], name
    assert set(seen) == PROMPTS, dict(seen)

  def test_SAFETY_no_other_critical_prompt_or_steer_required_alert_is_ever_compact(self):
    # every alert of every event, with every compact setting on: compact only if listed AND normal / LOW / none - or one of
    # the two take-control prompts, by name
    from openpilot.sunnypilot.selfdrive.selfdrived.events_base import AlertStatus, Priority, VisualAlert
    n_compact = n_stock = 0
    prompts = set()
    for name, et, a in every_alert():
      kind = HM.compact_kind(ui_alert(name, et, a), HS.ALL_ON)
      if name in PROMPTS:
        prompts.add(name)
        assert kind == TestTakeControlPrompts.NAMES[name], f"{name}/{et}: {kind}"
        continue
      if kind != HM.COMPACT_NONE:
        n_compact += 1
        assert name in LISTED and a.alert_status == AlertStatus.normal and a.priority <= Priority.LOW and \
          a.visual_alert == VisualAlert.none, f"{name}/{et} would be compact"
      else:
        n_stock += 1
        assert name not in LISTED, f"{name}/{et}: listed, yet drawn as stock"
      if a.alert_status != AlertStatus.normal or a.visual_alert != VisualAlert.none or a.priority > Priority.LOW:
        assert kind == HM.COMPACT_NONE, f"{name}/{et}: {a.alert_status} {a.visual_alert} {a.priority}"
    assert n_compact > 10 and n_stock > 100 and prompts == PROMPTS, (n_compact, n_stock, prompts)
    # every critical alert and every no-entry, whatever its name
    from openpilot.sunnypilot.selfdrive.selfdrived.events_base import ET
    n_critical = n_no_entry = 0
    for name, et, a in every_alert():
      if a.alert_status == AlertStatus.critical or et == ET.NO_ENTRY:
        n_critical += a.alert_status == AlertStatus.critical
        n_no_entry += et == ET.NO_ENTRY
        assert HM.compact_kind(ui_alert(name, et, a), HS.ALL_ON) == HM.COMPACT_NONE, f"{name}/{et}"
    assert n_critical >= 15 and n_no_entry > 30, (n_critical, n_no_entry)
    # by name too: AEB, FCW, steer required, the disengage-immediately ones, the gateway's own
    for name, et, a in every_alert():
      if name in ('aeb', 'stockAeb', 'fcw', 'stockFcw', 'controlsMismatchLateral', 'steerUnavailable',
                  'steerTempUnavailable', 'resumeRequired', 'ldw', 'preLaneChangeLeft', 'laneChangeBlocked',
                  'driverDistracted3', 'driverUnresponsive3', 'speedTooLow', 'pedalPressedAlertOnly',
                  'lkasGatewayEpsLatched', 'lkasGatewayEpsLatchedReminder', 'vsaFault', 'vsaFaultAnnounce'):
        assert HM.compact_kind(ui_alert(name, et, a), HS.ALL_ON) == HM.COMPACT_NONE, f"{name}/{et}"

  def test_SAFETY_a_listed_name_raised_otherwise_is_drawn_as_stock(self):
    # an upstream table change tomorrow: the same name, but critical, a prompt, or a visual - stock
    for name in LISTED:
      for status in (1, 2):   # userPrompt, critical
        assert HM.compact_kind(SimpleNamespace(alert_type=f"{name}/{HM.COMPACT_TYPES[name]}", status=status,
                                               visual_alert=0), HS.ALL_ON) == HM.COMPACT_NONE, (name, status)
      for visual in VISUALS:
        assert HM.compact_kind(SimpleNamespace(alert_type=f"{name}/{HM.COMPACT_TYPES[name]}", status=0,
                                               visual_alert=visual), HS.ALL_ON) == HM.COMPACT_NONE, (name, visual)

  def test_SAFETY_the_uis_own_critical_alerts_are_never_compact(self):
    # ALERT_CRITICAL_TIMEOUT / _REBOOT and 'waiting to start' carry no event name. Since sync1207 (commaai #39223) they
    # are the comma 3X's: the comma 4's renderer takes its alerts from that file's get_alert
    mici = ALERTS.read_text(encoding="utf-8")
    assert "from openpilot.selfdrive.ui.onroad.alert_renderer import" in mici and "get_alert(ui_state.sm)" in mici
    src = UI_ALERTS.read_text(encoding="utf-8")
    for const in ("ALERT_STARTUP_PENDING", "ALERT_CRITICAL_TIMEOUT", "ALERT_CRITICAL_REBOOT"):
      body = src[src.index(f"{const} = Alert("):]
      body = body[:body.index(")\n")]
      assert "alert_type" not in body, const
    for status in (0, 2):
      assert HM.compact_kind(SimpleNamespace(alert_type="", status=status, visual_alert=0), HS.ALL_ON) == HM.COMPACT_NONE

  def test_each_group_has_its_own_setting(self):
    def kind(name, s):
      return HM.compact_kind(SimpleNamespace(alert_type=f"{name}/{HM.COMPACT_TYPES.get(name, 'warning')}", status=0,
                                             visual_alert=0), s)
    for name in HM.COMPACT_LIMIT:
      assert kind(name, HS.ALL_ON) == HM.COMPACT_LIMIT_KIND and kind(name, with_(compact_limit=False)) == HM.COMPACT_NONE
      assert kind(name, with_(compact_disengage=False, compact_turn=False)) == HM.COMPACT_LIMIT_KIND
    for name in HM.COMPACT_DISENGAGE:
      assert kind(name, HS.ALL_ON) == HM.COMPACT_DISENGAGE_KIND
      assert kind(name, with_(compact_disengage=False)) == HM.COMPACT_NONE
    for name in HM.COMPACT_TURN:
      assert kind(name, HS.ALL_ON) == HM.COMPACT_TURN_KIND and kind(name, with_(compact_turn=False)) == HM.COMPACT_NONE
    for name in LISTED:
      assert kind(name, HS.ALL_OFF) == HM.COMPACT_NONE
    for name in PROMPTS:   # (their own setting: TestTakeControlPrompts)
      p = with_(compact_limit=False, compact_disengage=False, compact_turn=False)
      assert HM.compact_kind(prompt(name), p) == TestTakeControlPrompts.NAMES[name], name

  def test_only_what_draws_nothing_frees_the_max_number(self):
    def a(name):
      return SimpleNamespace(alert_type=f"{name}/{HM.COMPACT_TYPES.get(name, 'warning')}", status=0, visual_alert=0)
    for name in HM.COMPACT_QUIET:
      assert HM.frees_top_icons(a(name), HS.ALL_ON) and not HM.frees_top_icons(a(name), with_(compact_limit=False))
    for name in (*HM.COMPACT_DISENGAGE, *HM.COMPACT_TURN, "steerSaturated", "manualRestart"):
      assert not HM.frees_top_icons(a(name), HS.ALL_ON), "a banner and the MAX number would share the top left"
    assert not HM.frees_top_icons(prompt("steerSaturated"), HS.ALL_ON), "the steering limit is a banner"
    # the confirm that names a key is the side panel's box, nothing over the road; the one that asks for a set speed (a car
    # with its own cruise control) is a banner
    for words, free in (("Press + to confirm speed limit", True), ("Press - to confirm speed limit", True),
                        ("Speed Limit Assist: set to 60 km/h to engage", False)):
      confirm = SimpleNamespace(alert_type=f"{HM.CONFIRM_EVENT}/warning", status=0, visual_alert=0, text1=words, text2="")
      assert HM.frees_top_icons(confirm, HS.ALL_ON) == free, words
      assert HM.compact_kind(confirm, HS.ALL_ON) == HM.COMPACT_LIMIT_KIND, words
      assert HM.compact_kind(confirm, with_(compact_limit=False)) == HM.COMPACT_NONE, "off: sunnypilot's full-screen alert"
      assert not HM.frees_top_icons(confirm, with_(compact_limit=False)), words

  def test_banner_words(self):
    def a(name, t1="x", t2=""):
      return SimpleNamespace(alert_type=f"{name}/warning", text1=t1, text2=t2)
    assert HM.compact_text(a('manualLongitudinalRequired')) == ("CRUISE OFF", "manual speed control")
    assert HM.compact_text(a('manualSteeringRequired')) == ("LANE CENTERING OFF", "manual steering")
    assert HM.compact_text(a('laneTurnRight')) == ("TURNING RIGHT", "")
    assert HM.compact_text(a('other', "Some Text", "Line Two")) == ("Some Text", "line two")
    assert set(HM.COMPACT_TEXT) == HM.COMPACT_DISENGAGE | HM.COMPACT_TURN | {'steerSaturated'}
    assert HM.compact_text(a('speedLimitPreActive', "Speed Limit Assist: set to 60 km/h to engage")) == \
      ("Speed Limit Assist", "set to 60 km/h to engage"), "one line of 38 letters would not fit"
    assert HM.confirm_lower("Press - to confirm speed limit") is True
    assert HM.confirm_lower("Press + to confirm speed limit") is False
    assert HM.confirm_lower("Speed Limit Assist: set to 60 km/h to engage") is None


# ------------------------------------------------------------------------------------------- sunnylink
def hud_section():
  ui = json.loads(SETTINGS_JSON.read_text(encoding="utf-8"))
  panel = next(p for p in ui["panels"] if p["id"] == "visuals")
  return panel, next(s for s in panel["sections"] if s["id"] == "hud_comma4")


class TestSunnylink(OpenpilotTestCase):
  def test_every_setting_is_in_the_hud_section(self):
    panel, sec = hud_section()
    assert panel["label"] == "Visuals" and sec["title"] == "HUD"
    keys = [it["key"] for it in sec["items"]]
    assert sorted(keys) == sorted(HS.KEYS)
    assert keys[:2] == [HS.PARAM_STOPPED_BANNER, HS.PARAM_APPROACHING_LIMIT]

  def test_widgets_match_the_param_types(self):
    _, sec = hud_section()
    for it in sec["items"]:
      assert it["widget"] == "toggle", it["key"]
      assert it.get("title") and it.get("description"), it["key"]
      assert "visibility" not in it and "enablement" not in it, f"{it['key']}: every setting stands alone, any time"

  def test_the_json_is_the_yamls(self):
    # the json the app reads, in step with the yaml it is compiled from
    import yaml
    _, sec = hud_section()
    src = yaml.safe_load(VISUALS_YAML.read_text(encoding="utf-8"))
    hud = next(s for s in src["sections"] if s["id"] == "hud_comma4")
    assert sec["items"] == hud["items"] and sec["description"] == hud["description"], "settings_ui.json is stale"

  def test_shown_for_a_comma_4_only(self):
    _, sec = hud_section()
    assert sec["visibility"] == [{"type": "capability", "field": "device_type", "equals": "mici"}]

  def test_the_approaching_limit_says_what_it_does(self):
    _, sec = hud_section()
    by_key = {it["key"]: it for it in sec["items"]}
    a = by_key[HS.PARAM_APPROACHING_LIMIT]
    assert a["title"] == "Approaching Limit"
    for words in ("lower or higher", "black panel", "15 seconds or 500 m", "last 50 m", "still 80", "at sign", "tunnel"):
      assert words in a["description"], words
    c = by_key[HS.PARAM_COMPACT_LIMIT]
    # with both off no box asks (test_hud_bar.py, test_the_settings), and the text does not say that one does
    assert f"at the sign the box still asks while {c['title']} is on, and with that off" in a["description"], a["description"]
    for words in ("black panel", "still 80", "flashes it is not set yet", "MAX shows the new set speed"):
      assert words in c["description"], words
    for it in sec["items"]:   # what the cards over the road were called, and where the curve was
      for gone in ("Limit Change Style", "Split Card", "Stock-plus", "above the confidence ball"):
        assert gone not in it["description"], (it["key"], gone)

  def test_the_curve_and_the_distance_bars_say_what_they_are(self):
    _, sec = hud_section()
    by_key = {it["key"]: it for it in sec["items"]}
    for words in ("target speed", "black panel", "question"):
      assert words in by_key[HS.PARAM_CURVE]["description"], words
    bars = by_key[HS.PARAM_DISTANCE_BARS]
    assert bars["title"] == "Car and Distance Bars"
    for words in ("black panel", "Off by default", "dash", "covers the bars while it"):
      assert words in " ".join(bars["description"].split()), words

  def test_the_device_page_has_the_bars_too(self):
    src = (ROOT / "selfdrive/ui/mici/layouts/settings/driving.py").read_text(encoding="utf-8")
    marked(ROOT / "selfdrive/ui/mici/layouts/settings/driving.py", ('BigParamControl("car and distance bars", "HudDistanceBars"',))
    assert src.count("distance_bars_toggle") == 3 and '("HudDistanceBars", distance_bars_toggle)' in src, \
      "built, on the page, and re-read when the page is shown"


# ------------------------------------------------------------------------------------------- upstream files
def marked(path: Path, needles, window=3, marker="FORK(HUD)"):
  lines = path.read_text(encoding="utf-8").splitlines()
  for needle in needles:
    idx = next((i for i, line in enumerate(lines) if needle in line), None)
    assert idx is not None, f"{path.name}: {needle!r} not found"
    assert any(marker in line for line in lines[max(0, idx - window):idx + 1]), \
      f"{path.name}:{idx + 1}: {needle!r} has no {marker} marker"


class TestUpstreamHunks(OpenpilotTestCase):
  def test_every_hook_in_an_upstream_file_is_marked(self):
    marked(ROAD_VIEW, ("import hud_alerts", "(alert_to_render is None or hud_alerts.frees_top_icons(alert_to_render))",
"set_can_draw_top_icons(", "set_show_under_alerts(","radar_dots.draw(hud_draw.occupied.turn())",
                       "self._hud_renderer.alert_renderer = self._alert_renderer", "hud_alerts.before_alerts(",
                       "hud_alerts.covers_road(", "self._hud_renderer.lane_block_right()",
                       "self._hud_renderer.bar.update(show_navigation)", "column = rl.Rectangle(", "self._hud_renderer.bar.render(column",
                       "hud_draw.occupied.add("), window=4)
    marked(ROAD_VIEW, ("hud_close_follow import CloseFollowMark", "self._close_follow_mark = CloseFollowMark(",
                       "self._close_follow_mark.hide()", "self._close_follow_mark.render("), window=5, marker="FORK(CLOSE-FOLLOW)")
    marked(LONG_INDICATOR, ("import bars_shown", "bars_shown()]"), window=0)
    marked(ALERTS, ("import hud_alerts", "hud_alerts.draw_compact(", "meta.laneChangeDirection"))
    marked(PARAMS_KEYS, [f'"{k}"' for k in HS.KEYS], window=12)
    marked(VISUALS_YAML, ("id: hud_comma4",))
    marked(MICI_SETTINGS, ("import cloudlog", "def gateway_icon():", "icons_mici/gateway.png", "gateway_icon())"), window=5)
    marked(REPO / ".gitattributes", ("icons_mici/gateway.png -filter",))
    marked(HUD_RENDERER_SP, ("import hud_alerts, hud_draw", "hud_bar import HudBar", "self.bar = HudBar()",
                             "def drawing_top_icons", "def lane_block_right", "def _popup_due", "def _occupy_max",
                             "def set_can_draw_top_icons", "def _frame_alert", "def _lane_block_left",
                             "def _draw_set_speed", "def set_wheel_critical_icon", "def _draw_steering_wheel"))
    marked(HUD_RENDERER_SP, ("def _draw_camera", "def _camera_place"), marker="FORK(NSW-CAMERAS)")

  def test_the_drives_start_is_read_as_ui_state_keeps_it(self):
    # sync1207: commaai #39385 made ui_state.started_frame private (_started_frame), and reading the old name raises - on
    # the device, every frame the HUD drew. The HUD reads it through hud_alerts.started_frame() only; the render tests
    # set _started_frame (they had set the old name themselves, which hid this).
    assert "self._started_frame: int = 0" in (ROOT / "selfdrive/ui/ui_state.py").read_text(encoding="utf-8")
    assert "return ui_state._started_frame" in HUD_ALERTS.read_text(encoding="utf-8")
    tests = [Path(__file__).parent / f for f in ("test_hud_render.py", "test_hud_camera.py", "test_hud_lane_block.py",
                                                 "test_radar_dots.py", "test_hud_bend.py", "test_hud_bar.py")]
    for f in sorted((ROOT / "selfdrive/ui/sunnypilot/mici/onroad").glob("*.py")) + tests:
      assert "ui_state.started_frame" not in f.read_text(encoding="utf-8"), f.name

  def test_the_hooks_fall_through_to_the_stock_drawing(self):
    src = ALERTS.read_text(encoding="utf-8")
    render = src[src.index("  def _render(self, rect"):src.index("  def _draw_icons")]
    hook = render.index("hud_alerts.draw_compact(self, alert)")
    assert render.index("self._draw_background(alert)") > hook, "the stock drawing still runs after the hook"
    assert "SpeedLimitAlertRenderer.update(self)\n      return True" in render[hook:], "the banner keeps the confirm fade running"
    road = ROAD_VIEW.read_text(encoding="utf-8")
    assert "set_can_draw_top_icons(alert_to_render is None or hud_alerts.frees_top_icons(alert_to_render))" in road, \
      "no alert: the stock answer, untouched"
    assert "show_navigation = ui_state.navigation_enabled and ui_state.nav_destination_set and \\\n" + " " * 22 + \
      "(alert_to_render is None or hud_alerts.frees_top_icons(alert_to_render))" in road, "the map: upstream's rule, the same way"
    assert road.index("set_wheel_critical_icon(warning") < road.index("hud_alerts.before_alerts(") < \
      road.index("self._alert_renderer.render(self._content_rect)"), "the frame's alert, before the alert renderer ends it"
    mark, ball = road.index("self._close_follow_mark.render(self._content_rect)"), \
      road.index("self._confidence_ball.render(self._content_rect)")
    assert road.index("self._hud_renderer.render(self._content_rect)") < mark < ball < road.index("rl.end_scissor_mode()"), \
      "close follow's mark is in the ball's strip, over the picture, under the ball"
    # 2026-12-27: what the side panel's middle shows is decided before the MAX number asks, and drawn once the panel is
    assert road.index("self._hud_renderer.bar.update(") < road.index("self._hud_renderer.set_can_draw_top_icons(") < \
      road.index("self._render_left_panel(show_navigation)") < road.index("self._hud_renderer.bar.render(")
    assert road.index("rl.end_scissor_mode()") < road.index("self._hud_renderer.bar.render("), "outside the camera's scissor"
    # 2026-12-26: D8 (a), the panel on the right on this car, is gone - the panel is upstream's, for every car
    for gone in ("_panel_on_right", "panel_right", "HONDA_ELESYS"):
      assert gone not in road, gone
    assert "side_panel = 0 if show_navigation else SIDE_PANEL_WIDTH" in road
    assert "def _render_left_panel(self, show_navigation: bool):" in road and "self._render_left_panel(show_navigation)" in road
    panel = road[road.index("  def _render_left_panel("):road.index("  def close(self")]
    assert panel.count("FORK") == 1 and "\n    self._driver_state_renderer.set_show_under_alerts(True)\n" in panel, \
      "upstream's own but for the driver's face, which stays beside the map as well"
    # 2026-12-27: the bars' toggle asks one thing more of upstream's own fade, and the speed dial's half is untouched
    long_src = LONG_INDICATOR.read_text(encoding="utf-8")
    assert "np.array([not long, bars_shown()]) * self._should_draw" in long_src and long_src.count("FORK") == 2

  def test_the_confidence_ball_is_upstreams(self):
    # the curve above it had moved it down (a floor in upstream's file). It moved into the side panel, and the file is
    # upstream's again; where the ball is - for the radar dots and close follow's mark - our own half works out
    src = BALL.read_text(encoding="utf-8")
    assert "FORK" not in src and "hud_" not in src
    for literal in ("status_dot_radius = 16", "margin = 10",
                    "dot_x = self._rect.x + self._rect.width - margin - status_dot_radius",
                    "dot_height = (1 - self._confidence_filter.x) * (self._rect.height - 2 * (status_dot_radius + margin)) + status_dot_radius + margin"):
      assert literal in src, f"{literal!r}: ConfidenceBallSP.hud_box repeats it"
    sp = (ROOT / "selfdrive/ui/sunnypilot/mici/onroad/confidence_ball.py").read_text(encoding="utf-8")
    assert "FORK(HUD)" in sp and "r, margin = 16, 10" in sp

  def test_the_old_confirm_drawing_is_gone(self):
    # round 5 (D0.3): the full-screen confirm is sunnypilot's own again - no hook in _draw_icons, no drawing behind it
    src = ALERTS.read_text(encoding="utf-8")
    icons = src[src.index("  def _draw_icons"):src.index("  def _draw_background")]
    assert "hud_alerts" not in icons and "FORK" not in icons
    assert "draw_pending_limit" not in HUD_ALERTS.read_text(encoding="utf-8")
    draw = (Path(HM.__file__).parent / "hud_draw.py").read_text(encoding="utf-8")
    for gone in ("def pending_icon(", "def school_cue(", "def next_row(", "electronic", "LAMP_"):
      assert gone not in draw, gone
    assert not hasattr(HM, "confirm_pending") and not hasattr(HM, "SignSlot")

  def test_the_frames_alert_is_one_answer_for_all(self):
    src = HUD_RENDERER_SP.read_text(encoding="utf-8")
    # the frame's alert is looked up once a frame (hud_alerts.FrameAlert), for every fork question, and forgotten once
    # the HUD renderer - the last to ask - has drawn
    assert "will_render(" not in src, "through hud_alerts.frame_alert"
    assert HUD_ALERTS.read_text(encoding="utf-8").count("ar.will_render()") == 1
    render = src[src.index("  def _render(self"):src.index("  # FORK(HUD): a left lane-block tile counts as a top icon")]
    assert render.rstrip().endswith("hud_alerts.frame_alert.clear()  # FORK(HUD): the last to ask this frame")

  def test_the_frame_alert_is_looked_up_once_a_frame(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_alerts import FrameAlert
    from openpilot.selfdrive.ui.ui_state import ui_state

    class AR:
      def __init__(self):
        self.n = 0
        self.answer: tuple = ("a", False)

      def will_render(self):
        self.n += 1
        return self.answer
    fa, ar = FrameAlert(), AR()
    assert fa.get(None) == (None, False)
    assert fa.get(ar) == ("a", False) and fa.get(ar) == ("a", False) and ar.n == 1, "once a frame"
    ar.answer = (None, True)   # the alert renderer drew and ended the fade: later askers still see the frame's answer
    assert fa.get(ar) == ("a", False) and ar.n == 1
    fa.clear()
    assert fa.get(ar) == (None, True) and ar.n == 2, "the next frame asks again"
    ui_state.sm.frame += 1
    ar.answer = ("b", False)
    assert fa.get(ar) == ("b", False) and ar.n == 3, "a new SubMaster frame too"

  def test_nothing_of_the_cards_over_the_road_is_left(self):
    # 2026-12-27: the coming limit's and the confirm's cards, their style, the right rail and the ball's floor
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_alerts, hud_draw
    onroad = ROOT / "selfdrive/ui/sunnypilot/mici/onroad"
    assert not (onroad / "hud_rail.py").exists()
    for module, names in ((HM, ("MaxCard", "CARD_APPROACH", "CARD_CONFIRM", "RailState", "RailFrame", "pending_limit", "target_speed",
                                "box_outline", "box_breath", "ease_out", "ease_in_out", "armed_text", "confirm_text", "confirm_prompt")),
                          (hud_draw, ("split_card", "stock_plus_card", "max_card", "approach_now", "max_sizes")),
                          (hud_alerts, ("PendingMax", "pending_max", "confirm_target", "box_alert")),
                          (HS, ("PARAM_LIMIT_STYLE", "STYLES", "STYLE_SPLIT", "STYLE_STOCK_PLUS"))):
      for name in names:
        assert not hasattr(module, name), f"{module.__name__}.{name}"
    for path in [*onroad.glob("*.py"), ROAD_VIEW, BALL, ALERTS]:
      text = path.read_text(encoding="utf-8")
      for gone in ("hud_rail", "HudRail", "hud_floor_y", "_draw_card", "_draw_approach", "_draw_pending_max", "limit_style"):
        assert gone not in text, f"{path.name}: {gone}"

  def test_the_side_panels_item_is_drawn_by_the_sunnypilot_subclass(self):
    assert "FORK" not in HUD_RENDERER.read_text(encoding="utf-8"), "upstream's HUD renderer is untouched"
    src = HUD_RENDERER_SP.read_text(encoding="utf-8")
    render = src[src.index("  def _render(self"):src.index("  # FORK(HUD): a left lane-block tile counts as a top icon")]
    assert render.index("super()._render(rect)") < render.index("self._draw_camera(rect)") < render.index("self._lane_block.render(rect)")
    # only a lane-block tile adds to upstream's top icons; what the side panel shows is none (it is not over the road), and
    # under navigation it takes the MAX number's place through set_can_draw_top_icons
    tops = src[src.index("  def drawing_top_icons"):src.index("  def _update_one_bar")]
    assert "super().drawing_top_icons() or self._lane_block_left()" in tops
    assert "can_draw_top_icons and not self._lane_block_left() and not self.bar.takes_max()" in src
    # no second state machine: the panel's item is worked out from the plan, ApproachState and CurveState every frame
    bar = HUD_BAR.read_text(encoding="utf-8")
    item = bar[bar.index("def bar_item("):bar.index("class HudBar:")]
    assert "self." not in item and "ApproachState()" in bar and "CurveState()" in bar
    road = ROAD_VIEW.read_text(encoding="utf-8")
    assert road.index("self._alert_renderer.render(self._content_rect)") < \
      road.index("self._hud_renderer.render(self._content_rect)"), "the alerts are drawn before the HUD, each frame"

  def test_the_private_upstream_names_the_hud_relies_on(self):
    # HudRendererSP overrides and reads upstream HudRenderer internals (docs/fork/README.md, the auto-merged files to
    # review): an upstream rename would not conflict, it would quietly break the HUD - so name them here
    up = HUD_RENDERER.read_text(encoding="utf-8")
    # sync1207: the stock MAX number is faded by the disengaged status weight (no longer 'and self._engaged)' in its
    # filter's input), drawn by _draw_text over a drop shadow of its own (no longer a radial disc), and shares its place
    # with the driving-personality popup (_personality_alpha_filter, _show_personality)
    for name in ("def _draw_set_speed(self, rect", "self._set_speed_alpha_filter = ", "self._engaged = ",
                 "self._can_draw_top_icons = ", "self.is_cruise_set = ", "CRUISE_DISABLED_CHAR = ", "KM_TO_MILE = ",
                 "SET_SPEED_NA = ", "SET_SPEED_PERSISTENCE = ", "set_speed: int = ", "max_speed: int = ",
                 "rl.Vector2(x + 13 + 4, y + 3 - 8 - 3 + 4)", "rl.Vector2(x + 25, y + FONT_SIZES.set_speed - 7 + 4)",
                 "engaged = 1 - self._status.weight(UIStatus.DISENGAGED)", "self._set_speed_changed_time",
                 "self._personality_alpha_filter = ", "self._show_personality = ",
                 # 2026-12-27, the wheel under a small take-control prompt (PromptStatus)
                 "def set_wheel_critical_icon(self, critical: bool)", "def _draw_steering_wheel(self, rect",
                 "self._wheel_critical_filter = ", "self._status = StatusFade(",
                 "engaged = self._status.weight(UIStatus.ENGAGED) + self._status.weight(UIStatus.LAT_ONLY)",
                 "critical = self._wheel_critical_filter.update(self._show_wheel_critical) * engaged",
                 "status_color = self._status.color("):
      assert name in up, f"upstream HudRenderer changed: {name!r}"
    src = HUD_RENDERER_SP.read_text(encoding="utf-8")
    # 2026-12-26: the popup's 'close follow' at a size that fits, through upstream's own FONT_SIZES, put back at once
    assert "personality: int = " in up and "FONT_SIZES.personality" in up and "SET_SPEED_PERSISTENCE" in up
    speed = src[src.index("  def _draw_set_speed"):src.index("  def _popup_due")]
    assert "dataclasses.replace(sizes, personality=CLOSE_FOLLOW_SIZE)" in speed and \
      "self._can_draw_top_icons, self._personality, stock_hud.FONT_SIZES = can_draw, personality, sizes" in speed[speed.index("finally:"):]


# ------------------------------------------------------------------------------------------- the gateway icon
def git(*args) -> subprocess.CompletedProcess:
  return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True)


class TestGatewayIcon(OpenpilotTestCase):
  def test_the_tile_uses_icon_b_and_the_dialog_keeps_the_arrow(self):
    settings = MICI_SETTINGS.read_text(encoding="utf-8")
    tile = settings[settings.index('board_btn = SettingsBigButton(tr("gateway")'):settings.index("board_btn.set_click_callback")]
    assert "gateway_icon()" in tile
    helper = settings[settings.index("def gateway_icon():"):settings.index("class SunnylinkBigButton")]
    loaded, fallback = helper.split("except Exception:")
    assert "icons_mici/gateway.png" in loaded and "icon_software.png" not in loaded
    assert "if tex.id:" in loaded, "an empty texture (a failed load at another scale) also falls back"
    assert "icon_software.png" in fallback, "the old icon only when B cannot be loaded"
    assert "icon_software.png" in BOARD.read_text(encoding="utf-8"), "the update dialog describes the action: an arrow"

  def test_the_asset(self):
    # never skipped: a git-lfs pointer here is the bug (the fork cannot push LFS objects; see the next test)
    data = GATEWAY_ICON.read_bytes()
    assert data[:8] == PNG_SIGNATURE, f"not a PNG: {data[:60]!r}"
    w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    assert (w, h) == (128, 88), "128 on the long side, like the rest of icons_mici"
    assert data[24] == 8 and data[25] == 6, "8-bit RGBA: white on transparent"

  def test_git_stores_the_png_itself_not_an_lfs_pointer(self):
    # .gitattributes sends *.png to sunnypilot's LFS server, which the fork cannot push to: a pointer committed here
    # would reach the car without its object. The path override keeps this file a plain git object.
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
      return  # an exported tree without git: test_the_asset has already checked the file itself
    rel = GATEWAY_ICON.relative_to(REPO).as_posix()
    attrs = git("check-attr", "filter", "--", rel).stdout.decode()
    assert attrs.strip().endswith("filter: unset"), f"the LFS filter applies to it: {attrs!r}"
    staged = git("cat-file", "-p", f":{rel}")
    assert staged.returncode == 0 and staged.stdout[:8] == PNG_SIGNATURE, f"the index holds {staged.stdout[:60]!r}"
    committed = git("cat-file", "-p", f"HEAD:{rel}")
    if committed.returncode == 0:  # absent only before the commit that adds it
      assert committed.stdout[:8] == PNG_SIGNATURE, f"HEAD holds {committed.stdout[:60]!r}"
    assert staged.stdout == GATEWAY_ICON.read_bytes()
