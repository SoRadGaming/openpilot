"""
FORK(HONDA_ACCORD_9G_AU): keep the set speed on a free road (2027-01-01).

WHY. On openpilot 1.0 the set speed is only a ceiling. The plan is the lowest of three requests: the set-speed law, the
car ahead and the driving model. On a free road the model asks for about -0.025 m/s^2, whether the car is 1 or 9 km/h
under the set speed, and nothing pulls it back: 110 fell to 101 km/h in 99 s on a level, open motorway.

WHAT. Above 50 km/h (in full from 57), a little under the set speed and with nothing ahead, the model's request is
raised to HOLD_GAIN x (the speed missing), at most HOLD_ACCEL: 0.30 m/s^2 on aggressive, 0.15 on standard (both the size
of upstream's accel boost) and 0.10 on relaxed, where upstream adds nothing. It touches the model's request only. The
set-speed law and the lead's MPC still go into the planner's min(), so the plan never passes either of them.

NEVER IN THE WAY OF BRAKING. Whenever the model asks to slow by 0.10 m/s^2 (MODEL_SLOWING) or more, the request handed
back is the model's own, on that same frame, and the rule stays out for HOLD_WAIT after it. Under that, the model's first
gentle easing before a red light can look like the needless decay. So the rule also fades out, before that point, as:
  * the smoothed wish falls from -0.04 to -0.09 m/s^2;
  * the model's path slows: its speed in 10 s from 99 % to 94 % of now, or its mean speed over those 10 s to 0.5 m/s
    under now;
  * a car is ahead, by radar or camera: from 2.3 to 1.8 s of headway, or closing by 2 to 3 m/s;
  * the path bends (1.2 to 1.8 m/s^2 sideways within 6 s), upstream's curve easing works, or a turn signal is on;
  * the car is 10 to 15 km/h under the set speed. Further down than that it is slow for a reason (a ramp, roadworks, a
    road that suits less), and pushing there took it to turn-offs and lights much faster.
It comes in over about a second (HOLD_RISE), after HOLD_WAIT with none of those. When the set speed is lowered under the
car's speed (OVER_SET), or openpilot slows the car because the driver does not respond, it is gone on that same frame too.

WHAT IT CANNOT DO. At 50 to 70 km/h it is out for two thirds of the time that the car is more than 1 km/h under the set
speed: there the model often eases where no stop follows just as it does before a red light, and the two cannot be told
apart early enough. That part of the decay stays. Replays and figures: docs/fork/CAR-HONDA-ACCORD-9G-AU.md, 10.9.

SWITCH. ElesysSpeedHold (comma 4 Settings > driving "hold set speed", sunnylink Vehicle > Honda), on by default, read
every 3 s. Built only on HONDA_ELESYS with openpilot longitudinal, stock ACC mode off and upstream's boost off
(ElesysAccelBoost); otherwise None in the planner, which is then the plan without it bit for bit.
"""
import math

import numpy as np

from openpilot.cereal import log
from openpilot.common.constants import CV
from openpilot.common.realtime import DT_MDL
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot.selfdrive.controls.lib.reentry_ramp import reentry_ramp_applies

SWITCH_PARAM = "ElesysSpeedHold"
SWITCH_READ_S = 3.0

Personality = log.LongitudinalPersonality
HOLD_ACCEL = {Personality.relaxed: 0.10, Personality.standard: 0.15, Personality.aggressive: 0.30}  # m/s^2, the most it asks for
HOLD_MOST = max(HOLD_ACCEL.values())
HOLD_GAIN = 0.5          # m/s^2 per m/s under the set speed
HOLD_RISE = 0.25         # m/s^3, coming in
HOLD_FALL = 1.5          # m/s^3, fading out; at MODEL_SLOWING it is gone at once
HOLD_WAIT = 2.0          # s with nothing in the way before it comes in
MODEL_SLOWING = -0.10    # m/s^2: at this wish or below, the model's request is passed on untouched
OVER_SET = 1 * CV.KPH_TO_MS   # the same with the car this far over the set speed; holding a speed wobbles by less

# (nothing, all): how much of the rule is left between the two
SPEED_BP = (50 * CV.KPH_TO_MS, 57 * CV.KPH_TO_MS)
MISSING_BP = (15 * CV.KPH_TO_MS, 10 * CV.KPH_TO_MS)
WISH_BP = (-0.09, -0.04)      # m/s^2, the smoothed wish or the wish now + WISH_SLACK, whichever is lower
PLAN_AHEAD_BP = (-0.5, 0.0)   # m/s, the path's mean speed over 10 s against the speed now
PLAN_END_BP = (0.94, 0.99)    # the path's speed in 10 s / the speed now
LEAD_TIME_BP = (1.8, 2.3)     # s
LEAD_VREL_BP = (-3.0, -2.0)   # m/s
LAT_ACCEL_BP = (1.8, 1.2)     # m/s^2
WISH_SLACK = 0.01             # m/s^2, the wobble between two frames
FILTER_S = 0.3                # s, on the wish and the two path numbers
LAT_MASK = np.array(ModelConstants.T_IDXS) <= 6.0


