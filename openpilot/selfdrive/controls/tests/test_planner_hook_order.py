"""FORK(HONDA_ACCORD_9G_AU): the planner's hook order on this car, kept through sync1207 (PLAN S-A2, check RL3).

push20's red-light and queue-stop path runs through the fork's hooks in LongitudinalPlanner.update() in one order:
lead brake's projection before the plan's MPC solve (after set_cur_state, so its snapshot is the solve's warm start),
close follow's own MPC after it, then the MPC candidate, upstream's curve offset, the e2e candidate, e2e_stop (the red
light's stop flag), the cruise candidate, upstream's accel boost (only with ElesysAccelBoost set, D4) or else the
speed hold (speed_hold.py, 2027-01), close follow's lift, the min() of the three candidates, close follow's finish,
lead brake's comparison, the re-entry ramp, stop_gap and last the plan's shouldStop. TestHookOrderStatic reads it from
the source; TestHookOrderDriven records it from the real planner on this car with every hook built, and checks the
accel boost is never called with the param off and that upstream's curve offset is sunnypilot's NoCurveSpeed while
Smart Cruise Control vision is on (this car's setting).
"""
import ast
import inspect
import textwrap
from typing import Any, cast
from unittest import mock

from opendbc.car import structs
from opendbc.car.honda.values import CAR
from openpilot.cereal import custom, log, messaging
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import longitudinal_planner as lp
from openpilot.selfdrive.controls.lib.curve_speed import CurveSpeed
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib.longitudinal_planner import NoCurveSpeed

LongCtrlState = structs.CarControl.Actuators.LongControlState

# (label, the call in LongitudinalPlanner.update()), in the order push20 runs them
ORDER = [
  ('set_weights', 'self.mpc.set_weights'),
  ('set_cur_state', 'self.mpc.set_cur_state'),
  ('lead_brake.before_mpc', 'self.lead_brake.before_mpc'),
  ('mpc.update', 'self.mpc.update'),
  ('close_follow.update_mpc', 'self.close_follow.update_mpc'),
  ('mpc candidate', 'get_accel_from_plan'),
  ('curve_speed.update', 'self.curve_speed.update'),
  ('e2e_stop.update', 'self.e2e_stop.update'),
  ('cruise candidate', 'get_cruise_accel'),
  ('accel_boost.update', 'self.accel_boost.update'),
  ('speed_hold.update', 'self.speed_hold.update'),
  ('close_follow.update_lift', 'self.close_follow.update_lift'),
  ('min', 'min(candidates'),
  ('close_follow.finish', 'self.close_follow.finish'),
  ('lead_brake.after_plan', 'self.lead_brake.after_plan'),
  ('reentry_ramp.update', 'self.reentry_ramp.update'),
  ('stop_gap.update', 'self.stop_gap.update'),
  ('output_should_stop', 'any((should_stop'),
]


def _update_tree():
  return ast.parse(textwrap.dedent(inspect.getsource(lp.LongitudinalPlanner.update)))


def _calls(tree):
  """Every call in update() as (line, col, the called name, the node), in source order. min() and any() are named with
  their first argument ('min(candidates'), so the candidates' min() is told from update()'s other min() calls."""
  def name(n):
    f = ast.unparse(n.func)
    return f'{f}({ast.unparse(n.args[0])}'.split(' ')[0] if f in ('min', 'any') and n.args else f
  out = [(n.lineno, n.col_offset, name(n), n) for n in ast.walk(tree) if isinstance(n, ast.Call)]
  return sorted(out, key=lambda c: (c[0], c[1]))


def _guarded_by(tree, call, test_src):
  """Is `call` inside an `if <test_src>:` body?"""
  for node in ast.walk(tree):
    if isinstance(node, ast.If) and ast.unparse(node.test) == test_src:
      if any(n is call for stmt in node.body for n in ast.walk(stmt)):
        return True
  return False


