"""FORK(HONDA_ACCORD_9G_AU): the speed hold (speed_hold.py) in the real LongitudinalPlanner of this car.

Four things are pinned. The car holds the set speed on a free road at 60 and at 110, where the plan without the rule lets
it decay. Behind a car just under the set speed it closes up, and never as near as the lead law allows. Behind a car far
under the set speed it adds nothing, also when the driver has just raised it. And the plan is the one without the rule, to
the bit, on every frame on which the model asks for a shut pedal or less: that is what keeps a red light, a queue or a bend
exactly as late and as firm as before.
"""
import math
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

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
MOST = 0.5       # m/s^2, the most it asks for at 100 km/h on aggressive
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
             blinker=False, end=1.0, ahead=None, lat=0.0, path=None, force_decel=False, start=0.0, a_lead=0.0, limit=None) -> _SM:
  """v m/s, v_set km/h. limit: the map's speed limit, km/h (0: the map knows none here). The model's path runs evenly from v to
  v * end in 10 s, or its 10 s average to v + ahead.
  start: the whole path runs this much faster than the car. lead, two: (dRel, vRel). lat: the path's sideways acceleration in 3 s, m/s^2."""
  services = {}
  for service in ("vehicleParameters", "carStateSP", "liveMapDataSP", "gpsLocationExternal", "gpsLocation", "selfdriveStateSP"):
    services[service] = getattr(messaging.new_message(service), service)
  if limit is not None:
    services["liveMapDataSP"].speedLimit, services["liveMapDataSP"].speedLimitValid = limit * KPH, limit > 0
    services["gpsLocationExternal"].unixTimestampMillis = services["gpsLocation"].unixTimestampMillis = 1 << 40   # a position, not too old
  rs = messaging.new_message('radarState')
  for msg, ld in ((rs.radarState.leadOne, lead), (rs.radarState.leadTwo, two)):
    if ld is not None:
      msg.present, msg.dRel, msg.vRel, msg.vLead, msg.vLeadK = True, ld[0], ld[1], v + ld[1], v + ld[1]
      msg.aLeadK = a_lead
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
  vel = v * (1 + (end - 1) * T_IDXS / T_IDXS[-1]) + start
  pos = v * T_IDXS * (1 + (end - 1) * T_IDXS / T_IDXS[-1] / 2) if ahead is None else (v + ahead) * T_IDXS
  pos = pos + start * T_IDXS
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


def first_difference(a, b):
  """(frame, a, b) of the first frame that is not identical. assertEqual on two long runs takes minutes to print what differs."""
  assert len(a) == len(b)
  return next(((i, x, y) for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y), None)