def speed_hold_applies(CP, CP_SP) -> bool:
  """HONDA_ELESYS with openpilot longitudinal and stock ACC mode off (the re-entry ramp's gate)."""
  return reentry_ramp_applies(CP, CP_SP)


def read_switch(params) -> bool:
  """ElesysSpeedHold; a key nobody has written is its params_keys.h default, on. Anything unreadable is off."""
  try:
    return params.get(SWITCH_PARAM, return_default=True) is True
  except Exception:
    return False


def fade(x: float, bp: tuple[float, float]) -> float:
  """0 at bp[0] and beyond, 1 at bp[1] and beyond, straight between them (bp may run downwards)."""
  return min(1.0, max(0.0, (x - bp[0]) / (bp[1] - bp[0])))


class SpeedHold:
  """The planner's handle: update() once per plan, on the model's request (the e2e candidate)."""

  def __init__(self, params, dt: float = DT_MDL):
    self.params = params
    self.dt = dt
    self.switch_on = read_switch(params)
    self._read_frames = max(1, int(round(SWITCH_READ_S / dt)))
    self._read_left = self._read_frames
    self._k = dt / (FILTER_S + dt)
    self._logged = False
    self.reset()

  def reset(self):
    self.lift = 0.0                          # m/s^2 on top of the model's request
    self.clear_s = 0.0                       # s with nothing in the way
    self._smooth: list[float] | None = None  # the wish, the path's mean speed ahead, its end speed

  def update(self, sm, a_model: float, v_cruise: float, curve_offset: float, engaged: bool) -> float:
    self._read_left -= 1
    if self._read_left <= 0:
      self._read_left = self._read_frames
      self.switch_on = read_switch(self.params)
    if not engaged:
      self.reset()
      return a_model
    try:
      room, a_smooth = self._room(sm, a_model, v_cruise, curve_offset)
      missing = v_cruise - sm['carState'].vEgo
      a_hold = min(HOLD_ACCEL[sm['selfdriveState'].personality.raw], HOLD_GAIN * max(0.0, missing))
    except Exception:  # never raise in plannerd: a message without the numbers leaves the model's request alone
      if not self._logged:
        cloudlog.exception("speed hold: a plan without it")
        self._logged = True
      self.reset()
      return a_model

    if a_model <= MODEL_SLOWING or missing < -OVER_SET:
      self.lift = self.clear_s = 0.0
      return a_model
    self.clear_s = self.clear_s + self.dt if room > 0.0 else 0.0
    target = room * max(0.0, a_hold - a_smooth) if self.clear_s >= HOLD_WAIT else 0.0
    self.lift = float(np.clip(target, self.lift - HOLD_FALL * self.dt, self.lift + HOLD_RISE * self.dt))
    return max(a_model, min(a_model + self.lift, HOLD_MOST))   # the bound: a wish rising faster than the lift falls

  def _room(self, sm, a_model: float, v_cruise: float, curve_offset: float) -> tuple[float, float]:
    """How much of the rule may act now, 0 to 1, and the smoothed wish."""
    cs, md = sm['carState'], sm['modelV2']
    v_ego = float(cs.vEgo)
    v = np.array(md.velocity.x)
    yaw_rate = np.array(md.orientationRate.z)
    now = [a_model, md.position.x[-1] / ModelConstants.T_IDXS[-1] - v_ego, v[-1] / max(v_ego, 1.0)]
    if not all(math.isfinite(x) for x in (*now, v_cruise)):
      raise ValueError("not a number")
    if self._smooth is None:
      self._smooth = now
    self._smooth = [s + self._k * (n - s) for s, n in zip(self._smooth, now, strict=True)]
    a_smooth, plan_ahead, plan_end = self._smooth

    if not self.switch_on or curve_offset != 0.0 or cs.leftBlinker or cs.rightBlinker:
      return 0.0, a_smooth
    room = (fade(v_ego, SPEED_BP) * fade(v_cruise - v_ego, MISSING_BP) *
            fade(min(a_smooth, a_model + WISH_SLACK), WISH_BP) * fade(plan_ahead, PLAN_AHEAD_BP) *
            fade(plan_end, PLAN_END_BP) * fade(float(np.max(np.abs(v * yaw_rate)[LAT_MASK])), LAT_ACCEL_BP))
    for lead in (sm['radarState'].leadOne, sm['radarState'].leadTwo):
      if lead.present:
        room *= fade(lead.dRel / max(v_ego, 1.0), LEAD_TIME_BP) * fade(lead.vRel, LEAD_VREL_BP)
    return room, a_smooth
