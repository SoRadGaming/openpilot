"""FORK(HONDA_ACCORD_9G_AU): the speed hold (speed_hold.py) in the real LongitudinalPlanner of this car.

Two things are pinned. The car holds the set speed on a free road at 60 and at 110, where the plan without the rule lets
it decay. And the plan is the one without the rule, to the bit, on every frame on which the model asks to slow by
0.10 m/s^2 or more: that is what keeps a red light, a queue or a bend exactly as late and as firm as before.
"""
import math
from typing import Any, cast

import numpy as np

from opendbc.car import structs
from opendbc.car.honda.values import CAR
from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP
from openpilot.cereal import custom, log, messaging
from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import longitudinal_planner as lp
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib import speed_hold as sh

THIS_CAR, OTHER_CAR = CAR.HONDA_ACCORD_9G_AU, CAR.HONDA_CIVIC
LongCtrlState = structs.CarControl.Actuators.LongControlState
Personality = log.LongitudinalPersonality
T_IDXS = np.array(ModelConstants.T_IDXS)
KPH = 1 / 3.6
DECAY = -0.025   # m/s^2, what the driving model asks for on a free road


class _SM(dict):
  def __init__(self, services):
    super().__init__(services)
    self.valid = dict.fromkeys(services, True)
    self.logMonoTime = dict.fromkeys(services, 0)
    self.updated = dict.fromkeys(services, True)
    self.recv_frame = dict.fromkeys(services, 1)

  def all_checks(self, service_list=None) -> bool:
    return True


def build_sm(v=105 * KPH, v_set=110.0, wish=DECAY, engaged=True, personality=Personality.aggressive, lead=None, two=None,
             blinker=False, end=1.0, ahead=None, lat=0.0, path=None, force_decel=False) -> _SM:
  """v m/s, v_set km/h. The model's path runs evenly from v to v * end in 10 s, or its 10 s average to v + ahead.
  lead, two: (dRel, vRel). lat: the path's sideways acceleration in 3 s, m/s^2."""
  services = {}
  for service in ("vehicleParameters", "carStateSP", "liveMapDataSP", "gpsLocationExternal", "gpsLocation", "selfdriveStateSP"):
    services[service] = getattr(messaging.new_message(service), service)
  rs = messaging.new_message('radarState')
  for msg, ld in ((rs.radarState.leadOne, lead), (rs.radarState.leadTwo, two)):
    if ld is not None:
      msg.present, msg.dRel, msg.vRel, msg.vLead, msg.vLeadK = True, ld[0], ld[1], v + ld[1], v + ld[1]
      msg.modelProb, msg.aLeadTau, msg.radar, msg.radarTrackId = 0.95, 1.5, True, 7
  services['radarState'] = rs.radarState.as_reader()
  cs = messaging.new_message('carState')
  cs.carState.vEgo, cs.carState.leftBlinker = float(v), blinker
  cs.carState.vCruise = cs.carState.vCruiseCluster = float(v_set)
  services['carState'] = cs.carState.as_reader()
  ctl = messaging.new_message('controlsState')
  ctl.controlsState.longControlState = LongCtrlState.pid if engaged else LongCtrlState.off
  ctl.controlsState.forceDecel = force_decel
  services['controlsState'] = ctl.controlsState.as_reader()
  ss = messaging.new_message('selfdriveState')
  ss.selfdriveState.enabled, ss.selfdriveState.personality = engaged, personality
  services['selfdriveState'] = ss.selfdriveState.as_reader()
  cc = messaging.new_message('carControl')
  cc.carControl.enabled = engaged
  cc.carControl.orientationNED = [0.0, 0.0, 0.0]
  services['carControl'] = cc.carControl.as_reader()
  m = messaging.new_message('modelV2')
  vel = v * (1 + (end - 1) * T_IDXS / T_IDXS[-1])
  pos = v * T_IDXS * (1 + (end - 1) * T_IDXS / T_IDXS[-1] / 2) if ahead is None else (v + ahead) * T_IDXS
  m.modelV2.position.t = T_IDXS.tolist()
  m.modelV2.position.x = pos.tolist() if path is None else path
  m.modelV2.velocity.x = vel.tolist()
  m.modelV2.orientationRate.z = [(lat / v if 2.0 < t < 4.0 else 0.0) or 0.0001 for t in T_IDXS]   # 0: SCC vision divides by it
  m.modelV2.action.desiredAcceleration = wish
  for ml in m.modelV2.init('leadsV3', 3):
    ml.a = [0.0] * len(ModelConstants.LEAD_T_IDXS)
  services['modelV2'] = m.modelV2.as_reader()
  return _SM(services)


