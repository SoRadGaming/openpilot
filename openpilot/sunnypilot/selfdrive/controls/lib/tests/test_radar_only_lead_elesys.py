"""FORK(HONDA_ACCORD_9G_AU): the longitudinal MPC follows radarState's leads alone on this car.

Upstream's MPC (#39445/#39525) mixes the model's predicted lead accel (modelV2.leadsV3) into the radar's lead whenever
radard paired the two (modelProb over 0.5). On HONDA_ELESYS the planner gives it no model leads (mpc_radar_only), which is
the MPC of before sync1207; the owner chose that for the first release on openpilot 1.0. These drive the real planner
behind one lead with four very different predictions for it: on this car nothing the MPC makes may move, on another car,
and on this one with the condition off, the plan must - so the scenes do test it. If the owner takes upstream's fusion,
this file goes with the condition.

Not covered, because it is not the MPC: the fork's own hooks read the camera's lead as evidence, as before sync1207 (the
lead brake's raw decel, stop_gap's confirmation, close follow's inhibits), and radard picks the lead with it.
"""
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import numpy as np

from opendbc.car.honda.values import HONDA_ELESYS
from openpilot.cereal import messaging
from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls import radard
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib import long_mpc
from openpilot.selfdrive.controls.tests.test_accel_boost import OTHER_CAR, PARAM, THIS_CAR, V_EGO, build_sm, car_params, planner
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib import close_follow as cf
from openpilot.sunnypilot.selfdrive.controls.lib import elesys_radar_guard as guard
from openpilot.sunnypilot.selfdrive.controls.lib import held_lead
from openpilot.sunnypilot.selfdrive.controls.lib import lead_brake_assist as lba
from openpilot.sunnypilot.selfdrive.controls.lib.tests import test_lead_brake_close_follow as lbcf

FRAMES = 30
LEAD_T = np.array(ModelConstants.LEAD_T_IDXS)
# what the model predicts for its leads: (prob, accel over LEAD_T_IDXS)
PREDICTIONS = {
  'steady': (0.99, np.zeros(len(LEAD_T))),
  'braking hard': (0.99, np.full(len(LEAD_T), -6.0)),
  'braking later': (0.99, np.linspace(0.0, -6.0, len(LEAD_T))),
  'pulling away': (0.99, np.full(len(LEAD_T), 2.0)),
}


def lead_dict(d_rel, v_lead, a_lead=0.0, tau=1.5, prob=0.95, radar=True, track=7):
  return {'present': True, 'dRel': float(d_rel), 'yRel': 0.0, 'vRel': float(v_lead - V_EGO), 'vLead': float(v_lead),
          'vLeadK': float(v_lead), 'aLeadK': float(a_lead), 'aLeadTau': float(tau), 'modelProb': float(prob), 'radar': radar,
          'radarTrackId': track if radar else -1}


def scene(lead_one, prediction, lead_two=None, engaged=True):
  """test_accel_boost's frame (15 m/s, set at 100 km/h) behind radarState's lead(s), the model predicting `prediction` for
  each. The model itself asks for 2.0 m/s^2, so behind the lead the MPC's candidate is the plan."""
  sm = build_sm(e2e=2.0, engaged=engaged)
  rs = messaging.new_message('radarState').radarState
  rs.leadOne = lead_one
  if lead_two is not None:
    rs.leadTwo = lead_two
  sm['radarState'] = rs.as_reader()
  prob, a = PREDICTIONS[prediction]
  model = sm['modelV2'].as_builder()
  for ml, ld in zip(model.leadsV3, (lead_one, lead_two or lead_one, lead_one), strict=True):
    v = np.maximum(ld['vLead'] + a * LEAD_T, 0.0)
    ml.prob = prob
    ml.x = [float(x) for x in ld['dRel'] + radard.RADAR_TO_CAMERA + v * LEAD_T]
    ml.v = [float(x) for x in v]
    ml.a = [float(x) for x in a]
  sm['modelV2'] = model.as_reader()
  return sm


def moving(d0, v_lead, **kw):
  """FRAMES of a lead at v_lead while the car holds V_EGO (open loop)."""
  return [lead_dict(d0 + (v_lead - V_EGO) * DT_MDL * k, v_lead, **kw) for k in range(FRAMES)]