class _Case(OpenpilotTestCase):
  def tearDown(self):
    for key in (sh.SWITCH_PARAM, "ElesysAccelBoost", "SpeedLimitMode", "SpeedLimitOffsetType", "SpeedLimitValueOffset", "SpeedLimitMapStrict", "IsMetric"):
      Params().remove(key)

  def _drive(self, pl, seconds, v, v_set, gap=None, v_lead=0.0, second=False, **kw):
    """The car does what the plan asks: its speed and the distance to the car ahead after each plan, and what the rule added."""
    out = []
    for _ in range(int(round(seconds / DT_MDL))):
      ld = None if gap is None else (gap, v_lead - v)
      a = plan(pl, DT_MDL, first=False, v=v, v_set=v_set, lead=None if second else ld, two=ld if second else None, **kw)[0]
      v += a * DT_MDL
      gap = None if gap is None else gap + (v_lead - v) * DT_MDL
      out.append((v, gap, 0.0 if pl.speed_hold is None else pl.speed_hold.lift))
    return out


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
    self.assertAlmostEqual(got[Personality.relaxed], MOST / 3, delta=0.005)
    self.assertAlmostEqual(got[Personality.standard], MOST / 2, places=3)
    self.assertAlmostEqual(got[Personality.aggressive], MOST, places=3)

  def test_never_more_than_the_most_it_asks_for(self):
    # a wish that rises faster than the lift falls: the sum stays at MOST, and at the model's own above that
    pl = planner()
    plan(pl, 6.0, v=100 * KPH, wish=-0.05)
    a = [plan(pl, DT_MDL, first=False, v=100 * KPH, wish=float(w))[0] for w in np.linspace(-0.05, 0.7, 12)]
    for w, x in zip(np.linspace(-0.05, 0.7, 12), a, strict=True):
      self.assertLess(x, max(MOST, w) + 1e-6)

  def test_less_the_closer_it_is(self):
    # 0.5 m/s^2 per m/s: 0.4 m/s under the set speed it asks for 0.2, whatever the strength
    pl = planner()
    plan(pl, v=108.56 * KPH, v_set=110.0)
    assert pl.speed_hold is not None
    self.assertAlmostEqual(pl.speed_hold.lift, 0.2 - DECAY, places=3)

  def test_a_model_that_asks_for_more_is_left_alone(self):
    self.assertEqual(plan(planner(True), v=100 * KPH, wish=0.6), plan(without(), v=100 * KPH, wish=0.6))

  def test_a_path_that_starts_above_or_below_the_cars_speed(self):
    # the current model starts its path up to 0.3 m/s above the car, the older one up to 0.8 under it: neither slows
    for start in (0.3, -0.8):
      with self.subTest(start=start):
        self.assertAlmostEqual(plan(planner(), v=100 * KPH, start=start)[-1], MOST, places=3)

  def test_a_raised_set_speed_is_driven_up_to(self):
    pl = planner()
    v = 60 * KPH
    plan(pl, 3.0, v=v, v_set=60.0)
    for _ in range(int(40 / DT_MDL)):
      v += plan(pl, DT_MDL, first=False, v=v, v_set=80.0)[0] * DT_MDL
    self.assertGreater(v, 78 * KPH)
    self.assertLess(max(roll(planner(), 60, 80.0, 40)), 60.1)   # 20 under without having been asked: slow for a reason
    plan(pl, 3.0, v=60 * KPH, v_set=60.0)                       # raised, then lowered again: not asked any more
    plan(pl, 1.0, first=False, v=60 * KPH, v_set=90.0)
    self.assertAlmostEqual(plan(pl, 3.0, first=False, v=60 * KPH, v_set=80.0)[-1], DECAY, places=3)

  @staticmethod
  def _bend(pl, kph):
    """The planner's target lowered for a bend, as bend ease and Smart Cruise Control do; the set speed stays."""
    return mock.patch.object(pl.bend_ease, 'apply', lambda source, v: (custom.LongitudinalPlanSP.LongitudinalPlanSource.sccVision, min(v, kph * KPH)))

  def test_a_bend_that_ends_is_no_raised_set_speed(self):
    # 20 km/h under a set speed nobody has raised: slow for a reason, before a bend the planner slows for and after it
    runs = []
    for pl in (planner(), without()):
      out = plan(pl, 3.0, v=90 * KPH, v_set=110.0)
      with self._bend(pl, 80.0):
        out += plan(pl, 4.0, first=False, v=88 * KPH, v_set=110.0)
        self.assertEqual(pl.mpc.source, log.LongitudinalPlan.LongitudinalPlanSource.cruise)   # the bend's target is the plan
      runs.append(out + plan(pl, 6.0, first=False, v=88 * KPH, v_set=110.0))
    self.assertIsNone(first_difference(*runs))

  def test_a_raised_set_speed_is_still_known_after_a_bend(self):
    pl = planner()
    assert pl.speed_hold is not None
    plan(pl, 1.0, v=60 * KPH, v_set=60.0)
    self.assertGreater(plan(pl, 4.0, first=False, v=85 * KPH, v_set=110.0)[-1], 0.4)
    with self._bend(pl, 80.0):
      plan(pl, 4.0, first=False, v=82 * KPH, v_set=110.0)
      self.assertEqual(pl.speed_hold.lift, 0.0)
    self.assertGreater(plan(pl, 4.0, first=False, v=80 * KPH, v_set=110.0)[-1], 0.4)


class TestCruiseComesOn(_Case):
  """card writes the set speed cruise comes on with a moment after control is on. A plan that runs in between sees the old one."""

  @staticmethod
  def _drive_parts(pl, *parts, v_kph=60.0) -> list[tuple[float, float]]:
    """parts: (seconds, set speed in km/h, None for control off). The car does what the plan asks: each plan, and the speed after it."""
    v, out = v_kph * KPH, []
    pl.update(cast(Any, build_sm(v=v, engaged=False)))
    for seconds, v_set in parts:
      kw: dict[str, Any] = {"engaged": False} if v_set is None else {"v_set": v_set}
      for _ in range(int(round(seconds / DT_MDL))):
        pl.update(cast(Any, build_sm(v=v, **kw)))
        v += float(pl.output_a_target) * DT_MDL if kw.get("engaged", True) else 0.0
        out.append((float(pl.output_a_target), v))
    return out

  def _same_as_without(self, *parts):
    self.assertIsNone(first_difference(self._drive_parts(planner(), *parts), self._drive_parts(without(), *parts)))

  def test_a_set_speed_written_after_the_first_plan_is_no_raise(self):
    # cruise was last set to 60 and comes on at 105, the car drives 60. Nobody asked for 105, so for a minute the rule adds nothing
    self._same_as_without((DT_MDL, 60.0), (60.0, 105.0))
    self._same_as_without((4 * DT_MDL, 60.0), (20.0, 105.0))   # card 20 times as late as it ever was in the logs
    self._same_as_without((1.0, 80.0), (1.0, None), (DT_MDL, 60.0), (20.0, 105.0))   # not the first time cruise comes on

  def test_nor_after_an_unset_one_or_with_resume(self):
    self._same_as_without((DT_MDL, 255.0), (60.0, 105.0))      # never set since the car was started
    self._same_as_without((DT_MDL, 0.0), (60.0, 105.0))
    self._same_as_without((60.0, 80.0))                        # resume: the old set speed is the new one
    # raised from 80 to 100, off before the car got there, and back on with resume: that raise is over
    self._same_as_without((1.0, 80.0), (4 * DT_MDL, 100.0), (1.0, None), (60.0, 100.0))

  def test_after_that_moment_a_raise_counts_as_ever(self):
    for on_s in (0.3, 1.0, 5.0):
      with self.subTest(on_s=on_s):
        parts = ((on_s, 60.0), (40.0, 80.0))
        run = self._drive_parts(planner(), *parts)
        with mock.patch.object(sh, 'ENGAGE_QUIET', 0.0):
          self.assertIsNone(first_difference(run, self._drive_parts(planner(), *parts)))
        self.assertGreater(run[-1][1], 78 * KPH)

  def test_a_press_in_that_moment_does_not_count_and_the_next_one_does(self):
    # it looks like card's own write. 60 to 80 then: the car stays where it is, as with 80 from the start. 5 more: it drives up to 85
    start = ((2 * DT_MDL, 60.0), (20.0, 80.0))
    self._same_as_without(*start)
    self.assertGreater(self._drive_parts(planner(), *start, (45.0, 85.0))[-1][1], 83 * KPH)


