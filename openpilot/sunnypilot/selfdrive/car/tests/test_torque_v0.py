"""
FORK(HONDA_ACCORD_9G_AU) sync1207 D3 / S-A7: the Elesys Accord keeps LatControlTorqueV0 across upstream's move to v1
(torque_v0.py). The steps run in the order the device runs them: manager_init's params migration, then card
(setup_interfaces, then the CarParams write), then controlsd building its lateral controller from what card wrote.
"""
import openpilot.cereal.messaging as messaging
from opendbc.car.car_helpers import interfaces
from opendbc.car.honda.values import CAR as HONDA
from opendbc.car.structs import car
from opendbc.car.toyota.values import CAR as TOYOTA
from openpilot.common.params import Params
from openpilot.common.realtime import DT_CTRL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.car.helpers import convert_to_capnp
from openpilot.sunnypilot.selfdrive.car import interfaces as sunnypilot_interfaces
from openpilot.sunnypilot.selfdrive.car.torque_v0 import KEPT_PARAM, TUNE_PARAM, keep_torque_v0
from openpilot.sunnypilot.selfdrive.controls.controlsd_ext import ControlsExt
from openpilot.sunnypilot.selfdrive.controls.lib.latcontrol_torque_v0 import LatControlTorque as LatControlTorqueV0
from openpilot.sunnypilot.system.params_migration import _migrate_torque_control_tune

ELESYS = HONDA.HONDA_ACCORD_9G_AU
UPSTREAM_LAC = object()   # stands for the controller controlsd built before initialize_lateral_control


def start(car_name, params: Params):
  """One ignition: the migration (manager_init), card's setup_interfaces and CarParams, and controlsd's controller."""
  _migrate_torque_control_tune(params)
  CarInterface = interfaces[car_name]
  CP = CarInterface.get_non_essential_params(car_name)
  CI = CarInterface(CP, CarInterface.get_non_essential_params_sp(CP, car_name))
  sunnypilot_interfaces.setup_interfaces(CI, params)
  params.put("CarParams", CI.CP.to_bytes(), block=True)

  ext = ControlsExt.__new__(ControlsExt)   # the real __init__ blocks on CarParamsSP, which card writes later
  ext.CP = messaging.log_from_bytes(params.get("CarParams", block=True), car.CarParams)
  ext.CP_SP = convert_to_capnp(CI.CP_SP).as_reader()
  ext.params = params
  return ext.initialize_lateral_control(UPSTREAM_LAC, CI, DT_CTRL)


class TestKeepTorqueV0(OpenpilotTestCase):
  def setup_method(self):
    self.params = Params()
    self._clean()

  def _clean(self):
    for key in (TUNE_PARAM, KEPT_PARAM, "TorqueControlTuneMigrated", "EnforceTorqueControl"):
      self.params.remove(key)

  def _from_push20(self, tune=0.0, enforce=False):
    """A device as push20 left it: TorqueControlTune at its old default, the migration not yet run."""
    self.params.put(TUNE_PARAM, tune, block=True)
    self.params.put_bool("EnforceTorqueControl", enforce, block=True)

  def test_the_first_start_after_the_sync_stays_on_v0(self):
    self._from_push20()
    lac = start(ELESYS, self.params)
    assert isinstance(lac, LatControlTorqueV0)
    assert self.params.get(TUNE_PARAM) == 0.0 and self.params.get_bool(KEPT_PARAM)

  def test_without_it_the_migration_would_move_the_car_to_v1(self):
    """What the one-shot is for: upstream's migration clears push20's 0.0, and controlsd then builds v1."""
    self._from_push20()
    _migrate_torque_control_tune(self.params)
    assert self.params.get(TUNE_PARAM) is None

  def test_once_per_device_then_the_drivers_choice_sticks(self):
    self._from_push20()
    assert isinstance(start(ELESYS, self.params), LatControlTorqueV0)
    self.params.put(TUNE_PARAM, 1.0, block=True)   # v1 picked in the settings
    for _ in range(3):
      assert start(ELESYS, self.params) is UPSTREAM_LAC
      assert self.params.get(TUNE_PARAM) == 1.0
    self.params.remove(TUNE_PARAM)                   # or upstream's default
    assert start(ELESYS, self.params) is UPSTREAM_LAC and self.params.get(TUNE_PARAM) is None

  def test_a_new_device_starts_on_v0_too(self):
    lac = start(ELESYS, self.params)
    assert isinstance(lac, LatControlTorqueV0)

  def test_unconditional_with_enforce_torque_control(self):
    """D3 as decided: one start puts V0 back even where EnforceTorqueControl had v1 picked; the settings can pick v1
    again. EnforceTorqueControl itself is never written."""
    self._from_push20(tune=1.0, enforce=True)
    assert isinstance(start(ELESYS, self.params), LatControlTorqueV0)
    assert self.params.get_bool("EnforceTorqueControl") is True

  def test_every_other_car_is_upstreams(self):
    for car_name in (HONDA.HONDA_CIVIC_2022, TOYOTA.TOYOTA_RAV4_TSS2):
      with self.subTest(car=car_name):
        self._clean()
        self._from_push20()
        start(car_name, self.params)
        assert self.params.get(TUNE_PARAM) is None, "upstream's migration result, untouched"
        assert not self.params.get_bool(KEPT_PARAM)

  def test_a_failure_never_stops_card(self):
    class Broken:
      def get_bool(self, key):
        raise RuntimeError("params unavailable")
    CP = interfaces[ELESYS].get_non_essential_params(ELESYS)
    assert keep_torque_v0(CP, Broken()) is False

  def test_wired_ahead_of_the_carparams_write(self):
    """setup_interfaces runs it; card calls setup_interfaces before it writes the CarParams controlsd waits on."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[5]
    src = (root / "openpilot/sunnypilot/selfdrive/car/interfaces.py").read_text(encoding="utf-8")
    body = src[src.index("def setup_interfaces("):src.index("def initialize_params(")]
    assert body.count("keep_torque_v0(CI.CP, params)") == 1
    card = (root / "openpilot/selfdrive/car/card.py").read_text(encoding="utf-8")
    assert card.index("sunnypilot_interfaces.setup_interfaces(self.CI, self.params)") < \
      card.index('self.params.put("CarParams", cp_bytes, block=True)')