def drive(pl, prediction, leads, leads_two=None):
  """A disengaged frame (the planner's reset), then one per lead. Per frame, all of it exact: the lead trajectories the
  MPC solved for, what it made of them, and the plan."""
  trajectories: list = []
  real = pl.mpc.process_lead

  def process_lead(*args):
    xv = real(*args)
    trajectories.append(xv.tolist())
    return xv
  out = []
  with mock.patch.object(pl.mpc, 'process_lead', process_lead):
    for k in range(-1, len(leads)):
      trajectories.clear()
      two = leads_two[max(k, 0)] if leads_two is not None else None
      pl.update(cast(Any, scene(leads[max(k, 0)], prediction, two, engaged=k >= 0)))
      out.append(SimpleNamespace(leads=list(trajectories), obstacle=pl.mpc.params[:, 2].tolist(), x_sol=pl.mpc.x_sol.tolist(),
                                 crash_cnt=pl.mpc.crash_cnt, fcw=bool(pl.fcw), source=pl.mpc.source,
                                 v=pl.v_desired_trajectory.tolist(), a=pl.a_desired_trajectory.tolist(),
                                 a_target=float(pl.output_a_target), should_stop=bool(pl.output_should_stop)))
  return out[1:]


def fused_planner():
  """This car with the condition off."""
  pl = planner(THIS_CAR)
  assert pl.mpc_radar_only
  pl.mpc_radar_only = False
  return pl


def radar_lead_xv(ld):
  """push20's process_lead() for a lead far enough ahead not to be clipped: radarState's accel, decaying with its tau."""
  d_rel, v_lead, a_lead, tau = (float(np.float32(ld[k])) for k in ('dRel', 'vLead', 'aLeadK', 'aLeadTau'))   # as in the message
  v = np.clip(v_lead + np.cumsum(long_mpc.T_DIFFS * a_lead * np.exp(-tau * (long_mpc.T_IDXS ** 2) / 2.)), 0.0, 1e8)
  return np.column_stack((d_rel + np.cumsum(long_mpc.T_DIFFS * v), v))


# radarState's lead(s) per frame: (leadOne, leadTwo)
SCENES: dict[str, tuple] = {
  'a radar lead slower than us': (moving(35.0, 12.0, a_lead=-0.5), None),
  'a radar lead braking': (moving(45.0, 12.0, a_lead=-2.0, tau=0.5), None),
  'two radar leads': (moving(35.0, 12.0), moving(38.0, 9.0, track=8)),
  "the camera's own lead": (moving(35.0, 12.0, a_lead=-0.5, tau=0.3, radar=False), None),
}