class TestHookOrderStatic(OpenpilotTestCase):
  def test_the_hooks_run_in_push20s_order(self):
    calls = _calls(_update_tree())
    names = [c[2] for c in calls]
    pos = []
    for label, name in ORDER:
      self.assertTrue(name in names, label)
      pos.append(names.index(name))
    self.assertEqual(pos, sorted(pos), [label for _, (label, _) in sorted(zip(pos, ORDER, strict=True))])
    # set_cur_state (both of upstream's branches) before lead brake's snapshot of the warm start
    before_mpc = names.index('self.lead_brake.before_mpc')
    self.assertTrue(all(i < before_mpc for i, n in enumerate(names) if n == 'self.mpc.set_cur_state'))
    # one plan MPC solve, one e2e_stop, one boost call
    for name in ('self.mpc.update', 'self.e2e_stop.update', 'self.accel_boost.update', 'self.accel_boost.reset', 'self.speed_hold.update'):
      self.assertEqual(names.count(name), 1, name)

  def test_is_e2e_is_set_true_before_close_follow(self):
    tree = _update_tree()
    assigns = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and [ast.unparse(t) for t in n.targets] == ['is_e2e']]
    self.assertEqual(len(assigns), 1)
    self.assertEqual(ast.unparse(assigns[0].value), 'True')
    update_mpc = next(c for c in _calls(tree) if c[2] == 'self.close_follow.update_mpc')
    self.assertLess(assigns[0].lineno, update_mpc[0])
    self.assertNotIn('self.is_e2e', ast.unparse(tree))   # upstream removed it with chill mode and DEC

  def test_the_boost_is_only_reached_through_the_gate(self):
    tree = _update_tree()
    for name in ('self.accel_boost.update', 'self.accel_boost.reset'):
      call = next(c[3] for c in _calls(tree) if c[2] == name)
      self.assertTrue(_guarded_by(tree, call, 'not self.accel_boost_off'), name)

  def test_the_speed_hold_raises_the_e2e_candidate_only(self):
    # its answer goes nowhere but into the e2e candidate, so the MPC's and the cruise law's still bound the plan
    tree = _update_tree()
    call = next(c[3] for c in _calls(tree) if c[2] == 'self.speed_hold.update')
    self.assertTrue(_guarded_by(tree, call, 'self.speed_hold is not None'))
    assign = next(n for n in ast.walk(tree) if isinstance(n, ast.Assign) and n.value is call)
    self.assertEqual([ast.unparse(t) for t in assign.targets], ['output_a_target_e2e'])

  def test_the_plan_mpc_gets_the_cars_follow_time_and_every_should_stop_the_cars_stopping_speed(self):
    calls = _calls(_update_tree())
    mpc_update = next(c[3] for c in calls if c[2] == 'self.mpc.update')
    kw = {k.arg: ast.unparse(k.value) for k in mpc_update.keywords}
    self.assertEqual(kw.get('t_follow'), 'get_t_follow(personality, self.elesys_follow_time)')
    self.assertEqual(kw.get('personality'), 'personality')
    stops = [c[3] for c in calls if c[2] == 'should_stop']
    self.assertEqual(len(stops), 2)   # the MPC's and the cruise candidate's (the e2e one is the model's flag)
    for call in stops:
      self.assertEqual({k.arg: ast.unparse(k.value) for k in call.keywords}.get('v_ego_stopping'), 'self.v_ego_stopping')


class _SM(dict):
  def __init__(self, services):
    super().__init__(services)
    self.valid = dict.fromkeys(services, True)
    self.logMonoTime = dict.fromkeys(services, 0)
    self.updated = dict.fromkeys(services, True)
    self.recv_frame = dict.fromkeys(services, 1)

  def all_checks(self, service_list=None) -> bool:
    return True


