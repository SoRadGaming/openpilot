"""
FORK(HONDA_ACCORD_9G_AU) sync1223: the Elesys Accord engages at max(current speed, 105 km/h), as push20 did
(initial_cruise.py). The steps run in card's order: setup_interfaces, then the read, then VCruiseHelper.
"""
from pathlib import Path
from types import SimpleNamespace

from opendbc.car.car_helpers import interfaces
from opendbc.car.honda.values import CAR as HONDA
from opendbc.car.toyota.values import CAR as TOYOTA
from openpilot.common.constants import CV
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.car.cruise import VCruiseHelper
from openpilot.sunnypilot.selfdrive.car import interfaces as sunnypilot_interfaces
from openpilot.sunnypilot.selfdrive.car.initial_cruise import KEPT_PARAM, SPEED_PARAM, keep_initial_cruise

ELESYS = HONDA.HONDA_ACCORD_9G_AU


def set_speed(car_name, params: Params, v_kph: float) -> float:
  """One ignition and one SET at v_kph: the set speed openpilot engages with."""
  CarInterface = interfaces[car_name]
  CP = CarInterface.get_non_essential_params(car_name)
  CP_SP = CarInterface.get_non_essential_params_sp(CP, car_name)
  CI = CarInterface(CP, CP_SP)
  sunnypilot_interfaces.setup_interfaces(CI, params)
  initial = params.get(SPEED_PARAM, return_default=True)   # card.py
  CI.CP.pcmCruise = False
  helper = VCruiseHelper(CI.CP, CI.CP_SP)
  helper.initialize_v_cruise(SimpleNamespace(vEgo=v_kph * CV.KPH_TO_MS, buttonEvents=[]), initial)
  return helper.v_cruise_kph


class TestKeepInitialCruise(OpenpilotTestCase):
  def setup_method(self):
    self.params = Params()
    for key in (SPEED_PARAM, KEPT_PARAM):
      self.params.remove(key)

  def test_engages_as_push20_did(self):
    for v_kph in (12, 60, 104):
      assert set_speed(ELESYS, self.params, v_kph) == 105
    assert set_speed(ELESYS, self.params, 110) == 110
    assert self.params.get_bool(KEPT_PARAM)

  def test_with_the_default_already_written_by_manager_init(self):
    self.params.put(SPEED_PARAM, self.params.get_default_value(SPEED_PARAM), block=True)
    assert set_speed(ELESYS, self.params, 60) == 105

  def test_a_speed_picked_before_the_first_drive_is_kept(self):
    self.params.put(SPEED_PARAM, 60, block=True)
    assert set_speed(ELESYS, self.params, 30) == 60
    assert self.params.get_bool(KEPT_PARAM)

  def test_once_per_device_then_the_drivers_choice_sticks(self):
    assert set_speed(ELESYS, self.params, 60) == 105
    self.params.put(SPEED_PARAM, 40, block=True)   # upstream's default, picked on purpose
    assert set_speed(ELESYS, self.params, 60) == 60
    assert self.params.get(SPEED_PARAM) == 40

  def test_every_other_car_is_upstreams(self):
    for car_name in (HONDA.HONDA_CIVIC_2022, TOYOTA.TOYOTA_RAV4_TSS2):
      with self.subTest(car=car_name):
        assert set_speed(car_name, self.params, 60) == 60
        assert self.params.get(SPEED_PARAM) is None and not self.params.get_bool(KEPT_PARAM)

  def test_a_failure_never_stops_card(self):
    class Broken:
      def get_bool(self, key):
        raise RuntimeError("params unavailable")
    CP = interfaces[ELESYS].get_non_essential_params(ELESYS)
    assert keep_initial_cruise(CP, Broken()) is False  # ty: ignore[invalid-argument-type]

  def test_wired_ahead_of_cards_read(self):
    root = Path(__file__).resolve().parents[5]
    card = (root / "openpilot/selfdrive/car/card.py").read_text(encoding="utf-8")
    assert card.index("sunnypilot_interfaces.setup_interfaces(self.CI, self.params)") < \
      card.index('self.params.get("InitialCruiseSpeedKph"')
