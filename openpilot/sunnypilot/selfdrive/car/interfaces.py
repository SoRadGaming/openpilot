"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
from typing import Any

from opendbc.car import structs
from opendbc.car.interfaces import CarInterfaceBase
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.sunnypilot.selfdrive.car.honda_stock_acc import preserve_long_settings  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.car.initial_cruise import keep_initial_cruise  # FORK(HONDA_ACCORD_9G_AU) sync1223
from openpilot.sunnypilot.selfdrive.car.torque_v0 import keep_torque_v0  # FORK(HONDA_ACCORD_9G_AU) sync1207 D3
from openpilot.sunnypilot.selfdrive.controls.lib.nnlc.helpers import get_nn_model_path
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.helpers import set_speed_limit_assist_availability

from openpilot.sunnypilot.sunnylink.statsd import STATSLOGSP


def _enforce_torque_lateral_control(CP: structs.CarParams, params: Params | None = None, enabled: bool = False) -> bool:
  if params is None:
    params = Params()

  if CP.steerControlType == structs.CarParams.SteerControlType.torque:
    enabled = params.get_bool("EnforceTorqueControl")

  return enabled


def _initialize_neural_network_lateral_control(CP: structs.CarParams, CP_SP: structs.CarParamsSP,
                                               params: Params | None = None, enabled: bool = False) -> bool:
  if params is None:
    params = Params()

  nnlc_model_path, nnlc_model_name, exact_match = get_nn_model_path(CP)

  if nnlc_model_name == "MOCK":
    cloudlog.error({"nnlc event": "car doesn't match any Neural Network model"})

  if nnlc_model_name != "MOCK" and CP.steerControlType == structs.CarParams.SteerControlType.torque:
    enabled = params.get_bool("NeuralNetworkLateralControl")

  CP_SP.neuralNetworkLateralControl.model.path = nnlc_model_path
  CP_SP.neuralNetworkLateralControl.model.name = nnlc_model_name
  CP_SP.neuralNetworkLateralControl.fuzzyFingerprint = not exact_match

  return enabled


def _initialize_intelligent_cruise_button_management(CP: structs.CarParams, CP_SP: structs.CarParamsSP, params: Params | None = None) -> None:
  if params is None:
    params = Params()

  icbm_enabled = params.get_bool("IntelligentCruiseButtonManagement")
  if icbm_enabled and CP_SP.intelligentCruiseButtonManagementAvailable and not CP.openpilotLongitudinalControl:
    CP_SP.pcmCruiseSpeed = False


def _initialize_torque_lateral_control(CI: CarInterfaceBase, CP: structs.CarParams, enforce_torque: bool, nnlc_enabled: bool) -> None:
  if nnlc_enabled or enforce_torque:
    # FORK(HONDA_ACCORD_9G_AU): the re-run resets latAccelOffset to 0.0; keep the car's own seed across it
    # (opendbc honda interface.py, -0.43 on HONDA_ELESYS). Every other torque-tuned car carries 0.0 and a PID
    # car has no torque tune to keep, so both end exactly where upstream leaves them.
    lat_accel_offset = CP.lateralTuning.torque.latAccelOffset if CP.lateralTuning.which() == 'torque' else 0.0
    CI.configure_torque_tune(CP.carFingerprint, CP.lateralTuning)
    CP.lateralTuning.torque.latAccelOffset = lat_accel_offset


def _cleanup_unsupported_params(CP: structs.CarParams, CP_SP: structs.CarParamsSP, params: Params | None = None) -> None:
  if params is None:
    params = Params()

  if params.get_bool("LateralJerkTorqueController") and params.get_bool("NeuralNetworkLateralControl"):
    cloudlog.warning("LateralJerkTorqueController and NeuralNetworkLateralControl both enabled, disabling both")
    params.put_bool("LateralJerkTorqueController", False, block=True)
    params.put_bool("NeuralNetworkLateralControl", False, block=True)

  if CP.steerControlType != structs.CarParams.SteerControlType.torque:
    cloudlog.warning("SteerControlType is not torque, cleaning up params")
    params.remove("NeuralNetworkLateralControl")
    params.remove("EnforceTorqueControl")
    params.remove("LateralJerkTorqueController")

  if not CP_SP.intelligentCruiseButtonManagementAvailable or CP.openpilotLongitudinalControl:
    cloudlog.warning("ICBM not available or openpilot Longitudinal Control enabled, cleaning up params")
    params.remove("IntelligentCruiseButtonManagement")

  if not CP.openpilotLongitudinalControl and CP_SP.pcmCruiseSpeed:
    cloudlog.warning("openpilot Longitudinal Control and ICBM not available, cleaning up params")
    params.remove("CustomAccIncrementsEnabled")
    params.remove("SmartCruiseControlVision")
    params.remove("SmartCruiseControlMap")

  set_speed_limit_assist_availability(CP, CP_SP, params)


def setup_interfaces(CI: CarInterfaceBase, params: Params | None = None) -> None:
  enforce_torque = _enforce_torque_lateral_control(CI.CP, params)
  nnlc_enabled = _initialize_neural_network_lateral_control(CI.CP, CI.CP_SP, params)
  _initialize_intelligent_cruise_button_management(CI.CP, CI.CP_SP, params)
  _initialize_torque_lateral_control(CI, CI.CP, enforce_torque, nnlc_enabled)
  # FORK(HONDA_ACCORD_9G_AU) sync1207 D3: once per device, TorqueControlTune = 0.0 (LatControlTorqueV0), before card
  # writes the CarParams controlsd waits on
  keep_torque_v0(CI.CP, params)
  # FORK(HONDA_ACCORD_9G_AU) sync1223: once per device, InitialCruiseSpeedKph = 105 as push20 engaged, before card reads it
  keep_initial_cruise(CI.CP, params)
  # FORK(HONDA_ACCORD_9G_AU): stock ACC mode's settings snapshot/restore, before the cleanup can delete them
  preserve_long_settings(CI.CP, CI.CP_SP, params)
  _cleanup_unsupported_params(CI.CP, CI.CP_SP)

  try:
    STATSLOGSP.raw('sunnypilot.car_params', CI.CP.to_dict())
  except RuntimeError:
    pass  # to_dict fails on macOS due to library issues.
  # STATSLOGSP.raw('sunnypilot_params.car_params_sp', CP_SP.to_dict()) # https://github.com/sunnypilot/opendbc/pull/361


def initialize_params(params) -> list[dict[str, Any]]:
  keys: list = []

  # hyundai
  keys.extend([
    "HyundaiLongitudinalTuning",
  ])

  # subaru
  keys.extend([
    "SubaruStopAndGo",
    "SubaruStopAndGoManualParkingBrake",
  ])

  # honda
  keys.extend([
    "HondaElesysStockAcc",  # FORK(HONDA_ACCORD_9G_AU): stock ACC mode, opendbc _initialize_honda
    "HondaElesysPumpC1b",  # FORK(HONDA_ACCORD_9G_AU): the brake pump rule, opendbc _initialize_honda
    "HondaElesysSoftLetGo",  # FORK(HONDA_ACCORD_9G_AU): the softer last half second of a firm stop, opendbc _initialize_honda
  ])

  # tesla
  keys.extend([
    "TeslaCoopSteering",
    "TeslaMadsScreenButton",
  ])

  # toyota
  keys.extend([
    "ToyotaEnforceStockLongitudinal",
    "ToyotaStopAndGoHack",
    "ToyotaEnhancedBsm",
    "ToyotaTSS2Smooth",
  ])

  return [{k: params.get(k, return_default=True)} for k in keys]