class TestRadarOnlyLead(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    params = Params()
    params.put("LeadBrakeAssistMode", lba.MODE_LIVE, block=True)     # the default; no radar speed falls in these scenes
    params.put_bool("CloseFollow", True, block=True)                 # the default: in shadow outside the dash's 1-bar mode

  def tearDown(self):
    for key in (PARAM, "LeadBrakeAssistMode", "CloseFollow"):
      Params().remove(key)
    super().tearDown()

  def assert_the_model_moves_nothing(self, name, leads, leads_two=None):
    want = drive(planner(THIS_CAR), 'steady', leads, leads_two)
    # the MPC is the plan here: nothing else could hide a change in it
    self.assertTrue(all(f.source in long_mpc.MPC_SOURCES for f in want), (name, [f.source for f in want]))
    for prediction in PREDICTIONS:
      got = drive(planner(THIS_CAR), prediction, leads, leads_two)
      for k, (g, w) in enumerate(zip(got, want, strict=True)):
        self.assertEqual(vars(g), vars(w), (name, prediction, k))
    return want

  def spread(self, make, leads, leads_two=None):
    """How far apart the predictions put the plan's aTarget, and the MPC's lead obstacle, at most on one frame."""
    runs = [drive(make(), prediction, leads, leads_two) for prediction in PREDICTIONS]
    a = np.array([[f.a_target for f in run] for run in runs])
    obstacle = np.array([[f.obstacle for f in run] for run in runs])
    return float(np.ptp(a, axis=0).max()), float(np.ptp(obstacle, axis=0).max())

  def test_the_gate(self):
    self.assertTrue(THIS_CAR in HONDA_ELESYS and OTHER_CAR not in HONDA_ELESYS)
    self.assertTrue(planner(THIS_CAR).mpc_radar_only)
    self.assertFalse(planner(OTHER_CAR).mpc_radar_only)

  def test_this_cars_plan_does_not_depend_on_the_models_leads(self):
    for name, (one, two) in SCENES.items():
      for frame, ld_one, ld_two in zip(self.assert_the_model_moves_nothing(name, one, two), one, two or one, strict=True):
        # and what it does follow is radarState's lead, by push20's formula
        self.assertEqual(len(frame.leads), 2)
        np.testing.assert_array_equal(frame.leads[0], radar_lead_xv(ld_one), name)
        if two is not None:
          np.testing.assert_array_equal(frame.leads[1], radar_lead_xv(ld_two), name)

  def test_another_cars_plan_does(self):
    for name, (one, two) in SCENES.items():
      a, obstacle = self.spread(lambda: planner(OTHER_CAR), one, two)
      self.assertGreater(a, 0.2, name)
      self.assertGreater(obstacle, 5.0, name)

  def test_so_would_this_cars_without_the_condition(self):
    for name, (one, two) in SCENES.items():
      a, obstacle = self.spread(fused_planner, one, two)
      self.assertGreater(a, 0.2, name)
      self.assertGreater(obstacle, 5.0, name)

  def test_the_long_range_stopped_car(self):
    # elesys_radar_guard.long_range_track(): the camera's lead reads as moving, radard takes the stopped car on the radar at
    # its range and publishes it with the camera's prob (0.9 at least). Fused, the camera's prediction would drive it away
    stopped = radard.Track(272, 0.0, radard.KalmanParams(DT_MDL))
    g = guard.ElesysRadarGuard()
    leads = []
    for k in range(FRAMES + guard.LR_FRAMES - 1):
      d = 70.0 - V_EGO * DT_MDL * k
      stopped.update(d, 0.0, -V_EGO, 0.0)
      cam = SimpleNamespace(x=[max(d, guard.LR_D_MIN) + radard.RADAR_TO_CAMERA], xStd=[59874.0], y=[0.0], yStd=[0.5], v=[12.0],
                            vStd=[8000.0], a=[0.0], prob=0.95)
      leads.append(radard.get_lead(V_EGO, True, {272: stopped}, cast(Any, cam), V_EGO, cam.prob, cast(Any, car_params(THIS_CAR)),
                                   cast(Any, SimpleNamespace(flags=0)), clutter_guard=g, long_range=True))
    leads = leads[guard.LR_FRAMES - 1:]
    self.assertEqual(len(leads), FRAMES)
    for ld in leads:
      self.assertEqual((ld['radarTrackId'], ld['vLead']), (272, 0.0))
      self.assertGreaterEqual(ld['modelProb'], guard.LR_PROB)
    want = self.assert_the_model_moves_nothing('the long-range stopped car', leads)
    self.assertLess(want[-1].a_target, -1.0)   # it brakes for the stopped car
    self.assertGreater(self.spread(fused_planner, leads)[0], 0.2)

  def test_a_held_lead(self):
    # radard's guard holds a track it refused: a made-up lead at the car's speed with modelProb 0 (hold_lead()), so
    # upstream's MPC would not fuse it either; test_elesys_radar_guard pins that side
    held = guard.hold_lead(lead_dict(9.0, 0.0, prob=0.97), V_EGO)
    self.assertTrue(held_lead.is_held(held))
    self.assertEqual(held['modelProb'], 0.0)
    want = self.assert_the_model_moves_nothing('a held lead', [held] * FRAMES)
    np.testing.assert_array_equal(want[-1].leads[0], radar_lead_xv(held))

  def test_every_mpc_of_the_plan_solves_radar_only(self):
    # the plan's own, close follow's (live, in the dash's 1-bar mode) and the lead brake's comparison: behind a lead that
    # brakes hard at 16 km/h all three run
    real = long_mpc.LongitudinalMpc.update
    for radar_only in (True, False):
      pl = lbcf.planner(lba.MODE_SHADOW, cf.MODE_LIVE)
      self.assertTrue(pl.mpc_radar_only)
      pl.mpc_radar_only = radar_only
      solves: dict[int, set] = {}

      def update(self_, model, *args, solves=solves, **kwargs):
        solves.setdefault(id(self_), set()).add(model is None)
        return real(self_, model, *args, **kwargs)
      with mock.patch.object(long_mpc.LongitudinalMpc, 'update', update):
        lbcf.drive(pl)
      mpcs = {id(m): {radar_only} for m in (pl.mpc, pl.close_follow.mpc, pl.lead_brake._mpc2)}
      self.assertEqual(len(mpcs), 3)
      self.assertEqual(solves, mpcs)
