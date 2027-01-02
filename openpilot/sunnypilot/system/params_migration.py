"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import json

from openpilot.common.swaglog import cloudlog
from openpilot.sunnypilot.selfdrive.car.sync_sunnylink_params import CAR_LIST_JSON_OUT
from openpilot.sunnypilot.selfdrive.controls.lib.lead_brake_mode import PARAM as LEAD_BRAKE_PARAM, stored_mode  # FORK(LEAD-BRAKE)

ONROAD_BRIGHTNESS_MIGRATION_VERSION: str = "1.0"
ONROAD_BRIGHTNESS_TIMER_MIGRATION_VERSION: str = "1.0"
TORQUE_CONTROL_TUNE_MIGRATION_VERSION: str = "1.0"
LEAD_BRAKE_LIVE_MIGRATION_VERSION: str = "1.0"  # FORK(LEAD-BRAKE)

# index → seconds mapping for OnroadScreenOffTimer (SSoT)
ONROAD_BRIGHTNESS_TIMER_VALUES = {0: 3, 1: 5, 2: 7, 3: 10, 4: 15, 5: 30, **{i: (i - 5) * 60 for i in range(6, 16)}}
VALID_TIMER_VALUES = set(ONROAD_BRIGHTNESS_TIMER_VALUES.values())


def _resolve_brand(_params) -> str:
  bundle = _params.get("CarPlatformBundle")
  if isinstance(bundle, dict) and bundle.get("brand"):
    return str(bundle["brand"])

  # Auto-fingerprinted cars have no bundle, fall back to the last known CarParams.
  CP_bytes = _params.get("CarParamsPersistent")
  if CP_bytes is None:
    return ""

  # Never raises: callers rely on "" to mean "brand unknown, skip the migration".
  try:
    from openpilot.cereal import messaging  # lazy: avoids heavy import at module level
    from opendbc.car.structs import car
    return str(messaging.log_from_bytes(CP_bytes, car.CarParams).brand)
  except Exception as e:
    cloudlog.exception(f"params_migration: failed to resolve brand from CarParamsPersistent: {e}")
    return ""


def _migrate_car_platform_bundle(_params):
  bundle = _params.get("CarPlatformBundle")
  if bundle is None:
    return

  old_platform = bundle.get("platform")
  if not old_platform:
    return

  from opendbc.car.fingerprints import MIGRATION  # lazy: avoids heavy import at module level
  if old_platform not in MIGRATION:
    return

  new_platform = str(MIGRATION[old_platform])

  with open(CAR_LIST_JSON_OUT) as f:
    car_list = json.load(f)

  candidates = [(k, v) for k, v in car_list.items() if v.get("platform") == new_platform]
  if candidates:
    old_model = bundle.get("model")
    key, data = next(((k, v) for k, v in candidates if v.get("model") == old_model), candidates[0])
    bundle = {**data, "name": key}
  else:
    bundle["platform"] = new_platform

  _params.put("CarPlatformBundle", bundle, block=True)
  cloudlog.info(f"params_migration: CarPlatformBundle migrated {old_platform!r} -> {new_platform!r}")


def _migrate_tesla_mads_screen_button(_params):
  # TeslaMadsScreenButton defaults to Off for fresh installs, but the screen button was previously always
  # active on Teslas with a vehicle bus. Seed existing Tesla installs with 3-finger to preserve that.
  try:
    if _params.get("TeslaMadsScreenButton") is not None:
      return

    if _resolve_brand(_params) != "tesla":
      return

    from opendbc.sunnypilot.car.tesla.values import MadsScreenButtonType  # lazy: avoids heavy import at module level
    _params.put("TeslaMadsScreenButton", MadsScreenButtonType.THREE_FINGER, block=True)
    cloudlog.info("params_migration: seeded TeslaMadsScreenButton with 3-finger to preserve existing behavior")
  except Exception as e:
    cloudlog.exception(f"Error migrating TeslaMadsScreenButton: {e}")


def _migrate_model_bundle_slots(_params):
  # Pre-split, a chestnut user's big-model selection lived in the single
  # ActiveBundle. Seed both slots; validation drops whichever does not match
  # its own manifest.
  try:
    if _params.get("ModelManager_ActiveBundleChestnut") is not None:
      return
    if (chestnut_bundle := _params.get("ModelManager_ActiveBundleUSBGPU")) is not None:
      _params.put("ModelManager_ActiveBundleChestnut", chestnut_bundle, block=True)
      cloudlog.info("params_migration: seeded ModelManager_ActiveBundleChestnut from ModelManager_ActiveBundleUSBGPU")
      return
    if (bundle := _params.get("ModelManager_ActiveBundle")) is None:
      return
    _params.put("ModelManager_ActiveBundleChestnut", bundle, block=True)
    cloudlog.info("params_migration: seeded ModelManager_ActiveBundleChestnut from ModelManager_ActiveBundle")
  except Exception as e:
    cloudlog.exception(f"Error migrating model bundle slots: {e}")


