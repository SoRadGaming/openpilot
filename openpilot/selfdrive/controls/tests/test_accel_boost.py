"""FORK(HONDA_ACCORD_9G_AU): upstream's personality accel boost, gated off on the Elesys Accord (sync1207 decision D4).

Retired here in sync1207: the tests of the gas override boost (commaai/openpilot#39015), which the fork had ported
ahead of the sync (13 tests, against #39015 as merged). Upstream removed that boost (#39306, "Remove gas boost") and
added an always-on boost by personality instead (#39248/#39440, accel_boost.py): +0.15 / +0.30 m/s^2 on standard /
aggressive plus 10 / 20 % of the model's positive accel, gated on the plan's 10 s average speed running ahead of vEgo
and zero while a curve offset is active. A positive bias on the e2e candidate is the "less brake, stops later"
direction the red-light work is still on, so on HONDA_ELESYS it is off unless the ElesysAccelBoost param is set
(params_keys.h, PERSISTENT | BACKUP, BOOL, default "0"), read once when the planner starts
(longitudinal_planner.elesys_accel_boost_off). While it is off the planner calls neither AccelBoost.update() nor
reset(), and the e2e candidate is the model's desiredAcceleration plus the curve offset, as push20's was without a gas
press. Every other car runs upstream's boost on every plan.
"""
from typing import Any, cast
from unittest import mock

from opendbc.car import structs
from opendbc.car.honda.values import CAR
from openpilot.cereal import custom, log, messaging
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import longitudinal_planner as lp
from openpilot.selfdrive.controls.lib.accel_boost import AccelBoost
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib.close_follow import CloseFollow

THIS_CAR, OTHER_CAR = CAR.HONDA_ACCORD_9G_AU, CAR.HONDA_CIVIC
PARAM = "ElesysAccelBoost"
V_EGO = 15.0
LongCtrlState = structs.CarControl.Actuators.LongControlState


class _SM(dict):
  def __init__(self, services):
    super().__init__(services)
    self.valid = dict.fromkeys(services, True)
    self.logMonoTime = dict.fromkeys(services, 0)
    self.updated = dict.fromkeys(services, True)
    self.recv_frame = dict.fromkeys(services, 1)

  def all_checks(self, service_list=None) -> bool:
    return True


def build_sm(e2e: float = 0.4, engaged: bool = True, personality=log.LongitudinalPersonality.aggressive) -> _SM:
  """Engaged at 15 m/s, set at 100 km/h, no lead; the model asking for e2e and its plan clear ahead (its 10 s average
  speed 3 m/s over vEgo): upstream's boost would be at full gate here on standard and aggressive."""
  services = {}
  for service in ("vehicleParameters", "carStateSP", "liveMapDataSP", "gpsLocationExternal", "gpsLocation",
                  "selfdriveStateSP"):
    services[service] = getattr(messaging.new_message(service), service)
  services['radarState'] = messaging.new_message('radarState').radarState.as_reader()
  cs = messaging.new_message('carState')
  cs.carState.vEgo = V_EGO
  cs.carState.vCruise = cs.carState.vCruiseCluster = 100.0
  services['carState'] = cs.carState.as_reader()
  ctl = messaging.new_message('controlsState')
  ctl.controlsState.longControlState = LongCtrlState.pid if engaged else LongCtrlState.off
  services['controlsState'] = ctl.controlsState.as_reader()
  ss = messaging.new_message('selfdriveState')
  ss.selfdriveState.enabled = engaged
  ss.selfdriveState.personality = personality
  services['selfdriveState'] = ss.selfdriveState.as_reader()
  cc = messaging.new_message('carControl')
  cc.carControl.enabled = engaged
  services['carControl'] = cc.carControl.as_reader()
  m = messaging.new_message('modelV2')
  t = [float(x) for x in ModelConstants.T_IDXS]
  m.modelV2.position.t = t
  m.modelV2.position.x = [(V_EGO + 3.0) * x for x in t]
  m.modelV2.velocity.x = [V_EGO + 3.0] * len(t)
  m.modelV2.orientationRate.z = [0.0001] * len(t)   # nonzero: a straight path divides by zero in SCC vision
  m.modelV2.action.desiredAcceleration = e2e
  for ml in m.modelV2.init('leadsV3', 3):
    ml.a = [0.0] * len(ModelConstants.LEAD_T_IDXS)
  services['modelV2'] = m.modelV2.as_reader()
  return _SM(services)


def car_params(fingerprint=THIS_CAR):
  CP = structs.CarParams()
  CP.brand, CP.carFingerprint, CP.openpilotLongitudinalControl = 'honda', fingerprint, True
  CP.steerRatio, CP.wheelbase, CP.longitudinalActuatorDelay = 15.0, 2.7, 0.6
  return CP


