"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU) sync1223: the Elesys Accord keeps push20's initial set speed.

push20 engaged at max(current speed, 105 km/h), because Experimental mode was on and Dynamic Experimental Control off.
openpilot 1.0 removed both (commaai #39077, #39081): it engages at max(current speed, InitialCruiseSpeedKph), 40 by
default. Left alone, SET at 60 km/h would set 60 and hold the car there until the driver raised it.

So once per device, on this car, card's setup_interfaces writes InitialCruiseSpeedKph = 105 and sets
ElesysInitialCruiseKept. card reads the speed after that. From then on the setting belongs to the driver ("initial max
speed" on the driving page).

* Only over upstream's default: a speed already picked before the first drive is kept.
* Never on another car. A failure is logged and never stops card.
"""
from opendbc.car import structs
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.sunnypilot.selfdrive.car.torque_v0 import applies

KEPT_PARAM = "ElesysInitialCruiseKept"
SPEED_PARAM = "InitialCruiseSpeedKph"
PUSH20_KPH = 105   # push20's V_CRUISE_INITIAL_EXPERIMENTAL_MODE


def keep_initial_cruise(CP: structs.CarParams, params: Params | None = None) -> bool:
  """card, setup_interfaces: the one-shot above. True if it wrote InitialCruiseSpeedKph."""
  if not applies(CP):
    return False
  if params is None:
    params = Params()

  try:
    if params.get_bool(KEPT_PARAM):
      return False
    wrote = params.get(SPEED_PARAM, return_default=True) == params.get_default_value(SPEED_PARAM)
    if wrote:
      params.put(SPEED_PARAM, PUSH20_KPH, block=True)
      cloudlog.warning(f"elesys cruise: {SPEED_PARAM} = {PUSH20_KPH}, push20's initial set speed kept (sync1223)")
    params.put_bool(KEPT_PARAM, True, block=True)
    return wrote
  except Exception:
    cloudlog.exception("elesys cruise: the initial set speed one-shot failed")
    return False