def _migrate_torque_control_tune(_params):
  # 0.0 was seeded as the default on every device. Only EnforceTorqueControl users could pick a version, so their 0.0 may be a choice
  if _params.get("TorqueControlTuneMigrated") == TORQUE_CONTROL_TUNE_MIGRATION_VERSION:
    return
  try:
    if _params.get("TorqueControlTune") == 0.0 and not _params.get_bool("EnforceTorqueControl"):
      _params.remove("TorqueControlTune")
      cloudlog.info("params_migration: TorqueControlTune 0.0 cleared, default is now v1")
    _params.put("TorqueControlTuneMigrated", TORQUE_CONTROL_TUNE_MIGRATION_VERSION, block=True)
  except Exception as e:
    cloudlog.exception(f"Error migrating TorqueControlTune: {e}")


def _migrate_lead_brake_live(_params):
  # FORK(LEAD-BRAKE): LeadBrakeAssistMode's default went from 1 (shadow: only logs) to 2 (live) for the owner's trial. Every
  # device has the old default stored, so the new one alone would never reach it. Once per device: a stored 1 becomes 2; a
  # stored 0 was chosen and stays off. The value first, then the marker: cut short, the step runs again. Here and not in
  # card: this runs before the settings can be opened. A 1 chosen later stays while the marker does. An older version does
  # not know the marker and deletes it at its start (Params::clearAll), so after a run of one a 1 becomes 2 again. A 0
  # survives that.
  # The last step runs on every start: a stored value that cannot be read, or is none of the three, is shadow
  # (lead_brake_mode.py) and is stored as 1. Left alone, manager_init would write the default, live, over it next.
  try:
    if _params.get("LeadBrakeAssistModeMigrated") != LEAD_BRAKE_LIVE_MIGRATION_VERSION:
      if _params.get(LEAD_BRAKE_PARAM) == 1:
        _params.put(LEAD_BRAKE_PARAM, 2, block=True)
        cloudlog.info("params_migration: LeadBrakeAssistMode shadow (the old default) -> live")
      _params.put("LeadBrakeAssistModeMigrated", LEAD_BRAKE_LIVE_MIGRATION_VERSION, block=True)

    mode = stored_mode(_params)
    if mode is not None and mode != _params.get(LEAD_BRAKE_PARAM):
      _params.put(LEAD_BRAKE_PARAM, mode, block=True)
      cloudlog.error(f"params_migration: LeadBrakeAssistMode could not be read, now {mode}")
  except Exception as e:
    cloudlog.exception(f"Error migrating LeadBrakeAssistMode: {e}")


def run_migration(_params):
  # migrate OnroadScreenOffBrightness
  if _params.get("OnroadScreenOffBrightnessMigrated") != ONROAD_BRIGHTNESS_MIGRATION_VERSION:
    try:
      val = _params.get("OnroadScreenOffBrightness", return_default=True)
      if val >= 2:  # old: 5%, new: Screen Off
        new_val = val + 1
        _params.put("OnroadScreenOffBrightness", new_val, block=True)
        log_str = f"Successfully migrated OnroadScreenOffBrightness from {val} to {new_val}."
      else:
        log_str = "Migration not required for OnroadScreenOffBrightness."

      _params.put("OnroadScreenOffBrightnessMigrated", ONROAD_BRIGHTNESS_MIGRATION_VERSION, block=True)
      cloudlog.info(log_str + f" Setting OnroadScreenOffBrightnessMigrated to {ONROAD_BRIGHTNESS_MIGRATION_VERSION}")
    except Exception as e:
      cloudlog.exception(f"Error migrating OnroadScreenOffBrightness: {e}")

  # migrate OnroadScreenOffTimer
  if _params.get("OnroadScreenOffTimerMigrated") != ONROAD_BRIGHTNESS_TIMER_MIGRATION_VERSION:
    try:
      val = _params.get("OnroadScreenOffTimer", return_default=True)
      if val not in VALID_TIMER_VALUES:
        _params.put("OnroadScreenOffTimer", 15, block=True)
        log_str = f"Successfully migrated OnroadScreenOffTimer from {val} to 15 (default)."
      else:
        log_str = "Migration not required for OnroadScreenOffTimer."

      _params.put("OnroadScreenOffTimerMigrated", ONROAD_BRIGHTNESS_TIMER_MIGRATION_VERSION, block=True)
      cloudlog.info(log_str + f" Setting OnroadScreenOffTimerMigrated to {ONROAD_BRIGHTNESS_TIMER_MIGRATION_VERSION}")
    except Exception as e:
      cloudlog.exception(f"Error migrating OnroadScreenOffTimer: {e}")

  _migrate_car_platform_bundle(_params)

  # seed TeslaMadsScreenButton for existing Tesla installs
  _migrate_tesla_mads_screen_button(_params)

  # seed the chestnut model slot from the pre-split single slot
  _migrate_model_bundle_slots(_params)

  _migrate_torque_control_tune(_params)

  _migrate_lead_brake_live(_params)  # FORK(LEAD-BRAKE)