def planner(on: bool | None = True, fingerprint=THIS_CAR, boost=False, stock_acc=False):
  """The real planner. on: the switch (None: never written, as on a device after the update)."""
  params = Params()
  params.put_bool("ElesysAccelBoost", boost, block=True)
  if on is None:
    params.remove(sh.SWITCH_PARAM)
  else:
    params.put_bool(sh.SWITCH_PARAM, on, block=True)
  CP = structs.CarParams()
  CP.brand, CP.carFingerprint, CP.openpilotLongitudinalControl = 'honda', fingerprint, True
  CP.steerRatio, CP.wheelbase, CP.longitudinalActuatorDelay = 15.0, 2.7, 0.6
  CP_SP = custom.CarParamsSP.new_message(flags=HondaFlagsSP.ELESYS_STOCK_ACC.value if stock_acc else 0).as_reader()
  return lp.LongitudinalPlanner(CP, CP_SP, init_v=105 * KPH)


def without() -> lp.LongitudinalPlanner:
  """The plan without the rule at all (the two planners of a comparison share the switch's param)."""
  pl = planner(True)
  pl.speed_hold = None
  return pl


def plan(pl, seconds=8.0, first=True, **kw) -> list[float]:
  """aTarget on each plan; first: a disengaged frame (the planner's reset) before them, not returned."""
  if first:
    pl.update(cast(Any, build_sm(engaged=False, **kw)))
  out = []
  for _ in range(int(round(seconds / DT_MDL))):
    pl.update(cast(Any, build_sm(**kw)))
    out.append(float(pl.output_a_target))
  return out


def roll(pl, v0, v_set, seconds, **kw) -> list[float]:
  """The car does what the plan asks: its speed after each plan, km/h."""
  v, out = v0 * KPH, []
  pl.update(cast(Any, build_sm(v=v, v_set=v_set, engaged=False, **kw)))
  for _ in range(int(seconds / DT_MDL)):
    pl.update(cast(Any, build_sm(v=v, v_set=v_set, **kw)))
    v += float(pl.output_a_target) * DT_MDL
    out.append(v / KPH)
  return out


class _Case(OpenpilotTestCase):
  def tearDown(self):
    for key in (sh.SWITCH_PARAM, "ElesysAccelBoost"):
      Params().remove(key)


class TestHoldsTheSetSpeed(_Case):
  def test_the_speed_no_longer_decays(self):
    for v_set in (60.0, 110.0):
      with self.subTest(v_set=v_set):
        before = roll(without(), v_set, v_set, 60)
        after = roll(planner(True), v_set, v_set, 60)
        self.assertLess(before[-1], v_set - 4)              # 5.4 km/h lost in a minute: the complaint
        self.assertGreater(min(after), v_set - 0.6)
        self.assertLess(max(after), v_set + 0.1)

  def test_it_comes_back_from_a_little_under(self):
    for v_set in (60.0, 110.0):
      with self.subTest(v_set=v_set):
        self.assertLess(max(roll(without(), v_set - 6, v_set, 30)), v_set - 5.9)
        after = roll(planner(True), v_set - 6, v_set, 30)
        self.assertGreater(after[-1], v_set - 1)
        self.assertLess(max(after), v_set + 0.1)            # and never past the set speed

  def test_the_personality_sets_how_much(self):
    got = {p: plan(planner(), v=100 * KPH, personality=p)[-1] for p in (Personality.relaxed, Personality.standard, Personality.aggressive)}
    self.assertAlmostEqual(got[Personality.relaxed], 0.10, places=3)
    self.assertAlmostEqual(got[Personality.standard], 0.15, places=3)
    self.assertAlmostEqual(got[Personality.aggressive], 0.30, places=3)

  def test_never_more_than_the_most_it_asks_for(self):
    # a wish that rises faster than the lift falls: the sum stays at 0.30, and at the model's own above that
    pl = planner()
    plan(pl, 6.0, v=100 * KPH, wish=-0.05)
    a = [plan(pl, DT_MDL, first=False, v=100 * KPH, wish=float(w))[0] for w in np.linspace(-0.05, 0.5, 12)]
    for w, x in zip(np.linspace(-0.05, 0.5, 12), a, strict=True):
      self.assertLess(x, max(0.30, w) + 1e-6)

  def test_less_the_closer_it_is(self):
    # 0.5 m/s^2 per m/s: 0.4 m/s under the set speed it asks for 0.2, whatever the strength
    pl = planner()
    plan(pl, v=108.56 * KPH, v_set=110.0)
    assert pl.speed_hold is not None
    self.assertAlmostEqual(pl.speed_hold.lift, 0.2 - DECAY, places=3)

  def test_a_model_that_asks_for_more_is_left_alone(self):
    self.assertEqual(plan(planner(True), v=100 * KPH, wish=0.4), plan(without(), v=100 * KPH, wish=0.4))

  def test_never_past_the_set_speed_law(self):
    # 0.36 km/h under the set speed the law allows less than 0.1 m/s^2; over it, it asks to slow and nothing holds it up
    self.assertLess(plan(planner(), v=109.64 * KPH, v_set=110.0)[-1], 0.1)
    over = plan(planner(), v=111.0 * KPH, v_set=110.0)[-1]
    self.assertEqual(over, plan(without(), v=111.0 * KPH, v_set=110.0)[-1])
    self.assertLess(over, -0.05)