class TestBehindACar(_Case):
  def _follow(self, pl, v_kph, gap_s, seconds=70.0):
    v = v_lead = v_kph * KPH
    gap, least = gap_s * v, 1e3
    plan(pl, DT_MDL, v=v, v_set=v_kph + 8, lead=(gap, 0.0))
    for _ in range(int(seconds / DT_MDL)):
      v += plan(pl, DT_MDL, first=False, v=v, v_set=v_kph + 8, lead=(gap, v_lead - v))[0] * DT_MDL
      gap += (v_lead - v) * DT_MDL
      least = min(least, gap)
    return gap, least, v

  def test_it_closes_up_and_never_to_the_lead_laws_own_gap(self):
    for v_kph in (60.0, 70.0, 100.0):
      with self.subTest(v_kph=v_kph):
        aim = sh.LEAD_TIME * v_kph * KPH + sh.LEAD_ROOM
        before, after = self._follow(without(), v_kph, 3.5), self._follow(planner(), v_kph, 3.5)
        self.assertGreater(before[0], after[0] + 5)
        self.assertLess(after[0], aim + 4)
        self.assertGreater(after[1], 1.25 * v_kph * KPH + 6)   # the lead's law, even with a model that never eases by itself
        self.assertAlmostEqual(after[2], v_kph * KPH, delta=0.5)

  def test_under_50_it_stays_three_seconds_away(self):
    gap, least, v = self._follow(planner(), 46.0, 4.5)
    self.assertLess(gap, (sh.LEAD_NEAR + 0.3) * v)
    self.assertGreater(least, (sh.LEAD_NEAR - 0.5) * 46 * KPH)

  def test_a_car_that_disappears_may_still_be_there(self):
    v = 70 * KPH
    pl = planner()
    plan(pl, v=v, v_set=78.0, lead=(2.0 * v, 0.0))
    a = plan(pl, 5.0, first=False, v=v, v_set=78.0)
    n = int(sh.LEAD_LOST_WAIT / DT_MDL)
    self.assertLessEqual(max(a[2:n - 1]), 0.0)
    self.assertGreater(a[-1], 0.3)

  def test_nothing_once_that_car_slows(self):
    v = 70 * KPH
    pl, ref = planner(), without()
    self.assertGreater(plan(pl, v=v, v_set=78.0, lead=(3.5 * v, 0.0))[-1], 0.1)
    plan(ref, v=v, v_set=78.0, lead=(3.5 * v, 0.0))
    kw: dict[str, Any] = {"first": False, "v": v, "v_set": 78.0, "lead": (3.5 * v, 0.0), "a_lead": -0.9}
    self.assertAlmostEqual(plan(pl, 0.5, **kw)[-1], plan(ref, 0.5, **kw)[-1], places=6)

  def test_a_raised_set_speed_does_not_close_up_to_a_slower_car(self):
    # Set from 60 to 90 behind a car that drives 60 (the model keeps the distance: a wish of 0): the rule adds nothing for as
    # long as that car is there, and the car stays where the plan without the rule keeps it. Once it is gone the raise is still
    # known, and the car drives up to 90.
    v = 60 * KPH
    for gap_s, second in ((2.5, False), (3.5, False), (4.5, False), (3.5, True)):
      with self.subTest(gap_s=gap_s, second=second):
        runs = []
        for pl in (planner(), without()):
          plan(pl, 1.0, v=v, v_set=60.0, lead=(gap_s * v, 0.0))   # cruise on for a second: a raise in its first moment does not count
          runs.append((pl, self._drive(pl, 60.0, v, 90.0, gap_s * v, v, second, wish=0.0)))
        (on, behind), (off, ref) = runs
        self.assertEqual(max(x[2] for x in behind), 0.0)
        self.assertIsNone(first_difference([x[:2] for x in behind], [x[:2] for x in ref]))
        v_now = behind[-1][0]
        self.assertGreater(self._drive(on, 45.0, v_now, 90.0)[-1][0], 88 * KPH)
        self.assertLess(self._drive(off, 45.0, v_now, 90.0)[-1][0], v_now)

  def test_a_raised_set_speed_counts_while_the_car_ahead_is_five_seconds_away(self):
    v = 70 * KPH
    pl = planner()
    plan(pl, 1.0, v=v, v_set=70.0)
    self.assertGreater(plan(pl, 3.0, first=False, v=v, v_set=100.0, lead=(5.5 * v, 2.0))[-1], 0.3)
    self.assertAlmostEqual(plan(pl, 1.0, first=False, v=v, v_set=100.0, lead=(4.9 * v, 2.0))[-1], DECAY, places=6)
    self.assertGreater(plan(pl, sh.LEAD_LOST_WAIT + 3.0, first=False, v=v, v_set=100.0, lead=(5.5 * v, 2.0))[-1], 0.3)

  def test_a_raised_set_speed_comes_no_nearer_than_five_seconds_to_a_car_further_ahead(self):
    # from 60 to 90 with a car 7 s ahead that drives 60: it closes up, arrives at 5 s with that car's speed, and stays there
    v = 60 * KPH
    pl = planner()
    plan(pl, 1.0, v=v, v_set=60.0, lead=(7 * v, 0.0))
    run = self._drive(pl, 90.0, v, 90.0, 7 * v, v)
    self.assertGreater(min(x[1] for x in run), 4.7 * v)
    self.assertLess(run[-1][1], 5.3 * v)
    self.assertAlmostEqual(run[-1][0], v, delta=0.7)
    # with that car lost again and again it does not go on closing up between two sightings
    for i in range(20):
      self.assertAlmostEqual(max(plan(pl, 1.0, first=False, v=v, v_set=90.0, lead=None if i % 2 else (4.5 * v, 0.0))[-10:]), DECAY, places=6)

  def test_a_little_raise_behind_a_car_still_closes_up(self):
    # up to 10 km/h under the set speed nothing depends on who set it
    v = 60 * KPH
    pl = planner()
    plan(pl, DT_MDL, v=v, v_set=60.0, lead=(3.5 * v, 0.0))
    v_end, gap, _ = self._drive(pl, 70.0, v, 68.0, 3.5 * v, v)[-1]
    self.assertLess(gap, sh.LEAD_TIME * v + sh.LEAD_ROOM + 4)
    self.assertAlmostEqual(v_end, v, delta=0.5)

  def test_never_past_the_set_speed_law(self):
    # 0.36 km/h under the set speed the law allows less than 0.1 m/s^2; over it, it asks to slow and nothing holds it up
    self.assertLess(plan(planner(), v=109.64 * KPH, v_set=110.0)[-1], 0.1)
    over = plan(planner(), v=111.0 * KPH, v_set=110.0)[-1]
    self.assertEqual(over, plan(without(), v=111.0 * KPH, v_set=110.0)[-1])
    self.assertLess(over, -0.05)