def build_sm(engaged: bool, v_ego=10.0, lead_d=30.0) -> _SM:
  services = {}
  for service in ("vehicleParameters", "carStateSP", "liveMapDataSP", "gpsLocationExternal", "gpsLocation",
                  "selfdriveStateSP"):
    services[service] = getattr(messaging.new_message(service), service)
  rs = messaging.new_message('radarState')
  ld = rs.radarState.leadOne
  ld.present, ld.dRel, ld.vLead, ld.vLeadK, ld.vRel, ld.modelProb = True, lead_d, v_ego, v_ego, 0.0, 0.95
  ld.aLeadTau, ld.radar, ld.radarTrackId = 1.5, True, 7
  services['radarState'] = rs.radarState.as_reader()
  cs = messaging.new_message('carState')
  cs.carState.vEgo = v_ego
  cs.carState.vCruise = cs.carState.vCruiseCluster = 80.0
  services['carState'] = cs.carState.as_reader()
  ctl = messaging.new_message('controlsState')
  ctl.controlsState.longControlState = LongCtrlState.pid if engaged else LongCtrlState.off
  services['controlsState'] = ctl.controlsState.as_reader()
  ss = messaging.new_message('selfdriveState')
  ss.selfdriveState.enabled = engaged
  ss.selfdriveState.personality = log.LongitudinalPersonality.standard
  services['selfdriveState'] = ss.selfdriveState.as_reader()
  cc = messaging.new_message('carControl')
  cc.carControl.enabled = engaged
  cc.carControl.orientationNED = [0.0, 0.0, 0.0]
  services['carControl'] = cc.carControl.as_reader()
  m = messaging.new_message('modelV2')
  t = [float(x) for x in ModelConstants.T_IDXS]
  m.modelV2.position.t = t
  m.modelV2.position.x = [v_ego * x for x in t]
  m.modelV2.velocity.x = [v_ego] * len(t)
  m.modelV2.orientationRate.z = [0.0001] * len(t)   # nonzero: a straight path divides by zero in SCC vision
  m.modelV2.action.desiredAcceleration = 0.1
  for ml in m.modelV2.init('leadsV3', 3):
    ml.prob = 0.95
    ml.x = [lead_d + 1.52] * len(ModelConstants.LEAD_T_IDXS)
    ml.v = [v_ego] * len(ModelConstants.LEAD_T_IDXS)
    ml.a = [0.0] * len(ModelConstants.LEAD_T_IDXS)
  services['modelV2'] = m.modelV2.as_reader()
  return _SM(services)


def planner(scc_vision=True, boost=None):
  params = Params()
  params.put_bool("HondaDynamicTuningEnabled", True, block=True)   # e2e_stop and stop_gap (the soft stop's gate)
  params.put_bool("CloseFollow", True, block=True)
  params.put("LeadBrakeAssistMode", 2)                            # live, the default; the lead here does not brake
  params.put_bool("SmartCruiseControlVision", scc_vision, block=True)
  if boost is None:
    params.remove("ElesysAccelBoost")
  else:
    params.put_bool("ElesysAccelBoost", boost, block=True)
  CP = structs.CarParams()
  CP.brand, CP.carFingerprint, CP.openpilotLongitudinalControl = 'honda', CAR.HONDA_ACCORD_9G_AU, True
  CP.steerRatio, CP.wheelbase, CP.longitudinalActuatorDelay = 15.0, 2.7, 0.6
  return lp.LongitudinalPlanner(CP, custom.CarParamsSP.new_message().as_reader(), init_v=10.0)