class TestBrakingIsUntouched(_Case):
  def _pair(self, frames):
    on, off = planner(True), without()
    plan(on, 6.0, v=100 * KPH)
    plan(off, 6.0, v=100 * KPH)
    a = [plan(on, DT_MDL, first=False, **kw)[0] for kw in frames]
    b = [plan(off, DT_MDL, first=False, **kw)[0] for kw in frames]
    return np.array(a), np.array(b)

  def test_the_plan_is_the_models_on_every_frame_it_asks_to_slow(self):
    slow, fast = np.linspace(DECAY, -1.5, 120), np.concatenate([[DECAY] * 5, [-0.10] * 5, [-0.6] * 20])
    wobble = np.where(np.arange(80) % 8 < 4, -0.03, -0.11)
    for name, wish in (("slow", slow), ("a step", fast), ("wobble", wobble)):
      with self.subTest(name):
        a, b = self._pair([{"v": 100 * KPH, "wish": float(w)} for w in wish])
        braking = np.array([float(np.float32(w)) <= sh.MODEL_SLOWING for w in wish])
        self.assertTrue(braking.any())
        np.testing.assert_array_equal(a[braking], b[braking])
        self.assertTrue((a >= b).all())

  def test_a_dip_keeps_it_out_for_two_seconds(self):
    frames = [{"v": 100 * KPH, "wish": -0.3}] * 10 + [{"v": 100 * KPH}] * 100
    a, b = self._pair(frames)
    n = int(sh.HOLD_WAIT / DT_MDL)
    np.testing.assert_array_equal(a[:10 + n - 1], b[:10 + n - 1])
    self.assertGreater(a[-1], b[-1] + 0.2)

  def test_the_gentle_start_of_a_stop_takes_it_out_before_the_model_brakes(self):
    # the wish sinks by 0.02 m/s^2 a second, as before a red light far ahead: the rule is gone by -0.10, not dropped there
    wish = np.linspace(DECAY, -0.099, 75)
    a, b = self._pair([{"v": 100 * KPH, "wish": float(w)} for w in wish])
    self.assertLess(a[-1] - b[-1], 0.02)
    self.assertGreater(np.diff(a).min() / DT_MDL, -sh.HOLD_FALL - 0.1)

  def test_every_sign_of_something_ahead_keeps_it_out(self):
    v = 100 * KPH
    for name, kw in {
      "the path slows": {"end": 0.93},
      "only its end slows": {"end": 0.93, "ahead": 0.0},
      "its average is behind": {"ahead": -0.6},
      "a bend": {"lat": 1.9},
      "a turn signal": {"blinker": True},
      "a car 1.7 s ahead": {"lead": (1.7 * v, 0.0)},
      "a second car": {"two": (1.7 * v, 0.0)},
      "a slower car far ahead": {"lead": (110.0, -3.5)},
      "16 km/h under the set speed": {"v_set": 116.0},
      "below 50 km/h": {"v": 49 * KPH, "v_set": 55.0},
    }.items():
      with self.subTest(name):
        kw = dict({"v": v}, **kw)
        self.assertEqual(plan(planner(True), **kw), plan(without(), **kw))

  def test_it_fades_out_from_10_to_15_under_the_set_speed(self):
    for under, part in ((9.5, 1.0), (12.5, 0.5), (15.0, 0.0), (22.0, 0.0)):
      with self.subTest(under=under):
        pl = planner()
        plan(pl, v=100 * KPH, v_set=100.0 + under)
        assert pl.speed_hold is not None
        self.assertAlmostEqual(pl.speed_hold.lift, part * (0.30 - DECAY), places=3)

  def test_a_lower_set_speed_takes_it_out_at_once(self):
    # the set speed under the car's, or a driver who does not respond: the plan without the rule, one plan (0.05 s) later at most
    for name, kw in (("a lower set speed", {"v_set": 80.0}), ("a little lower", {"v_set": 98.5}), ("no response", {"force_decel": True})):
      with self.subTest(name):
        a, b = self._pair([dict({"v": 100 * KPH}, **kw)] * 40)
        self.assertAlmostEqual(a[0], DECAY, places=6)
        self.assertLess((a[1:] - b[:-1]).max(), 0.01)       # (the law's slew follows the speed, a hair apart)
        self.assertLess(b[-1], -0.1)

  def test_a_wobble_over_the_set_speed_does_not_restart_the_wait(self):
    pl = planner()
    plan(pl, 6.0, v=100 * KPH)
    plan(pl, 0.5, first=False, v=110.5 * KPH)
    self.assertGreater(plan(pl, 1.0, first=False, v=100 * KPH)[-1], 0.15)
    plan(pl, 0.5, first=False, v=111.5 * KPH)
    self.assertAlmostEqual(plan(pl, 1.0, first=False, v=100 * KPH)[-1], DECAY, places=6)

  def test_a_car_well_ahead_at_our_speed_does_not(self):
    v = 100 * KPH
    self.assertGreater(plan(planner(True), v=v, lead=(2.6 * v, 0.0))[-1], plan(without(), v=v, lead=(2.6 * v, 0.0))[-1] + 0.05)


