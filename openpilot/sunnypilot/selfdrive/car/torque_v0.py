"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU) sync1207, owner decision D3: the Elesys Accord stays on LatControlTorqueV0.

Upstream (#2169) made torque v1 the default. TorqueControlTune lost its default of 0.0, controlsd_ext builds V0 only
when it reads 0.0, and params_migration (manager_init, before card starts) removes a 0.0 unless EnforceTorqueControl is
on. push20 built V0 on every torque-tuned car unless EnforceTorqueControl was on, in which case TorqueControlTune
picked the version. Left alone, the first start after the sync would move this car to v1 without a word.

So once per device, on this car, card's setup_interfaces writes TorqueControlTune = 0.0 and sets ElesysTorqueV0Kept.
That runs before card writes CarParams, so before controlsd, which waits on them, reads TorqueControlTune to build
its lateral controller. From then on the setting belongs to the driver, and a version picked in the settings sticks.
v1 on this car is a later, separate same-road A/B.

* Unconditional, as decided: even with EnforceTorqueControl on and v1 picked on push20, this one start puts V0 back
  (the decided default; the settings can pick v1 again, and that then sticks).
* Not EnforceTorqueControl itself: that also switches the torque options in torqued_ext and
  latcontrol_torque_ext_override.
* Never on another car. A failure is logged and never stops card. The parameter is written before the record that it
  was written, so a crash between the two only repeats the step at the next start.
"""
from opendbc.car import structs
from opendbc.car.honda.values import HONDA_ELESYS
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog

KEPT_PARAM = "ElesysTorqueV0Kept"
TUNE_PARAM = "TorqueControlTune"
V0 = 0.0   # controlsd_ext.initialize_lateral_control builds LatControlTorqueV0 on exactly this value


def applies(CP: structs.CarParams) -> bool:
  return CP.brand == "honda" and CP.carFingerprint in HONDA_ELESYS


def keep_torque_v0(CP: structs.CarParams, params: Params | None = None) -> bool:
  """card, setup_interfaces: the one-shot above. True if it wrote TorqueControlTune."""
  if not applies(CP):
    return False
  if params is None:
    params = Params()

  try:
    if params.get_bool(KEPT_PARAM):
      return False
    params.put(TUNE_PARAM, V0, block=True)
    params.put_bool(KEPT_PARAM, True, block=True)
    cloudlog.warning("elesys torque: TorqueControlTune = 0.0, LatControlTorqueV0 kept (sync1207 D3)")
    return True
  except Exception:
    cloudlog.exception("elesys torque: the V0 one-shot failed")
    return False