class TestWhenARaiseIsOver(_Case):
  """It is remembered until the car has lost 10 km/h since, or the speed limit has fallen under what it was. Then the car is slow for a
  reason: 20 km/h under the set speed the rule adds nothing, until the next raise."""

  def _raised(self, v_kph, v_from, v_to, limit=None, **limits):
    """A planner at v_kph whose set speed has just gone from v_from to v_to. limits: the speed limits before it, a second and a half each."""
    pl = planner()
    plan(pl, 1.5, v=v_kph * KPH, v_set=v_from, limit=limit)
    for kph in limits.get("then", ()):
      plan(pl, 1.5, first=False, v=v_kph * KPH, v_set=v_from, limit=kph)
      limit = kph
    plan(pl, DT_MDL, first=False, v=v_kph * KPH, v_set=v_to, limit=limit)
    self.assertTrue(self._open(pl))
    return pl

  @staticmethod
  def _open(pl) -> bool:
    return pl.speed_hold._asked

  def _slow_to(self, pl, v, v_kph, v_set, **kw) -> float:
    while v > v_kph * KPH:
      v = self._drive(pl, DT_MDL, v, v_set, wish=-0.8, **kw)[-1][0]
    return v

  def _still_drives_up(self, pl, v, v_set, **kw):
    self.assertTrue(self._open(pl))
    self.assertGreater(self._drive(pl, 45.0, v, v_set, **kw)[-1][0], (v_set - 2.5) * KPH)

  def _stays(self, pl, v, v_set, **kw):
    self.assertFalse(self._open(pl))
    run = self._drive(pl, 45.0, v, v_set, **kw)
    self.assertLess(max(x[0] for x in run), v + 0.5 * KPH)
    self.assertEqual(max(x[2] for x in run[20:]), 0.0)   # the rest of what it gave before fades out first

  def test_an_exit_ends_it_and_the_next_raise_counts(self):
    # 98 to 110 behind a car at 98, which is there for half a minute. Then the exit: the model slows the car to 60, and the road is free
    pl = self._raised(98.0, 98.0, 110.0)
    v = self._drive(pl, 30.0, 98 * KPH, 110.0, 2.5 * 98 * KPH, 98 * KPH)[-1][0]
    self.assertTrue(self._open(pl))
    v = self._slow_to(pl, v, 60.0, 110.0, blinker=True)
    self._stays(pl, v, 110.0)
    plan(pl, DT_MDL, first=False, v=60 * KPH, v_set=115.0)
    self._still_drives_up(pl, 60 * KPH, 115.0)

  def test_ten_lost_since_its_best_end_it_and_nine_do_not(self):
    # from 80 up to 90, then slowed: by a bend, a queue, a car ahead. 79 is only 1 under where the raise was given, but 11 lost
    for lost, still in ((9.0, True), (11.0, False)):
      with self.subTest(lost=lost):
        pl, v = self._raised(80.0, 80.0, 110.0), 80 * KPH
        while v < 90 * KPH:
          v = self._drive(pl, DT_MDL, v, 110.0)[-1][0]
        v = self._slow_to(pl, v, 90.0 - lost, 110.0)
        (self._still_drives_up if still else self._stays)(pl, v, 110.0)

  def test_a_limit_that_comes_and_goes_ends_it(self):
    # 80 on a road marked 80. The map says 110 for a few seconds, the car takes it over by itself, and the map says 80 again
    for mode in (0, 1, 2, 3):   # speed limit mode: off, information, warning, assist
      with self.subTest(mode=mode):
        Params().put("SpeedLimitMode", mode, block=True)
        pl = self._raised(80.0, 80.0, 110.0, limit=80.0, then=(110.0,))
        v = self._drive(pl, 2.5, 80 * KPH, 110.0, limit=110.0)[-1][0]
        self.assertTrue(self._open(pl))
        v = self._drive(pl, 1.5, v, 110.0, limit=80.0)[-1][0]   # a new limit counts after a second
        self.assertLess(v, 85 * KPH)
        self._stays(pl, v, 110.0, limit=80.0)
    plan(pl, DT_MDL, first=False, v=80 * KPH, v_set=115.0, limit=80.0)   # the next raise counts, also over the limit
    self._still_drives_up(pl, 80 * KPH, 115.0, limit=80.0)

  def test_a_real_drop_while_it_speeds_up_ends_it(self):
    pl, v = self._raised(60.0, 60.0, 110.0, limit=110.0), 60 * KPH
    while v < 85 * KPH:
      v = self._drive(pl, DT_MDL, v, 110.0, limit=110.0)[-1][0]
    v = self._drive(pl, 0.5, v, 110.0, limit=90.0)[-1][0]
    self.assertTrue(self._open(pl))   # a limit counts once it has held for a second, here as on the screen
    v = self._drive(pl, 1.0, v, 110.0, limit=90.0)[-1][0]
    self._stays(pl, v, 110.0, limit=90.0)

  def test_more_than_the_limit_on_purpose_is_driven_up_to(self):
    self._still_drives_up(self._raised(60.0, 60.0, 90.0, limit=80.0), 60 * KPH, 90.0, limit=80.0)

  def test_a_raise_before_the_map_has_the_new_limit_ends_with_it(self):
    # by hand from 60 to 80 a moment before the map says 80 too. A slow car ahead, then a side road: 6 km/h lost, and the map says 60
    pl = self._raised(60.0, 60.0, 80.0, limit=60.0)
    plan(pl, 1.5, first=False, v=60 * KPH, v_set=80.0, limit=80.0)
    self._drive(pl, 10.0, 60 * KPH, 80.0, 2.5 * 60 * KPH, 60 * KPH, limit=80.0, wish=0.0)
    self.assertTrue(self._open(pl))
    plan(pl, 1.5, first=False, v=54 * KPH, v_set=80.0, limit=60.0, blinker=True)
    self._stays(pl, 54 * KPH, 80.0, limit=60.0)

  def test_a_lower_limit_at_or_above_the_set_speed_does_not(self):
    pl = self._raised(60.0, 60.0, 80.0, limit=110.0)
    for limit in (100.0, 90.0, 80.0):
      plan(pl, 1.5, first=False, v=60 * KPH, v_set=80.0, limit=limit)
    self._still_drives_up(pl, 60 * KPH, 80.0, limit=80.0)

  def test_the_drivers_offset_belongs_to_the_limit(self):
    # limit + 10 km/h, and + 5 %: 110 is 115.5, and the car sets 116
    for kind, offset, v_to, before, after in ((1, 10, 90.0, 110.0, 80.0), (2, 5, 116.0, 120.0, 110.0)):
      with self.subTest(offset=offset):
        Params().put("SpeedLimitOffsetType", kind, block=True)
        Params().put("SpeedLimitValueOffset", offset, block=True)
        Params().put_bool("IsMetric", True, block=True)
        pl = self._raised(60.0, 60.0, v_to, limit=before)
        plan(pl, 1.5, first=False, v=60 * KPH, v_set=v_to, limit=after)
        self.assertAlmostEqual(pl.limit_hold.speed_limit_final_last / KPH, after + 10 if kind == 1 else after * 1.05, places=2)
        self._still_drives_up(pl, 60 * KPH, v_to, limit=after)

  def test_a_lost_limit_ends_nothing(self):
    # 15 s behind a car at the same speed on a road with no limit in the map: after 10 s the planner knows none at all
    for key in ("SpeedLimitMapStrict", "IsMetric"):
      Params().put_bool(key, True, block=True)
    Params().put("SpeedLimitOffsetType", 1, block=True)
    Params().put("SpeedLimitValueOffset", 5, block=True)   # an offset alone is no limit
    def lost():
      pl = self._raised(60.0, 60.0, 90.0, limit=90.0)
      self._drive(pl, 15.0, 60 * KPH, 90.0, 3.5 * 60 * KPH, 60 * KPH, limit=0.0, wish=0.0)
      self.assertEqual(pl.limit_hold.speed_limit_final_last, 0.0)
      self.assertTrue(self._open(pl))
      return pl
    self._still_drives_up(lost(), 60 * KPH, 90.0, limit=0.0)
    self._still_drives_up(lost(), 60 * KPH, 90.0, limit=90.0)   # the same one again
    pl = lost()
    plan(pl, 1.5, first=False, v=60 * KPH, v_set=90.0, limit=60.0)   # a lower one
    self._stays(pl, 60 * KPH, 90.0, limit=60.0)

  def test_the_first_limit_known_after_the_raise_is_no_drop_and_a_lower_one_is(self):
    pl = self._raised(60.0, 60.0, 110.0)
    plan(pl, 1.5, first=False, v=60 * KPH, v_set=110.0, limit=80.0)
    self.assertTrue(self._open(pl))
    plan(pl, 1.5, first=False, v=60 * KPH, v_set=110.0, limit=60.0)
    self._stays(pl, 60 * KPH, 110.0, limit=60.0)

  def test_a_limit_that_cannot_be_read_is_none(self):
    # a planner without it, or a number that is none: the rule does what it does where no limit is known, and raises nothing
    def run(limits) -> list[float]:
      hold = planner().speed_hold
      assert hold is not None
      return [hold.update(build_sm(v=60 * KPH, v_set=60.0 if i < 20 else 90.0), DECAY, (60.0 if i < 20 else 90.0) * KPH, 0.0, True, *limits(i))
              for i in range(100)]
    def final(x):
      return SimpleNamespace(speed_limit_final_last=x)
    ref = run(lambda i: ())
    self.assertGreater(ref[-1], 0.3)
    with mock.patch.object(sh.cloudlog, 'exception') as log_exception:
      for bad in (None, object(), *map(final, (None, "x", math.nan, math.inf, -math.inf, 0.0, -5.0))):
        with self.subTest(bad=bad):
          self.assertIsNone(first_difference(run(lambda i, bad=bad: (bad,)), ref))
          self.assertIsNone(first_difference(run(lambda i, bad=bad: (final(25.0) if i < 30 else bad,)), ref))   # broken after the raise
          self.assertIsNone(first_difference(run(lambda i, bad=bad: (bad if i < 30 else final(20.0),)), ref))   # until after the raise
          # and a good one is read, also after a broken one: from 20 to 15 m/s
          self.assertLess(run(lambda i, bad=bad: (bad if i < 30 else final(20.0 if i < 60 else 15.0),))[-1], 0.0)
      log_exception.assert_not_called()


