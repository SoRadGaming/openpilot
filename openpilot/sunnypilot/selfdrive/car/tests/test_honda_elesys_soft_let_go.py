"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU): the softer last half second of a firm stop (HondaElesysSoftLetGo, a trial, off by default) from the
stored setting to opendbc's _initialize_honda the way card hands it over, as CarParamsSP.flags ELESYS_SOFT_LET_GO (128).
"""
from opendbc.car import gen_empty_fingerprint
from opendbc.car.honda.interface import CarInterface
from opendbc.car.honda.values import CAR
from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP
from opendbc.sunnypilot.car.interfaces import setup_interfaces as opendbc_setup_interfaces
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.selfdrive.car.interfaces import initialize_params

LET_GO = "HondaElesysSoftLetGo"
BIT = HondaFlagsSP.ELESYS_SOFT_LET_GO.value


def car_params(handed, car=CAR.HONDA_ACCORD_9G_AU):
  """What card gets from get_car: get_params, get_params_sp, then opendbc's hooks with initialize_params()."""
  fp = gen_empty_fingerprint()
  fp[0][0x188] = 8
  fp[0][0x201] = 6
  CP = CarInterface.get_params(car, fp, [], False, False, False)
  CP_SP = CarInterface.get_params_sp(CP, car, fp, [], False, False, False)
  opendbc_setup_interfaces(CarInterface, CP, CP_SP, handed)
  return CP, CP_SP


class TestElesysSoftLetGoPlumbing(OpenpilotTestCase):
  def test_off_by_default_and_then_as_if_it_did_not_exist(self):
    params = Params()
    handed = initialize_params(params)
    assert {LET_GO: False} in handed
    CP, CP_SP = car_params(handed)
    assert CP.openpilotLongitudinalControl
    assert not CP_SP.flags & BIT
    base, base_sp = car_params([p for p in handed if LET_GO not in p])
    assert CP.to_bytes() == base.to_bytes()
    assert repr(CP_SP) == repr(base_sp)

  def test_the_setting_moves_its_own_bit(self):
    params = Params()
    _, off_sp = car_params(initialize_params(params))
    for on in (True, False, True):
      params.put_bool(LET_GO, on, block=True)
      _, CP_SP = car_params(initialize_params(params))
      assert CP_SP.flags == off_sp.flags | (BIT if on else 0), on

  def test_an_unreadable_value_is_off(self):
    params = Params()
    for raw in (b"", b"banana", b"\xff\xfe", b"2", b"true"):
      with open(params.get_param_path(LET_GO), "wb") as f:
        f.write(raw)
      _, CP_SP = car_params(initialize_params(params))
      assert not CP_SP.flags & BIT, raw

  def test_never_in_stock_acc_mode_or_on_another_honda(self):
    params = Params()
    params.put_bool(LET_GO, True, block=True)
    _, CP_SP = car_params(initialize_params(params), CAR.HONDA_CIVIC)
    assert not CP_SP.flags & BIT
    params.put_bool("HondaElesysStockAcc", True, block=True)
    CP, CP_SP = car_params(initialize_params(params))
    assert not CP.openpilotLongitudinalControl
    assert CP_SP.flags == HondaFlagsSP.ELESYS_STOCK_ACC
