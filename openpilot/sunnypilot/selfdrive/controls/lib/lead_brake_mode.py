"""
FORK(LEAD-BRAKE): how LeadBrakeAssistMode is read - the light half of lead_brake_assist.py, so that the planner (and with it
customReserved13), the migration at manager start and sunnylink's settings page all make the same of the stored value
without loading the MPC. lead_brake_assist.py re-exports it.

The settings store's get() returns None for a key with nothing stored AND for a stored value it cannot read, and with
return_default=True the default for both: only the file says which of the two it is.
"""
import os

MODE_OFF, MODE_SHADOW, MODE_LIVE = 0, 1, 2
MODE_DEFAULT = MODE_LIVE      # params_keys.h: nothing stored
MODE_FALLBACK = MODE_SHADOW   # stored, but it cannot be read or is none of the three: it never brakes
PARAM = "LeadBrakeAssistMode"


def stored_mode(params) -> int | None:
  """What is stored: 0, 1 or 2, MODE_FALLBACK for anything else, None for nothing. Raises when the store itself fails."""
  mode = params.get(PARAM)
  if mode is None:
    try:
      os.lstat(params.get_param_path(PARAM))
    except FileNotFoundError:
      return None
  return mode if mode in (MODE_OFF, MODE_SHADOW, MODE_LIVE) else MODE_FALLBACK


def read_mode(params=None) -> int:
  """The mode that counts: the stored one, the default where nothing is stored. Anything that fails is shadow: what acts on
  the brake is only ever what the setting says."""
  try:
    if params is None:
      from openpilot.common.params import Params
      params = Params()
    mode = stored_mode(params)
    return MODE_DEFAULT if mode is None else mode
  except Exception:
    return MODE_FALLBACK