class TestNoJumps(_Case):
  def test_it_waits_then_comes_in_slowly(self):
    a = np.array(plan(planner(), 6.0, v=100 * KPH))
    n = int(sh.HOLD_WAIT / DT_MDL)
    np.testing.assert_allclose(a[25:n - 1], DECAY, atol=1e-6)     # (the set-speed law ramps up in the first second)
    self.assertLessEqual(np.diff(a[25:]).max(), sh.HOLD_RISE * DT_MDL + 1e-6)
    self.assertAlmostEqual(a[-1], 0.30, places=3)

  def test_it_goes_out_without_a_step(self):
    v = 100 * KPH
    for name, kw in (("a turn signal", {"blinker": True}), ("a bend", {"lat": 2.5}), ("a car cuts in", {"two": (1.7 * v, 0.0)})):
      with self.subTest(name):
        on, off = planner(True), without()
        plan(on, 6.0, v=v)
        plan(off, 6.0, v=v)
        lift = np.array(plan(on, 2.0, first=False, v=v, **kw)) - np.array(plan(off, 2.0, first=False, v=v, **kw))
        self.assertGreater(np.diff(lift).min(), -sh.HOLD_FALL * DT_MDL - 1e-6)
        self.assertEqual(lift[-1], 0.0)


class TestTheSwitch(_Case):
  def test_on_by_default(self):
    pl = planner(None)
    self.assertTrue(Params().get(sh.SWITCH_PARAM) is None)
    self.assertTrue(pl.speed_hold is not None and pl.speed_hold.switch_on)
    self.assertAlmostEqual(plan(pl, v=100 * KPH)[-1], 0.30, places=3)

  def test_off_is_the_plan_without_it(self):
    pl = planner(False)
    assert pl.speed_hold is not None
    self.assertFalse(pl.speed_hold.switch_on)
    self.assertEqual(plan(pl, v=100 * KPH), plan(without(), v=100 * KPH))

  def test_a_change_takes_effect_while_driving_and_without_a_step(self):
    pl = planner(True)
    plan(pl, 6.0, v=100 * KPH)
    Params().put_bool(sh.SWITCH_PARAM, False, block=True)
    a = np.array(plan(pl, sh.SWITCH_READ_S + 1.0, first=False, v=100 * KPH))
    self.assertAlmostEqual(a[0], 0.30, places=3)
    self.assertAlmostEqual(a[-1], DECAY, places=6)
    self.assertGreater(np.diff(a).min(), -sh.HOLD_FALL * DT_MDL - 1e-6)

  def test_only_on_this_car_with_openpilots_own_gas_and_brake(self):
    self.assertTrue(planner().speed_hold is not None)
    self.assertTrue(planner(fingerprint=OTHER_CAR).speed_hold is None)
    self.assertTrue(planner(stock_acc=True).speed_hold is None)

  def test_never_together_with_upstreams_boost(self):
    self.assertTrue(planner(boost=True).speed_hold is None)


class TestNeverRaises(_Case):
  def test_a_message_without_the_numbers_is_a_plan_without_it(self):
    hold = planner().speed_hold
    assert hold is not None
    good = build_sm(v=100 * KPH)
    for _ in range(100):
      hold.update(good, DECAY, 110 * KPH, 0.0, True)
    self.assertGreater(hold.lift, 0.3)
    for name, sm in (("no path", build_sm(v=100 * KPH, path=[])), ("not a number", build_sm(v=100 * KPH, path=[math.nan] * 33)), ("nothing", {})):
      with self.subTest(name):
        self.assertEqual(hold.update(sm, DECAY, 110 * KPH, 0.0, True), DECAY)
        self.assertEqual(hold.lift, 0.0)
    self.assertEqual(hold.update(good, DECAY, 110 * KPH, 0.0, True), DECAY)   # and it is back only after the wait
    for _ in range(100):
      a = hold.update(good, DECAY, 110 * KPH, 0.0, True)
    self.assertAlmostEqual(a, 0.30, places=3)