def planner(fingerprint=THIS_CAR, boost=None):
  """The real planner. boost: ElesysAccelBoost (None: the key removed, as on a device that never wrote it)."""
  params = Params()
  if boost is None:
    params.remove(PARAM)
  else:
    params.put_bool(PARAM, boost, block=True)
  return lp.LongitudinalPlanner(car_params(fingerprint), custom.CarParamsSP.new_message().as_reader(), init_v=V_EGO)


class _Counted:
  """AccelBoost's two methods, counted (and passed through to the real ones)."""
  def __init__(self, boost: AccelBoost):
    self.calls: list[str] = []
    self._update, self._reset = boost.update, boost.reset
    boost.update, boost.reset = self.update, self.reset

  def update(self, *args, **kwargs):
    self.calls.append('update')
    return self._update(*args, **kwargs)

  def reset(self):
    self.calls.append('reset')
    return self._reset()


def drive(pl, frames=60, **kw) -> list[float]:
  """A disengaged frame (the planner's reset), then `frames` engaged ones: the plan's aTarget on each."""
  out = []
  for k in range(frames + 1):
    pl.update(cast(Any, build_sm(engaged=k > 0, **kw)))
    out.append(float(pl.output_a_target))
  return out


class TestElesysAccelBoostGate(OpenpilotTestCase):
  def tearDown(self):
    Params().remove(PARAM)

  def test_the_param(self):
    # the key is registered, a BOOL defaulting to off
    params = Params()
    self.assertTrue(PARAM in [k.decode() if isinstance(k, bytes) else k for k in params.all_keys()])
    params.remove(PARAM)
    self.assertFalse(params.get_bool(PARAM))

  def test_off_on_this_car_unless_the_param_is_set(self):
    for boost, off in ((None, True), (False, True), (True, False)):
      with self.subTest(boost=boost):
        self.assertEqual(planner(THIS_CAR, boost).accel_boost_off, off)

  def test_every_other_car_runs_it(self):
    for boost in (None, False, True):
      with self.subTest(boost=boost):
        self.assertFalse(planner(OTHER_CAR, boost).accel_boost_off)

  def test_read_once_at_planner_start(self):
    pl = planner(THIS_CAR, None)
    Params().put_bool(PARAM, True, block=True)
    drive(pl, 5)
    self.assertTrue(pl.accel_boost_off)

  def test_neither_update_nor_reset_runs_on_this_car_by_default(self):
    # RL3: accel_boost.update is never called on HONDA_ELESYS with the param off - nor reset, at the disengaged frame
    for personality in log.LongitudinalPersonality.schema.enumerants.values():
      with self.subTest(personality=personality):
        pl = planner(THIS_CAR, None)
        counted = _Counted(pl.accel_boost)
        drive(pl, 40, personality=personality)
        self.assertEqual(counted.calls, [])

  def test_upstreams_calls_with_the_param_set_and_on_every_other_car(self):
    for fingerprint, boost in ((THIS_CAR, True), (OTHER_CAR, None)):
      with self.subTest(fingerprint=fingerprint, boost=boost):
        pl = planner(fingerprint, boost)
        counted = _Counted(pl.accel_boost)
        drive(pl, 40)
        self.assertEqual(counted.calls, ['reset'] + ['update'] * 41)   # reset at the disengaged frame; update every plan

  def test_the_e2e_candidate_is_the_models_accel_on_this_car_by_default(self):
    # The e2e candidate as close follow's lift receives it (right after where the boost would have run): the model's
    # desiredAcceleration exactly (the curve offset is 0 on this straight plan), on every personality, where upstream's
    # boost would have added up to +0.38 m/s^2 here
    seen: list[float] = []
    real = CloseFollow.update_lift

    def spy(cf, sm, a_model, *args, **kwargs):
      seen.append(a_model)
      return real(cf, sm, a_model, *args, **kwargs)
    for personality in log.LongitudinalPersonality.schema.enumerants.values():
      seen.clear()
      with self.subTest(personality=personality), mock.patch.object(CloseFollow, 'update_lift', spy):
        pl = planner(THIS_CAR, None)
        self.assertIsNotNone(pl.close_follow)
        drive(pl, 40, e2e=0.4, personality=personality)
        self.assertEqual(len(seen), 41)
        self.assertTrue(all(abs(a - 0.4) < 1e-6 for a in seen), seen)   # 0.4 as the float32 it was logged as

  def test_the_plan_is_the_plan_without_any_boost(self):
    # on this car by default, the plan frame for frame equals a planner whose boost hands the model's accel back
    # untouched; with the param set the same drive plans higher (the boost is what the gate keeps out)
    gated = drive(planner(THIS_CAR, None), 60)
    plain = planner(THIS_CAR, True)
    plain.accel_boost.update = lambda sm, a_e2e, curve_offset: a_e2e
    plain.accel_boost.reset = lambda: None
    self.assertEqual(gated, drive(plain, 60))
    boosted = drive(planner(THIS_CAR, True), 60)
    self.assertGreater(max(b - g for b, g in zip(boosted, gated, strict=True)), 0.1)
