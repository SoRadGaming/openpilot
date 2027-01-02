"""
FORK(HONDA_ACCORD_9G_AU): keep the set speed on a free road (2027-01-01, second version 2027-01-02).

WHY. On openpilot 1.0 the set speed is only a ceiling. The plan is the lowest of three requests: the set-speed law, the
car ahead and the driving model. On a free road the model asks for about -0.025 m/s^2, whether the car is 1 or 9 km/h
under the set speed, and nothing pulls it back: 110 fell to 101 km/h in 99 s on a level, open motorway. The same gentle
wish keeps the car 3 s and more behind a car that drives just under the set speed.

WHAT. Above 38 km/h (in full from 45) and up to 10 km/h under the set speed, the model's request is raised to HOLD_GAIN x
(the speed missing), at most HOLD_ACCEL: 0.5 m/s^2 on aggressive, 0.25 on standard, 0.17 on relaxed, and a fifth less at
70 km/h and under. Behind a car it asks for no more than takes this car to LEAD_TIME s + LEAD_ROOM m behind it at its speed
(LEAD_NEAR s at 50 km/h and under), and for nothing once that car slows. After the set speed was raised, by the driver or by a
higher limit the car takes over by itself, it drives all the way up to it, and as long as more than 10 km/h are missing it stays
ASKED_CLEAR s behind any car. Cruise coming on at a higher set speed is no raise (ENGAGE_QUIET). A raise is over once the car gets
there, the set speed is lowered, control goes off (the gas as well), the car has lost 10 km/h since (RAISE_LOST: an exit, a queue)
or the speed limit falls under the highest one since the raise and under the set speed. It touches the model's request only. The
set-speed law and the lead's MPC still go into the planner's min(), so the plan never passes either of them.

NEVER IN THE WAY OF BRAKING. When the model asks for the pedal to be fully shut or less (PEDAL_SHUT, the brakes come on
only at 1.3 times that) the request handed back is the model's own, on that same frame. So the brakes are never later or
weaker than the model's. Above that the rule fades out as:
  * the smoothed wish falls over the last 0.05 m/s^2 before that point;
  * the model's path slows, against the path's OWN first speed: its speed in 10 s from 94 % to 90 %, or its mean speed
    over those 10 s from 0.25 to 0.50 m/s under it. (Against the car's speed this reads wrong: the current model starts
    its path up to 0.3 m/s above the car, the older one up to 0.8 under it.)
  * a car that was nearer than the distance above is no longer seen: out for 3 s (radar and camera do lose a car that is
    still there);
  * the path bends (1.2 to 1.8 m/s^2 sideways within 6 s), upstream's curve easing works, or a turn signal is on;
  * the car is 10 to 15 km/h under the set speed with no raise open, or with one and a car nearer than ASKED_CLEAR s: then it
    is slow for a reason.
When the set speed is lowered under the car's speed (OVER_SET), or openpilot slows the car because the driver does not
respond, it is gone on that same frame too. A stronger to a weaker personality while it pushes is a step as well, from 0.5 to
0.17 m/s^2 at most: less gas, never the brakes.

WHAT IT COSTS. The car is faster where a slow-down begins, because it held the speed it was set to: in replays usually by
0 to 3 km/h, at a light at worst by about 10, at a turn-off by 16 after the set speed had just been raised. The figures are
in docs/fork/CAR-HONDA-ACCORD-9G-AU.md, 10.9.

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
HOLD_SPEED_BP = [70 * CV.KPH_TO_MS, 90 * CV.KPH_TO_MS]
HOLD_SPEED_V = [0.8, 1.0]
HOLD_ACCEL = {Personality.aggressive: 0.50, Personality.standard: 0.25, Personality.relaxed: 0.17}   # m/s^2, the most it asks for
HOLD_GAIN = 0.5               # m/s^2 per m/s under the set speed
HOLD_RISE = 0.35              # m/s^3, coming in
HOLD_FALL = 1.5               # m/s^3, fading out
HOLD_WAIT = 0.5               # s with nothing in the way before it comes in
OVER_SET = 1 * CV.KPH_TO_MS   # the car this far over the set speed: gone at once; holding a speed wobbles by less
# m/s, m/s^2: the request at which the gas pedal is fully shut (-1.95 x the wind term in carcontroller.py: -0.13 at 60, -0.18
# at 80, -0.25 at 110 km/h). At it or below it the model's request is passed on untouched, on that frame.
PEDAL_SHUT_BP, PEDAL_SHUT_V = [0., 2.3, 35.], [-.00195, -.0039, -.2925]
WISH_FADE = 0.05              # m/s^2 above that, over which it fades

# (nothing, all): how much of the rule is left between the two
SPEED_BP = (38 * CV.KPH_TO_MS, 45 * CV.KPH_TO_MS)
MISSING_BP = (15 * CV.KPH_TO_MS, 10 * CV.KPH_TO_MS)
REACHED = 2 * CV.KPH_TO_MS    # a raised set speed counts as reached this close to it
RAISE_LOST = 10 * CV.KPH_TO_MS   # and the raise is over once the car is this much slower than it has been since
# s: but while more than 10 km/h are missing it counts only with no car nearer than this, and the rule takes the car no nearer to
# one. Set to 90 behind a car at 60 it would close up to 2 s, from 3 s as from 7, and when that car stopped hard simulations
# ended in contacts that the plan without it did not have.
ASKED_CLEAR = 5.0
# s after control comes on in which a higher set speed is no raise. card writes the one cruise comes on with (105) up to 8 ms after
# that, and a plan that runs in between still sees the old one. In the logs (control came on 3301 times) nothing raised it later
# than that but a press and, from 0.5 s on, the speed limit assist by itself. No longer than this: it swallows quick presses too.
# Counted from the first plan with control on, in whole plans: certain for a write up to 0.20 s late. One 0.25 s late counts already.
ENGAGE_QUIET = 0.25
PLAN_AHEAD_BP = (-0.50, -0.25)   # m/s, the path's mean speed over 10 s against the path's own start
PLAN_END_BP = (0.90, 0.94)       # the path's speed in 10 s / its own start
# behind a car it pushes no nearer than LEAD_TIME s + LEAD_ROOM m (2.0 s at 60, 1.8 s at 100 km/h), and below 57 km/h less near,
# to LEAD_NEAR s at 50: about where the first version ended up. Nearer than that, hard stops ahead end in contacts that it avoided.
LEAD_TIME, LEAD_ROOM, LEAD_NEAR = 1.4, 10.5, 3.0   # s, m, s
LEAD_SPEED_BP = (50 * CV.KPH_TO_MS, 57 * CV.KPH_TO_MS)
LEAD_COAST = 0.03             # m/s^2: and closes in so slowly that the model's own easing is enough to arrive there
LEAD_SPEED_GAIN = 0.35        # m/s^2 per m/s
LEAD_SLOWS_BP = (-0.8, -0.3)  # m/s^2, the acceleration of the car ahead
LEAD_LOST_WAIT = 3.0          # s: a car nearer than LEAD_NEAR (ASKED_CLEAR) that disappears may still be there: out for so long
LAT_ACCEL_BP = (1.8, 1.2)     # m/s^2
WISH_SLACK = 0.01             # m/s^2, the wobble between two frames
FILTER_UP_S, FILTER_DOWN_S = 0.3, 0.1   # s: bad news gets in three times as fast as good news
T_IDXS = np.array(ModelConstants.T_IDXS)
LAT_MASK = T_IDXS <= 6.0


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


def known_limit(limits) -> float:
  """m/s with the driver's offset: the limit that Speed Limit Assist goes by (change_hold.py), which the planner has in every speed
  limit mode, off too. 0.0 is none. A limit just lost is still the last one."""
  try:
    limit = float(limits.speed_limit_final_last)
    return limit if 0.0 < limit < math.inf else 0.0
  except Exception:
    return 0.0


class SpeedHold:
  """The planner's handle: update() once per plan, on the model's request (the e2e candidate)."""

  def __init__(self, params, dt: float = DT_MDL):
    self.params = params
    self.dt = dt
    self.switch_on = read_switch(params)
    self._read_frames = self._read_left = max(1, int(round(SWITCH_READ_S / dt)))
    self._k = (dt / (FILTER_DOWN_S + dt), dt / (FILTER_UP_S + dt))
    self._logged = False
    self.reset()

  def reset(self):
    self.lift = 0.0                          # m/s^2 on top of the model's request
    self.clear_s = 0.0                       # s with nothing in the way
    self.lost_s = LEAD_LOST_WAIT             # s since a car was near
    self._smooth: list[float] | None = None  # the wish, the path's mean speed ahead, its end speed
    self._v_set = 0.0
    self._on_s = 0.0                         # s since control came on
    self._asked = False                      # the set speed was raised and has not been reached yet
    self._top = self._limit = 0.0            # m/s, since that raise: the car's highest speed, and the highest speed limit

  def update(self, sm, a_model: float, v_cruise: float, curve_offset: float, engaged: bool, limits=None) -> float:
    self._read_left -= 1
    if self._read_left <= 0:
      self._read_left = self._read_frames
      self.switch_on = read_switch(self.params)
    if not engaged:
      self.reset()
      return a_model
    try:
      v_ego = float(sm['carState'].vEgo)
      a_shut = float(np.interp(v_ego, PEDAL_SHUT_BP, PEDAL_SHUT_V))
      missing = v_cruise - v_ego
      room, a_smooth = self._model_room(sm, a_model, v_cruise, curve_offset, a_shut)
      a_most = HOLD_ACCEL[sm['selfdriveState'].personality.raw] * float(np.interp(v_ego, HOLD_SPEED_BP, HOLD_SPEED_V))
      a_hold = min(a_most, HOLD_GAIN * max(0.0, missing))
      leads = [lead for lead in (sm['radarState'].leadOne, sm['radarState'].leadTwo) if lead.present]
      if not all(math.isfinite(x) for lead in leads for x in (lead.dRel, lead.vLead, lead.aLeadK)):
        raise ValueError("not a number")
      v_set = float(sm['carState'].vCruise) * CV.KPH_TO_MS
      asked = self._far_asked(v_set, v_ego, missing, known_limit(limits))   # on every plan: it remembers the raise
      near_s = ASKED_CLEAR if asked else LEAD_NEAR
      self.lost_s = 0.0 if any(lead.dRel < near_s * v_ego for lead in leads) else self.lost_s + self.dt
      if 0.0 < self.lost_s < LEAD_LOST_WAIT:
        room = 0.0
      asked = asked and self.lost_s > 0.0
      room *= (1.0 if asked else fade(missing, MISSING_BP)) * min([1.0, *(fade(lead.aLeadK, LEAD_SLOWS_BP) for lead in leads)])
      pull = max(0.0, min([a_hold, *(self._lead_pull(lead, v_ego, ASKED_CLEAR if asked else 0.0) for lead in leads)]) - a_smooth)
    except Exception:  # never raise in plannerd: a message without the numbers leaves the model's request alone
      if not self._logged:
        cloudlog.exception("speed hold: a plan without it")
        self._logged = True
      self.reset()
      return a_model

    if a_model <= a_shut or missing < -OVER_SET:
      self.lift = self.clear_s = 0.0
      return a_model
    self.clear_s = self.clear_s + self.dt if room * pull > 0.0 else 0.0
    target = room * pull if self.clear_s >= HOLD_WAIT else 0.0
    self.lift = float(np.clip(target, self.lift - HOLD_FALL * self.dt, self.lift + HOLD_RISE * self.dt))
    return max(a_model, min(a_model + self.lift, a_most))   # the bound: a wish rising faster than the lift falls

  def _model_room(self, sm, a_model: float, v_cruise: float, curve_offset: float, a_shut: float) -> tuple[float, float]:
    """How much the model, the bend and the driver's signal leave of the rule, 0 to 1, and the smoothed wish."""
    cs, md = sm['carState'], sm['modelV2']
    v_ego = float(cs.vEgo)
    v = np.array(md.velocity.x)
    v0 = max(float(v[0]), 1.0)
    now = [a_model, md.position.x[-1] / T_IDXS[-1] - float(v[0]), v[-1] / v0]
    if not all(math.isfinite(x) for x in (*now, v_cruise)):
      raise ValueError("not a number")
    if self._smooth is None:
      self._smooth = now
    self._smooth = [s + self._k[int(n >= s)] * (n - s) for s, n in zip(self._smooth, now, strict=True)]
    a_smooth, plan_ahead, plan_end = self._smooth
    if not self.switch_on or curve_offset != 0.0 or cs.leftBlinker or cs.rightBlinker:
      return 0.0, a_smooth
    lat = float(np.max(np.abs(v * np.array(md.orientationRate.z))[LAT_MASK]))
    return (fade(v_ego, SPEED_BP) * fade(min(a_smooth, a_model + WISH_SLACK), (a_shut, a_shut + WISH_FADE)) *
            fade(plan_ahead, PLAN_AHEAD_BP) * fade(plan_end, PLAN_END_BP) * fade(lat, LAT_ACCEL_BP)), a_smooth

  def _far_asked(self, v_set: float, v_ego: float, missing: float, v_limit: float) -> bool:
    """The set speed was raised, and the car is still more than 10 km/h under it. A raise is remembered, also behind a car, until
    the car gets there, the set speed is lowered, the car has lost RAISE_LOST (whatever slowed it) or the speed limit has fallen:
    under the highest one since the raise (the driver often raises before the map has the new limit) and under the set speed. More
    than the limit, set on purpose, is driven up to, and a lost limit ends nothing. The next raise counts again. v_set is the set
    speed itself, which a confirmed speed limit moves too: the planner's target also drops for a bend, and its return is no raise.
    In the first ENGAGE_QUIET s the set speed is only noted (after the driver lets go of the gas as well). A press in that moment
    looks the same, so it does not count either: the car does what it does at any set speed cruise comes on with."""
    if self._on_s < ENGAGE_QUIET or self._v_set == 0.0:
      self._v_set = v_set
    self._on_s += self.dt
    if v_set > self._v_set + 1.0:
      self._asked, self._top, self._limit = True, v_ego, v_limit
    self._top, self._limit = max(self._top, v_ego), max(self._limit, v_limit)
    if (v_set - v_ego < REACHED or v_set < self._v_set - 0.1 or v_ego < self._top - RAISE_LOST or
        0.0 < v_limit < min(self._limit, v_set) - OVER_SET):   # OVER_SET: an offset in % is rounded on its way to the set speed
      self._asked = False
    self._v_set = v_set
    return self._asked and missing > MISSING_BP[1]

  @staticmethod
  def _lead_pull(lead, v_ego: float, clear_s: float) -> float:
    """The most it may ask for behind this car: to arrive at the distance above, and no nearer than clear_s, with its speed."""
    gap = float(np.interp(v_ego, LEAD_SPEED_BP, (LEAD_NEAR * v_ego, LEAD_TIME * v_ego + LEAD_ROOM)))
    far = lead.dRel - max(gap, clear_s * v_ego)
    return LEAD_SPEED_GAIN * (lead.vLead + math.copysign(math.sqrt(2 * LEAD_COAST * abs(far)), far) - v_ego)
