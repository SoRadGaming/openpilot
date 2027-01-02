"""FORK(LEAD-BRAKE) + FORK(HONDA_ACCORD_9G_AU), the merge guard: the lead brake assist live and the second version of the
speed hold (speed_hold.py) in one planner.

The hold raises the model's request, the assist lowers the MPC's view of the car ahead, and the plan is the lowest of the
candidates. These pin how the two meet, behind a car 50 m ahead at our speed that brakes hard at -4 m/s^2 while the hold is
still pulling up to the set speed:
  * the assist's comparison is made with the candidate the plan has, the model's request WITH the lift, and is never skipped;
  * the hold reads radarState and not the projection, so it does the same with the assist live, in shadow and off. It has let
    go before the projection acts: it is out at radard's aLeadK -0.8, and the raw decel needs -1.0;
  * shadow is still the plan without the assist, bit for bit, and live brakes sooner with the hold on as well.
"""
from typing import Any, cast

from opendbc.car.interfaces import ACCEL_MIN
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib import lead_brake_assist as lba
from openpilot.sunnypilot.selfdrive.controls.lib.tests import test_lead_brake_assist as tl

WISH = -0.025   # m/s^2: what the model asks for on a free road
BRAKE_AT = 60   # the frame (3 s) at which the car ahead brakes


def drive(mode):
  """Each plan: (the plan, the hold's lift, its answer, the candidates handed to the assist, the projection is active, the
  comparison was made)."""
  pl = tl.planner(mode)
  hold, seen, rec = pl.speed_hold, [], {}
  hold_update = hold.update

  def update(*a, **k):
    rec['e2e'] = hold_update(*a, **k)
    return rec['e2e']
  hold.update = update
  lb = pl.lead_brake
  if lb is not None:
    after_plan = lb.after_plan

    def spy(a_plan, a_candidates, *a, **k):
      rec['candidates'] = list(a_candidates)
      return after_plan(a_plan, a_candidates, *a, **k)
    lb.after_plan = spy
  for f in tl.braking(n=BRAKE_AT + 60, brake_at=BRAKE_AT, a_brake=-4.0, d0=50.0):
    sm = tl.build_sm(f, e2e=WISH)
    md = sm['modelV2'].as_builder()   # a path that keeps its speed: nothing the hold would ease off for
    md.position.x = [tl.V0 * float(t) for t in ModelConstants.T_IDXS]
    sm['modelV2'] = md.as_reader()
    cs = sm['carState'].as_builder()
    cs.vCruise = cs.vCruiseCluster = tl.V0 * 3.6 + 8.0
    sm['carState'] = cs.as_reader()
    pl.update(cast(Any, sm))
    seen.append((float(pl.output_a_target), hold.lift, rec['e2e'], rec.get('candidates'),
                 lb is not None and lb.proj.active, lb is not None and lb.compared and not lb.skipped))
  return seen


class TestLeadBrakeWithSpeedHold(OpenpilotTestCase):
  def test_the_comparison_has_the_lifted_candidate_and_the_hold_is_out_when_the_projection_acts(self):
    seen = drive(lba.MODE_LIVE)
    self.assertGreater(seen[BRAKE_AT - 1][1], 0.1, "the hold was pulling when the car ahead began to brake")
    for _, lift, e2e, candidates, _, _ in seen:
      self.assertEqual(candidates[-1], e2e)
      self.assertAlmostEqual(e2e, WISH + lift, places=6)
    act = [s for s in seen if s[4]]
    self.assertTrue(act, "the projection fired")
    for a, lift, _, candidates, _, compared in act:
      self.assertTrue(compared)
      self.assertEqual(lift, 0.0)
      self.assertLessEqual(a, max(candidates[0], ACCEL_MIN) + 1e-6)   # never above what the MPC asks for behind the projected car

  def test_shadow_is_the_plan_without_it_and_live_brakes_sooner_with_the_hold_on(self):
    off, shadow, live = (drive(m) for m in (lba.MODE_OFF, lba.MODE_SHADOW, lba.MODE_LIVE))
    self.assertEqual([s[:3] for s in shadow], [s[:3] for s in off], "bit for bit")
    self.assertTrue(any(s[4] for s in shadow))
    self.assertEqual([s[1] for s in live], [s[1] for s in off], "the hold does the same with the assist live")
    first = [next(k for k, s in enumerate(x) if s[0] < -1.0) for x in (live, off)]
    self.assertLess(*first)
