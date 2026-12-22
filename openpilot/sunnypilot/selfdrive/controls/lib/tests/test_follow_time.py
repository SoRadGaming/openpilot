"""FORK(HONDA_ACCORD_9G_AU): the follow time by personality on the Elesys Accord (sync1207 decision D5).

Upstream sunnypilot 4dcf9b00f brought relaxed down to standard's 1.45 s (long_mpc.get_T_FOLLOW). push20 drove relaxed at
1.75 s, so on HONDA_ELESYS follow_time.get_t_follow() keeps it: relaxed / standard / aggressive = 1.75 / 1.45 / 1.25.
Every other car is upstream's. The plan's own MPC gets it through LongitudinalMpc.update(t_follow=), and close follow and
lead brake assist (both HONDA_ELESYS only) use the same table.
"""
from typing import Any, cast
from unittest import mock

from opendbc.car import structs
from opendbc.car.honda.values import CAR, HONDA_ELESYS
from openpilot.cereal import custom, log
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import longitudinal_planner as lp
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import get_T_FOLLOW
from openpilot.sunnypilot.selfdrive.controls.lib import close_follow as cf
from openpilot.sunnypilot.selfdrive.controls.lib import follow_time as ft
from openpilot.sunnypilot.selfdrive.controls.lib import lead_brake_assist as lba

Personality = log.LongitudinalPersonality
PERSONALITIES = (Personality.relaxed, Personality.standard, Personality.aggressive)


def car_params(fingerprint):
  CP = structs.CarParams()
  CP.brand, CP.carFingerprint, CP.openpilotLongitudinalControl = 'honda', fingerprint, True
  CP.steerRatio, CP.wheelbase, CP.longitudinalActuatorDelay = 15.0, 2.7, 0.6
  return CP


class TestFollowTime(OpenpilotTestCase):
  def test_this_car(self):
    self.assertTrue(CAR.HONDA_ACCORD_9G_AU in HONDA_ELESYS)
    self.assertTrue(ft.elesys_follow_time(car_params(CAR.HONDA_ACCORD_9G_AU)))
    want = {Personality.relaxed: 1.75, Personality.standard: 1.45, Personality.aggressive: 1.25}
    for p in PERSONALITIES:
      self.assertEqual(ft.get_t_follow(p, elesys=True), want[p])

  def test_every_other_car_is_upstream(self):
    for fingerprint in (CAR.HONDA_CIVIC, CAR.HONDA_ACCORD, CAR.HONDA_CRV_5G):
      self.assertFalse(ft.elesys_follow_time(car_params(fingerprint)))
    self.assertFalse(ft.elesys_follow_time(None))
    for p in PERSONALITIES:
      self.assertEqual(ft.get_t_follow(p), get_T_FOLLOW(p))
      self.assertEqual(ft.get_t_follow(p, elesys=False), get_T_FOLLOW(p))
    # upstream's own table, as the sync took it (relaxed = standard)
    self.assertEqual([get_T_FOLLOW(p) for p in PERSONALITIES], [1.45, 1.45, 1.25])

  def test_only_relaxed_differs(self):
    for p in PERSONALITIES:
      self.assertEqual(ft.get_t_follow(p, elesys=True) != get_T_FOLLOW(p), p == Personality.relaxed)

  def test_close_follow_and_lead_brake_use_it(self):
    for p in PERSONALITIES:
      self.assertEqual(cf.personality_t_follow(p), ft.get_t_follow(p, elesys=True))
    self.assertIs(lba.get_t_follow, ft.get_t_follow)


class TestPlannerFollowTime(OpenpilotTestCase):
  def _t_follow(self, fingerprint, personality):
    """The t_follow the planner hands its MPC, read off LongitudinalMpc.update."""
    from openpilot.selfdrive.controls.tests.test_accel_boost import build_sm
    pl = lp.LongitudinalPlanner(car_params(fingerprint), custom.CarParamsSP.new_message().as_reader(), init_v=15.0)
    seen = []
    real = pl.mpc.update

    def spy(*args, **kwargs):
      seen.append(kwargs.get('t_follow'))
      return real(*args, **kwargs)
    with mock.patch.object(pl.mpc, 'update', spy):
      pl.update(cast(Any, build_sm(personality=personality)))
    self.assertEqual(len(seen), 1)
    return seen[0]

  def test_the_plans_mpc_gets_it(self):
    for p in PERSONALITIES:
      with self.subTest(personality=p):
        self.assertEqual(self._t_follow(CAR.HONDA_ACCORD_9G_AU, p), ft.get_t_follow(p, elesys=True))
        self.assertEqual(self._t_follow(CAR.HONDA_CIVIC, p), get_T_FOLLOW(p))