class TestItReallyPushes(_Case):
  """The rule hands the model's request back when a message lacks something it reads, which looks like a rule that has nothing to do.
  So with the real messages: it pushes, and it never took that way out."""

  def _quiet(self):
    return mock.patch.object(sh.cloudlog, 'exception')

  def test_on_a_free_road_at_every_speed(self):
    with self._quiet() as log_exception:
      for v_kph in (42, 46, 55, 65, 80, 95, 110, 130):
        for personality in (Personality.aggressive, Personality.standard, Personality.relaxed):
          with self.subTest(v_kph=v_kph, personality=personality):
            kw = {"v": v_kph * KPH, "v_set": v_kph + 6.0, "personality": personality}
            self.assertAlmostEqual(plan(without(), **kw)[-1], DECAY, places=6)
            most = sh.HOLD_ACCEL[personality.raw if hasattr(personality, 'raw') else personality] * np.interp(v_kph * KPH, sh.HOLD_SPEED_BP, sh.HOLD_SPEED_V)
            part = sh.fade(v_kph * KPH, sh.SPEED_BP)
            self.assertAlmostEqual(plan(planner(None), **kw)[-1], DECAY + part * (most - DECAY), delta=0.005)
      log_exception.assert_not_called()

  def test_behind_a_car_and_after_a_raise(self):
    with self._quiet() as log_exception:
      v = 70 * KPH
      pl = planner(None)
      self.assertGreater(plan(pl, v=v, v_set=78.0, lead=(3.5 * v, 0.0), two=(5.0 * v, 0.0))[-1], 0.1)
      self.assertGreater(plan(pl, 6.0, first=False, v=v, v_set=110.0)[-1], 0.3)
      log_exception.assert_not_called()
      assert pl.speed_hold is not None
      self.assertFalse(pl.speed_hold._logged)


