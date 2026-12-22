"""
FORK(HONDA_ACCORD_9G_AU): the longitudinal MPC's follow time per personality, with relaxed kept at 1.75 s on the Elesys
Accord (sync1207 decision D5).

Upstream sunnypilot 4dcf9b00f (from commaai's "better personalities", #39248) gave relaxed the same 1.45 s as standard,
so the dash's bar 4 would keep the same gap as bar 3. On HONDA_ELESYS the four bars stay four gaps: relaxed 1.75 s
(push20's value), standard 1.45 s and aggressive 1.25 s, which are upstream's, and close follow's 1-bar mode below
those (close_follow.py). Every other car gets upstream's get_T_FOLLOW() unchanged.

Every caller that solves an MPC for this car's plan uses get_t_follow(): the planner's own MPC (longitudinal_planner.py,
mpc.update(t_follow=)), close follow's personality gap and its hand-back (close_follow.py) and lead brake assist's
projection and its comparison solve (lead_brake_assist.py). Close follow and lead brake assist run on HONDA_ELESYS
only, so they pass elesys=True.
"""
from opendbc.car.honda.values import HONDA_ELESYS
from openpilot.cereal import log
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import get_T_FOLLOW

Personality = log.LongitudinalPersonality

ELESYS_RELAXED_T_FOLLOW = 1.75  # s: push20's relaxed follow time, kept on HONDA_ELESYS


def elesys_follow_time(CP) -> bool:
  """Does this car keep relaxed at ELESYS_RELAXED_T_FOLLOW? HONDA_ELESYS only, in every mode (in stock ACC mode the
  plan is not sent to the car, so the value only keeps the logged plan comparable)."""
  try:
    return CP.carFingerprint in HONDA_ELESYS
  except Exception:
    return False


def get_t_follow(personality=Personality.standard, elesys: bool = False) -> float:
  """The MPC's follow time (s): ELESYS_RELAXED_T_FOLLOW for relaxed on HONDA_ELESYS, upstream's get_T_FOLLOW()
  otherwise (and for every other personality)."""
  if elesys and personality == Personality.relaxed:
    return ELESYS_RELAXED_T_FOLLOW
  return get_T_FOLLOW(personality)