class TestHookOrderDriven(OpenpilotTestCase):
  def _drive(self, pl, frames=20):
    """Each frame's hook calls, in the order they ran: one disengaged frame, then engaged ones."""
    rec: list[str] = []

    def spy(label, real):
      def f(*args, **kwargs):
        rec.append(label)
        return real(*args, **kwargs)
      return f

    def class_spy(label, real):
      def f(self_, *args, **kwargs):
        rec.append(label)
        return real(self_, *args, **kwargs)
      return f

    patches = [mock.patch.object(lp, 'get_accel_from_plan', spy('mpc candidate', lp.get_accel_from_plan)),
               mock.patch.object(lp, 'get_cruise_accel', spy('cruise candidate', lp.get_cruise_accel)),
               mock.patch.object(CurveSpeed, 'update', class_spy('curve_speed.update', CurveSpeed.update)),
               mock.patch.object(NoCurveSpeed, 'update', class_spy('curve_speed.update', NoCurveSpeed.update)),
               mock.patch.object(CurveSpeed, 'reset', class_spy('curve_speed.reset', CurveSpeed.reset)),
               mock.patch.object(NoCurveSpeed, 'reset', class_spy('curve_speed.reset', NoCurveSpeed.reset))]
    hooks = [(pl.mpc, 'set_weights'), (pl.mpc, 'set_cur_state'), (pl.mpc, 'update'), (pl.lead_brake, 'before_mpc'),
             (pl.lead_brake, 'after_plan'), (pl.close_follow, 'update_mpc'), (pl.close_follow, 'update_lift'),
             (pl.close_follow, 'finish'), (pl.e2e_stop, 'update'), (pl.reentry_ramp, 'update'), (pl.stop_gap, 'update'),
             (pl.accel_boost, 'update'), (pl.accel_boost, 'reset')]
    names = {id(pl.mpc): 'mpc', id(pl.lead_brake): 'lead_brake', id(pl.close_follow): 'close_follow',
             id(pl.e2e_stop): 'e2e_stop', id(pl.reentry_ramp): 'reentry_ramp', id(pl.stop_gap): 'stop_gap',
             id(pl.accel_boost): 'accel_boost'}
    if pl.speed_hold is not None:   # not built with the boost
      hooks.append((pl.speed_hold, 'update'))
      names[id(pl.speed_hold)] = 'speed_hold'
    for obj, attr in hooks:
      label = attr if obj is pl.mpc and attr in ('set_weights', 'set_cur_state') else f'{names[id(obj)]}.{attr}'
      patches.append(mock.patch.object(obj, attr, spy(label, getattr(obj, attr))))
    frames_rec = []
    for p in patches:
      p.start()
    try:
      for k in range(frames + 1):
        rec.clear()
        pl.update(cast(Any, build_sm(engaged=k > 0)))
        frames_rec.append(list(rec))
    finally:
      for p in reversed(patches):
        p.stop()
    return frames_rec

  def test_every_hook_is_built_on_this_car(self):
    pl = planner()
    for hook in ('lead_brake', 'close_follow', 'e2e_stop', 'reentry_ramp', 'stop_gap', 'speed_hold'):
      self.assertIsNotNone(getattr(pl, hook), hook)
    self.assertTrue(pl.accel_boost_off)

  def test_the_hooks_run_in_push20s_order_and_never_the_boost(self):
    pl = planner()
    want = [label for label, _ in ORDER if label not in ('min', 'output_should_stop', 'accel_boost.update')]
    frames = self._drive(pl)
    for k, got in enumerate(frames):
      self.assertNotIn('accel_boost.update', got)
      self.assertNotIn('accel_boost.reset', got)
      if k > 0:
        self.assertEqual(got, want)
    self.assertEqual(frames[0][:1], ['curve_speed.reset'])   # the disengaged frame resets the curve offset, not the boost

  def test_with_the_param_set_the_boost_runs_between_cruise_and_the_lift(self):
    pl = planner(boost=True)
    frames = self._drive(pl, 5)
    want = [label for label, _ in ORDER if label not in ('min', 'output_should_stop', 'speed_hold.update')]
    self.assertEqual(frames[-1], want)
    self.assertTrue('accel_boost.reset' in frames[0])

  def test_no_curve_offset_while_scc_vision_is_on(self):
    # RL3: with SmartCruiseControlVision on (this car), upstream's e2e curve offset is sunnypilot's NoCurveSpeed: the e2e
    # candidate is the model's desiredAcceleration exactly on a curve too
    pl = planner(scc_vision=True)
    pl.update(cast(Any, build_sm(engaged=True)))
    self.assertIsInstance(pl.curve_speed, NoCurveSpeed)
    pl = planner(scc_vision=False)
    pl.update(cast(Any, build_sm(engaged=True)))
    self.assertIsInstance(pl.curve_speed, CurveSpeed)