class TestBrakingIsUntouched(_Case):
  def _pair(self, frames):
    on, off = planner(True), without()
    plan(on, 6.0, v=100 * KPH)
    plan(off, 6.0, v=100 * KPH)
    a = [plan(on, DT_MDL, first=False, **kw)[0] for kw in frames]
    b = [plan(off, DT_MDL, first=False, **kw)[0] for kw in frames]
    return np.array(a), np.array(b)

  def test_the_plan_is_the_models_on_every_frame_it_asks_to_slow(self):
    slow, fast = np.linspace(DECAY, -1.5, 120), np.concatenate([[DECAY] * 5, [-0.24] * 5, [-0.6] * 20])
    wobble = np.where(np.arange(80) % 8 < 4, -0.03, -0.24)
    for name, wish in (("slow", slow), ("a step", fast), ("wobble", wobble)):
      with self.subTest(name):
        a, b = self._pair([{"v": 100 * KPH, "wish": float(w)} for w in wish])
        braking = np.array([float(np.float32(w)) <= np.interp(100 * KPH, sh.PEDAL_SHUT_BP, sh.PEDAL_SHUT_V) for w in wish])
        self.assertTrue(braking.any())
        np.testing.assert_array_equal(a[braking], b[braking])
        self.assertTrue((a >= b).all())

  def test_a_dip_keeps_it_out_for_the_wait(self):
    frames = [{"v": 100 * KPH, "wish": -0.3}] * 10 + [{"v": 100 * KPH}] * 100
    a, b = self._pair(frames)
    n = int(sh.HOLD_WAIT / DT_MDL)
    np.testing.assert_array_equal(a[:10 + n - 1], b[:10 + n - 1])
    self.assertGreater(a[-1], b[-1] + 0.2)

  def test_the_gentle_start_of_a_stop_takes_it_out_before_the_model_brakes(self):
    # the wish sinks by 0.02 m/s^2 a second, as before a red light far ahead: the rule is gone by the shut pedal (-0.23), not dropped there
    wish = np.linspace(DECAY, -0.227, 200)
    a, b = self._pair([{"v": 100 * KPH, "wish": float(w)} for w in wish])
    self.assertLess(a[-1] - b[-1], 0.08)
    self.assertGreater(np.diff(a).min() / DT_MDL, -sh.HOLD_FALL - 0.1)

  def test_every_sign_of_something_ahead_keeps_it_out(self):
    v = 100 * KPH
    for name, kw in {
      "the path slows": {"end": 0.89},
      "only its end slows": {"end": 0.89, "ahead": 0.0},
      "its average is behind": {"ahead": -0.6},
      "a bend": {"lat": 1.9},
      "a turn signal": {"blinker": True},
      "a car 1.7 s ahead": {"lead": (1.7 * v, 0.0)},
      "a second car": {"two": (1.7 * v, 0.0)},
      "a slower car far ahead": {"lead": (90.0, -6.0)},
      "16 km/h under the set speed": {"v_set": 116.0},
      "below 38 km/h": {"v": 37 * KPH, "v_set": 45.0},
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
        self.assertAlmostEqual(pl.speed_hold.lift, part * (MOST - DECAY), places=3)

  def test_a_lower_set_speed_takes_it_out_at_once(self):
    # the set speed under the car's, or a driver who does not respond: the plan without the rule, one plan (0.05 s) later at most
    for name, kw in (("a lower set speed", {"v_set": 80.0}), ("a little lower", {"v_set": 98.5}), ("no response", {"force_decel": True})):
      with self.subTest(name):
        a, b = self._pair([dict({"v": 100 * KPH}, **kw)] * 40)
        self.assertAlmostEqual(a[0], DECAY, places=6)
        self.assertLess((a[1:] - b[:-1]).max(), 0.02)       # (the law's slew follows the speed, a hair apart)
        self.assertLess(b[-1], -0.1)

  def test_a_wobble_over_the_set_speed_does_not_restart_the_wait(self):
    pl = planner()
    plan(pl, 6.0, v=100 * KPH)
    plan(pl, 0.5, first=False, v=110.5 * KPH)
    self.assertGreater(plan(pl, 1.0, first=False, v=100 * KPH)[-1], 0.15)
    plan(pl, 0.5, first=False, v=111.5 * KPH)
    self.assertAlmostEqual(plan(pl, sh.HOLD_WAIT - DT_MDL, first=False, v=100 * KPH)[-1], DECAY, places=6)

  def test_a_car_well_ahead_at_our_speed_does_not(self):
    v = 100 * KPH
    self.assertGreater(plan(planner(True), v=v, lead=(2.6 * v, 0.0))[-1], plan(without(), v=v, lead=(2.6 * v, 0.0))[-1] + 0.05)


class TestNoJumps(_Case):
  def test_it_waits_then_comes_in_slowly(self):
    a = np.array(plan(planner(), 6.0, v=100 * KPH))
    n = int(sh.HOLD_WAIT / DT_MDL)
    self.assertLessEqual(a[:n - 1].max(), DECAY + 1e-6)
    self.assertLessEqual(np.diff(a[n:]).max(), sh.HOLD_RISE * DT_MDL + 1e-6)
    self.assertAlmostEqual(a[-1], MOST, places=3)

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
    self.assertAlmostEqual(plan(pl, v=100 * KPH)[-1], MOST, places=3)

  def test_off_is_the_plan_without_it(self):
    pl = planner(False)
    assert pl.speed_hold is not None
    self.assertFalse(pl.speed_hold.switch_on)
    self.assertEqual(plan(pl, v=100 * KPH), plan(without(), v=100 * KPH))

  def test_off_is_the_plan_without_it_through_a_whole_drive(self):
    # everything the rule reacts to, one after the other; with the switch on the same drive comes out different
    v = 70 * KPH
    parts: list[tuple[float, dict[str, Any]]] = [
      (3.0, {"v_set": 70.0}), (5.0, {"v_set": 76.0}), (5.0, {"v_set": 100.0}), (3.0, {"v_set": 100.0, "lead": (4.0 * v, 0.0)}),
      (3.0, {"v_set": 76.0, "lead": (3.0 * v, -1.0), "a_lead": -0.5}), (4.0, {"v_set": 76.0}), (2.0, {"v_set": 76.0, "blinker": True}),
      (3.0, {"v_set": 76.0, "wish": -0.1}), (2.0, {"v_set": 76.0, "wish": -0.8, "end": 0.5}), (4.0, {"v_set": 76.0}), (2.0, {"v_set": 60.0}),
      (4.0, {"v_set": 78.0, "personality": Personality.relaxed})]
    ref = without()     # built first: it shares the switch's param
    runs = []
    for pl in (ref, planner(False)):
      pl.update(cast(Any, build_sm(v=v, v_set=70.0, engaged=False)))
      out = []
      for seconds, kw in parts:
        for _ in range(int(round(seconds / DT_MDL))):
          pl.update(cast(Any, build_sm(v=v, **kw)))
          out.append((float(pl.output_a_target), bool(pl.output_should_stop), str(pl.mpc.source), *map(float, pl.a_desired_trajectory)))
      runs.append(out)
    self.assertIsNone(first_difference(runs[1], runs[0]))
    on, off = planner(True), without()
    plan(on, DT_MDL, v=v, v_set=70.0)
    plan(off, DT_MDL, v=v, v_set=70.0)
    differs = [max(abs(a - b) for a, b in zip(plan(on, s, first=False, v=v, **kw), plan(off, s, first=False, v=v, **kw), strict=True)) for s, kw in parts]
    self.assertGreater(min(differs[1], differs[2], differs[9]), 0.2)

  def test_a_change_takes_effect_while_driving_and_without_a_step(self):
    pl = planner(True)
    plan(pl, 6.0, v=100 * KPH)
    Params().put_bool(sh.SWITCH_PARAM, False, block=True)
    a = np.array(plan(pl, sh.SWITCH_READ_S + 1.0, first=False, v=100 * KPH))
    self.assertAlmostEqual(a[0], MOST, places=3)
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
    far = {"v": 100 * KPH, "lead": (150.0, 0.0)}
    for name, sm in (("no path", build_sm(v=100 * KPH, path=[])), ("not a number", build_sm(v=100 * KPH, path=[math.nan] * 33)), ("nothing", {}),
                     ("a car at no distance", build_sm(v=100 * KPH, lead=(math.nan, 0.0))), ("with no speed", build_sm(v=100 * KPH, two=(150.0, math.nan))),
                     ("with no acceleration", build_sm(a_lead=math.nan, **far))):
      with self.subTest(name):
        for _ in range(100):
          hold.update(build_sm(**far), DECAY, 110 * KPH, 0.0, True)
        self.assertGreater(hold.lift, 0.3)
        self.assertEqual(hold.update(sm, DECAY, 110 * KPH, 0.0, True), DECAY)
        self.assertEqual(hold.lift, 0.0)
    self.assertEqual(hold.update(good, DECAY, 110 * KPH, 0.0, True), DECAY)   # and it is back only after the wait
    for _ in range(100):
      a = hold.update(good, DECAY, 110 * KPH, 0.0, True)
    self.assertAlmostEqual(a, MOST, places=3)
