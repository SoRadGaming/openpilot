"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU): what the driving personalities do on the Elesys Accord, for the settings pages (sync1207).
Upstream's words are not true there: relaxed keeps its own, longer follow time (follow_time.py, D5), and the personality
accel boost behind "firmer gas" is off (longitudinal_planner.elesys_accel_boost_off, D4). Since 2027-01 the speed hold
gives the personalities a different top-up on an open road (speed_hold.py, the "hold set speed" switch). Every other car
keeps upstream's description. Rewrite this text if ElesysAccelBoost is ever offered.
"""
from opendbc.car.honda.values import HONDA_ELESYS
from openpilot.system.ui.lib.multilang import tr_noop

ELESYS_PERSONALITY_DESCRIPTION = tr_noop(
  "Standard is recommended.\n" +
  "Aggressive follows closer, with firmer braking. Relaxed keeps a longer gap than Standard (1.75 s).\n" +
  "With 'hold set speed' on, aggressive gives the most gas to hold it and relaxed the least.\n" +
  "Use the steering wheel distance button to change it while driving."
)


def elesys_personality_description(CP) -> str | None:
  """The description for this car, or None: upstream's. No CarParams yet is upstream's too."""
  return ELESYS_PERSONALITY_DESCRIPTION if CP is not None and CP.carFingerprint in HONDA_ELESYS else None
