"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import time

from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.common.params import Params
from openpilot.common.constants import CV
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.lib.drive_helpers import CONTROL_N
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.sunnypilot import PARAMS_UPDATE_PERIOD
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit import PCM_LONG_REQUIRED_MAX_SET_SPEED, CONFIRM_SPEED_THRESHOLD
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Mode
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.helpers import compare_cluster_target, set_speed_limit_assist_availability
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.now_confirm import NowConfirm, END_OFF, \
  END_SELF_RAISED, set_speed_shown  # FORK(SPEED-LIMIT): push9, sla-flash

ButtonType = car.CarState.ButtonEvent.Type
EventNameSP = custom.OnroadEventSP.EventName
SpeedLimitAssistState = custom.LongitudinalPlanSP.SpeedLimit.AssistState
SpeedLimitSource = custom.LongitudinalPlanSP.SpeedLimit.Source

ACTIVE_STATES = (SpeedLimitAssistState.active, SpeedLimitAssistState.adapting)
ENABLED_STATES = (SpeedLimitAssistState.preActive, SpeedLimitAssistState.pending, *ACTIVE_STATES)

DISABLED_GUARD_PERIOD = 0.5  # secs.
# secs. Time to wait after activation before considering temp deactivation signal.
PRE_ACTIVE_GUARD_PERIOD = {
  True: 15,
  False: 5,
}
SPEED_LIMIT_CHANGED_HOLD_PERIOD = 1  # secs. Time to wait after speed limit change before switching to preActive.

LIMIT_MIN_ACC = -1.5  # m/s^2 Maximum deceleration allowed for limit controllers to provide.
LIMIT_MAX_ACC = 1.0   # m/s^2 Maximum acceleration allowed for limit controllers to provide while active.
LIMIT_MIN_SPEED = 8.33  # m/s, Minimum speed limit to provide as solution on limit controllers.
LIMIT_SPEED_OFFSET_TH = -1.  # m/s Maximum offset between speed limit and current speed for adapting state.
V_CRUISE_UNSET = 255.

CRUISE_BUTTONS_PLUS = (ButtonType.accelCruise, ButtonType.resumeCruise)
CRUISE_BUTTONS_MINUS = (ButtonType.decelCruise, ButtonType.setCruise)
CRUISE_BUTTON_CONFIRM_HOLD = 0.5  # secs.

# FORK(SPEED-LIMIT): the confirm prompt's grace. The asked-for button still confirms if it went down no more than this
# long after the prompt timed out (non-PCM cruise: the 5 s PRE_ACTIVE_GUARD_PERIOD), as long as the limit it asked about
# has not changed. Route 120 t=182.40 ('+', 0.29 s after the 177.10-182.11 prompt) and route 121 t=71.13 ('-', 0.88 s
# after 65.27-70.25) both missed it: the first became a 1 km/h step, the second a long-press walk. The other button never
# confirms, in the grace or out of it.
#
# CARD DECIDES. It sees the button at 100 Hz, swallows a press that went down inside the grace and, on its release, sets
# the set speed to the limit; the planner then confirms on the set speed matching (inactive -> active, as upstream).
# The planner's own grace below is the same rule on its 20 Hz view: it dates a press by when it first SEES it held, after
# card has, and starts its 1.0 s on the timeout, before card hears of it - so it can only ever accept a subset of what
# card accepted. No press card let through as a set-speed step is confirmed behind it, and none card swallowed is lost.
PRE_ACTIVE_CONFIRM_GRACE = 1.0  # secs
# FORK(SPEED-LIMIT): limit-1227 - after a press has set a limit, this long no new 'press + (or -)' for the next one
LIMIT_SET_QUIET = 1.0  # secs
CARD_LATE = 0.2        # secs. card sets the limit, and starts the same second, this much later at most
# FORK(SPEED-LIMIT): 0.5 s after the last plan came, card takes a key for an ordinary one. After this long without a plan
# nothing counts as asked here either (update_buttons). Shorter than card's 0.5 s by more than a plan takes to get there
PLAN_LATE = 0.3        # secs
# FORK(SPEED-LIMIT): limit-1227 - the dash number: steady is the set speed, flashing is not set yet and one press takes it.
# It flashes the limit being asked for while the question is open, except (assist.flashQuiet; the comma asks all the same):
QUIET_NO = 0
QUIET_FIRST = 1         # the first limit since cruise came on: the dash must show what cruise came on at
QUIET_FAR_ABOVE = 2     # driving more than FAR_ABOVE over it as it begins: the speed the car really holds matters more
QUIET_CANCELLED = 3     # he cancelled this same limit within CANCEL_KEEP
QUIET_OFF = 4           # SpeedLimitDashFlash off
# limit-0101: in a 'press -' question that is quiet for one of these, '+' is an ordinary step and ends it (card reads flashQuiet)
QUIET_PLUS_STEPS = (QUIET_FIRST, QUIET_FAR_ABOVE)
FAR_ABOVE = 25.         # km/h
CANCEL_KEEP = 15.       # secs


class SpeedLimitAssist:
  _speed_limit_final_last: float
  _distance: float
  v_ego: float
  a_ego: float
  v_offset: float

  def __init__(self, CP: car.CarParams, CP_SP: custom.CarParamsSP):
    self.params = Params()
    self.CP = CP
    self.CP_SP = CP_SP
    self.frame = -1
    self.long_engaged_timer = 0
    self.pre_active_timer = 0
    self.is_metric = self.params.get_bool("IsMetric")
    set_speed_limit_assist_availability(self.CP, self.CP_SP, self.params)
    self.enabled = self.params.get("SpeedLimitMode", return_default=True) == Mode.assist
    self.long_enabled = False
    self.long_enabled_prev = False
    self.is_enabled = False
    self.is_active = False
    self.output_v_target = V_CRUISE_UNSET
    self.output_a_target = 0.
    self.v_ego = 0.
    self.a_ego = 0.
    self.v_offset = 0.
    self.target_set_speed_conv = 0
    self.prev_target_set_speed_conv = 0
    self.v_cruise_cluster = 0.
    self.v_cruise_cluster_prev = 0.
    self.v_cruise_cluster_conv = 0
    self.prev_v_cruise_cluster_conv = 0
    self._has_speed_limit = False
    self._speed_limit = 0.
    self._speed_limit_final_last = 0.
    self.speed_limit_prev = 0.
    self.speed_limit_final_last_conv = 0
    self.prev_speed_limit_final_last_conv = 0
    self._distance = 0.
    self.state = SpeedLimitAssistState.disabled
    self._state_prev = SpeedLimitAssistState.disabled
    self.pcm_op_long = CP.openpilotLongitudinalControl and CP.pcmCruise
    # FORK(SPEED-LIMIT): SpeedLimitMapStrict - prompt only for a real new limit (off = upstream behavior).
    self.map_strict = self.params.get_bool("SpeedLimitMapStrict")
    self._last_nonzero_limit = 0.
    self._map_limit_frozen = False

    self._plus_hold = 0.
    self._minus_hold = 0.
    self._release_toggle_prev = 0
    # FORK(SPEED-LIMIT): the confirm grace. When the button of the press being held went down (None: not held), and
    # when the button of the last release went down; the deadline a press must have gone down by (0: no grace open),
    # and the limit (in display units) the timed-out prompt asked about.
    self._plus_down: float | None = None
    self._minus_down: float | None = None
    self._plus_release_down = 0.
    self._minus_release_down = 0.
    self._grace_deadline = 0.
    self._grace_limit_conv = 0
    # FORK(SPEED-LIMIT): push9 - a press while a coming limit is 'now' is the confirm for it (now_confirm.py).
    # The planner feeds the window (LongitudinalPlannerSP.update_targets); the releases are queued by update_buttons.
    self.now_confirm = NowConfirm()
    self._now_presses: list[bool] = []   # '+' (True) / '-' (False) releases since the last update(): they only disarm
    self.now_confirmed = False           # this frame's change was confirmed by a 'now' press (for logs and tests)
    self.now_card = self._read_on("HudApproachingLimit")  # the screen shows the coming limit: off, no 'now', nothing arms
    # FORK(SPEED-LIMIT): sla-flash - card takes the press (no set-speed change) and reports it; the planner arms that
    self._now_seq_prev = 0
    self._now_arm: tuple[int, bool] | None = None   # card's latest consumed press since the last update(): (limit, plus)
    self.now_offer = (0, 0, 0)                      # (key, limit, target): published as assist nowKey/nowLimit/nowTarget
    self._now_offer_arm: int | None = None          # ... the arm (arm_seq) it was the key of; None: the window's own
    # FORK(SPEED-LIMIT): limit-1227 - what is being asked: (key +1/-1, the set speed it gives, display units), (0, 0)
    # nothing. Published as assist askKey/askTarget, for the screen's box and for card. limit-0101: (key, 0) - a question
    # whose number is out of date (_question_stale)
    self.ask = (0, 0)
    self._ask_prev = (0, 0)       # ... the plan's before that one
    self._ask_t = 0.              # ... and when it was asked (PLAN_LATE)
    # ... the number each key's press went down on (0: the box did not ask for that key), for the press being held and
    # for the last one released: a press confirms that number or nothing
    self._plus_saw = 0
    self._minus_saw = 0
    self._plus_release_saw = 0
    self._minus_release_saw = 0
    # limit-0101: the number asked for on '-' when '+' last went down (0: none), and when the set speed last went up
    self._plus_beside = 0
    self._raised_at = 0.
    self._limit_waits = False     # limit-0101: another limit is in its 1 s change hold (change_hold.py)
    self._quiet_until = 0.        # no new 'now' offer before this (LIMIT_SET_QUIET)
    # ... a key has been pressed that moved nothing since the set speed last became the limit (_key_down, _no_raise)
    self._touched = False
    # FORK(SPEED-LIMIT): limit-1227 - the dash (assist.flashSpeed/flashQuiet)
    self.dash_flash = self._read_on("SpeedLimitDashFlash")
    self.flash_target = 0         # the set speed the cluster flashes (display units), 0: steady
    self.flash_quiet = QUIET_NO   # why the open question does not
    self._flash_limit = 0         # the limit that was decided for (display units), 0: no question open
    self._first_limit = True      # no limit has been dealt with since cruise came on
    self._cancelled: dict[int, float] = {}  # the limits whose held press the other key cancelled (display units), and when

    # TODO-SP: SLA's own output_a_target for planner
    # Solution functions mapped to respective states
    self.acceleration_solutions = {
      SpeedLimitAssistState.disabled: self.get_current_acceleration_as_target,
      SpeedLimitAssistState.inactive: self.get_current_acceleration_as_target,
      SpeedLimitAssistState.preActive: self.get_current_acceleration_as_target,
      SpeedLimitAssistState.pending: self.get_current_acceleration_as_target,
      SpeedLimitAssistState.adapting: self.get_adapting_state_target_acceleration,
      SpeedLimitAssistState.active: self.get_active_state_target_acceleration,
    }

  @property
  def _new_limit(self) -> bool:
    # FORK(SPEED-LIMIT): a drop to 0 (untagged road, lost way) is not a new limit, nor is the same one after a junction gap.
    return self._speed_limit > 0. and round(self._speed_limit * CV.MS_TO_KPH) != round(self._last_nonzero_limit * CV.MS_TO_KPH)

  @property
  def speed_limit_changed(self) -> bool:
    if self.map_strict:  # FORK(SPEED-LIMIT)
      return self._new_limit
    return self._has_speed_limit and bool(self._speed_limit != self.speed_limit_prev)

  @property
  def v_cruise_cluster_changed(self) -> bool:
    return bool(self.v_cruise_cluster_conv != self.prev_v_cruise_cluster_conv)

  @property
  def target_set_speed_confirmed(self) -> bool:
    return bool(self.v_cruise_cluster_conv == self.target_set_speed_conv)

  @property
  def v_cruise_cluster_below_confirm_speed_threshold(self) -> bool:
    return bool(self.v_cruise_cluster_conv < CONFIRM_SPEED_THRESHOLD[self.is_metric])

  def update_active_event(self, events_sp: EventsSP) -> None:
    if self.v_cruise_cluster_below_confirm_speed_threshold:
      events_sp.add(EventNameSP.speedLimitChanged)
    else:
      events_sp.add(EventNameSP.speedLimitActive)

  def get_v_target_from_control(self) -> float:
    if self._has_speed_limit:
      if self.pcm_op_long and self.is_enabled:
        return self._speed_limit_final_last
      if not self.pcm_op_long and self.is_active:
        return self._speed_limit_final_last

    # Fallback
    return V_CRUISE_UNSET

  # TODO-SP: SLA's own output_a_target for planner
  def get_a_target_from_control(self) -> float:
    return self.a_ego

  def update_params(self) -> None:
    if self.frame % int(PARAMS_UPDATE_PERIOD / DT_MDL) == 0:
      self.is_metric = self.params.get_bool("IsMetric")
      set_speed_limit_assist_availability(self.CP, self.CP_SP, self.params)
      self.enabled = self.params.get("SpeedLimitMode", return_default=True) == Mode.assist
      self.map_strict = self.params.get_bool("SpeedLimitMapStrict")  # FORK(SPEED-LIMIT)
      # FORK(SPEED-LIMIT): push9 - the comma 4's coming limit. A press during 'now' is the confirm only where the screen
      # shows it (now_confirm.py)
      self.now_card = self._read_on("HudApproachingLimit")
      self.dash_flash = self._read_on("SpeedLimitDashFlash")  # FORK(SPEED-LIMIT): limit-1227

  def _read_on(self, key: str) -> bool:
    """FORK(SPEED-LIMIT): a setting that is on unless switched off."""
    try:
      return bool(self.params.get(key, return_default=True))
    except Exception:
      return True

  def update_buttons(self, release_toggle: int, pressed: int = 0) -> None:
    # FORK(SPEED-LIMIT): `pressed` (selfdriveStateSP.buttonsPressed) dates each press by when it went down, which is
    # what the confirm grace measures. A press too short for the 20 Hz poll to see held is dated by its release.
    now = time.monotonic()
    # FORK(SPEED-LIMIT): the plans stopped for a moment (the driving model, or this process). A key that goes down then has
    # moved the set speed in card by a step: it is no answer as well, or one press would change it twice. Not in the
    # prompt's 5 s: there card moves nothing on its key, also without a plan, and leaves the press to this planner
    if now - self._ask_t > PLAN_LATE and self.state != SpeedLimitAssistState.preActive:
      self.ask = (0, 0)
    plus_held = any((pressed >> b) & 1 for b in CRUISE_BUTTONS_PLUS)
    minus_held = any((pressed >> b) & 1 for b in CRUISE_BUTTONS_MINUS)
    released = self._release_toggle_prev ^ release_toggle
    self._release_toggle_prev = release_toggle
    # FORK(SPEED-LIMIT): limit-1227 - and by the number that was asked for when it went down
    if any((released >> b) & 1 for b in CRUISE_BUTTONS_PLUS):
      if self._plus_down is None:
        self._key_down(True)
      self._plus_hold = max(self._plus_hold, now + CRUISE_BUTTON_CONFIRM_HOLD)
      self._plus_release_saw = self._plus_saw if self._plus_down is not None else self._number_asked(1)
      self._plus_beside = self._plus_beside if self._plus_down is not None else self._number_asked(-1)
      self._plus_release_down = self._plus_down if self._plus_down is not None else now
      self._plus_down = None
      self._now_presses.append(True)   # FORK(SPEED-LIMIT): push9
    if any((released >> b) & 1 for b in CRUISE_BUTTONS_MINUS):
      if self._minus_down is None:
        self._key_down(False)
      self._minus_hold = max(self._minus_hold, now + CRUISE_BUTTON_CONFIRM_HOLD)
      self._minus_release_saw = self._minus_saw if self._minus_down is not None else self._number_asked(-1)
      self._minus_release_down = self._minus_down if self._minus_down is not None else now
      self._minus_down = None
      self._now_presses.append(False)  # FORK(SPEED-LIMIT): push9
    if plus_held and self._plus_down is None:
      self._plus_down = now
      self._plus_saw = self._number_asked(1)
      self._plus_beside = self._number_asked(-1)
      self._key_down(True)
    elif not plus_held:
      self._plus_down = None
    if minus_held and self._minus_down is None:
      self._minus_down = now
      self._minus_saw = self._number_asked(-1)
      self._key_down(False)
    elif not minus_held:
      self._minus_down = None

  def _key_down(self, plus: bool) -> None:
    """FORK(SPEED-LIMIT): limit-1227. A key has gone down with cruise on. The set speed goes up to a higher limit by itself
    only while nobody has touched it since it last matched the limit, and until limit-1227 every such press moved it. Now
    card swallows some: a key that cancels a held press, and the same key again within a second of a limit it has set. Any
    '-' counts, whatever becomes of it: after a '-' nothing goes up without a press. (One that does move the set speed makes
    Speed Limit Assist inactive, which asks as ever.) A '+' held for the limit does not: it is what goes up."""
    if self.long_enabled and (not plus or time.monotonic() < self._quiet_until + CARD_LATE):
      self._touched = True

  @property
  def _no_raise(self) -> bool:
    """FORK(SPEED-LIMIT): limit-1227. A higher limit is asked for, also where the set speed would go up to it by itself: a key
    has been pressed since it last matched the limit, or a '-' is down (it may have stepped onto the limit)."""
    return self._touched or self._minus_down is not None

  @property
  def _set_speed_moving(self) -> bool:
    """FORK(SPEED-LIMIT): active, but the set speed is not at rest on the limit that was in force: a key has moved it on this
    very frame, or card has not yet written the limit a press has just taken. A higher one that begins now is asked for: by
    itself, that one press would change the set speed twice (80 to 70, and on to 100)."""
    return self.v_cruise_cluster_changed or self.prev_target_set_speed_conv not in (0, self.v_cruise_cluster_conv)

  def _number_asked(self, key: int) -> int:
    """FORK(SPEED-LIMIT): limit-1227. The number asked for on `key` when a press seen just now went down, 0: none. This
    process sees a key up to 50 ms late, so the number must have been on the last two plans: then it was on the screen,
    and in card, whenever in that time the key went down."""
    return self.ask[1] if self.ask == self._ask_prev and self.ask[0] == key else 0

  def update_now_consumed(self, seq: int, limit: int, plus: bool) -> None:
    """FORK(SPEED-LIMIT): sla-flash. card's report (carStateSP.speedLimitNow), every plannerd loop like update_buttons:
    a new seq is a press card swallowed as the arm for `limit` (display units) on key `plus`. A card restart starts the
    seq at 0 with no limit, which arms nothing."""
    if seq != self._now_seq_prev:
      self._now_seq_prev = seq
      if limit > 0:
        self._now_arm = (int(limit), bool(plus))

  def _get_button_release(self, req_plus: bool, req_minus: bool, down_by: float | None = None) -> bool:
    # FORK(SPEED-LIMIT): down_by - the confirm grace: only a press that went down by then counts
    now = time.monotonic()
    if req_plus and now <= self._plus_hold and (down_by is None or self._plus_release_down <= down_by):
      self._plus_hold = 0.
      return True
    elif req_minus and now <= self._minus_hold and (down_by is None or self._minus_release_down <= down_by):
      self._minus_hold = 0.
      return True

    # expired
    if now > self._plus_hold:
      self._plus_hold = 0.
    if now > self._minus_hold:
      self._minus_hold = 0.
    return False

  def update_calculations(self, v_cruise_cluster: float) -> None:
    speed_conv = CV.MS_TO_KPH if self.is_metric else CV.MS_TO_MPH
    self.v_cruise_cluster = v_cruise_cluster

    # Update current velocity offset (error)
    self.v_offset = self._speed_limit_final_last - self.v_ego

    self.speed_limit_final_last_conv = round(self._speed_limit_final_last * speed_conv)
    self.v_cruise_cluster_conv = round(self.v_cruise_cluster * speed_conv)

    cst_low, cst_high = PCM_LONG_REQUIRED_MAX_SET_SPEED[self.is_metric]
    pcm_long_required_max = cst_low if self._has_speed_limit and self.speed_limit_final_last_conv < CONFIRM_SPEED_THRESHOLD[self.is_metric] else \
                            cst_high
    pcm_long_required_max_set_speed_conv = round(pcm_long_required_max * speed_conv)

    self.target_set_speed_conv = pcm_long_required_max_set_speed_conv if self.pcm_op_long else self.speed_limit_final_last_conv

  @property
  def apply_confirm_speed_threshold(self) -> bool:
    # below CST: always require user confirmation
    if self.v_cruise_cluster_below_confirm_speed_threshold:
      return True

    # at/above CST:
    # - new speed limit >= CST: auto change
    # - new speed limit < CST: user confirmation required
    # FORK(SPEED-LIMIT): - non-PCM cruise: a new limit BELOW the set speed, whatever its value: user confirmation
    #   required. Upstream rewrote 110 -> 100 (and 100 -> 90) on the M4 with nothing but a 5 s chime alert, and the
    #   driver drove on believing the set speed was still 110 (routes c8 747.64, dd 728.30, fc 812.94, 10f 771.07). It
    #   is now the 'press - to confirm' prompt; a higher limit still raises the set speed by itself, as upstream.
    return bool(self.speed_limit_final_last_conv < CONFIRM_SPEED_THRESHOLD[self.is_metric]) or \
      (not self.pcm_op_long and self.speed_limit_final_last_conv < self.v_cruise_cluster_conv)

  def get_current_acceleration_as_target(self) -> float:
    return self.a_ego

  def get_adapting_state_target_acceleration(self) -> float:
    if self._distance > 0:
      return (self._speed_limit_final_last ** 2 - self.v_ego ** 2) / (2. * self._distance)

    return self.v_offset / float(ModelConstants.T_IDXS[CONTROL_N])

  def get_active_state_target_acceleration(self) -> float:
    return self.v_offset / float(ModelConstants.T_IDXS[CONTROL_N])

  def _update_confirmed_state(self):
    if self._has_speed_limit:
      if self.v_offset < LIMIT_SPEED_OFFSET_TH:
        self.state = SpeedLimitAssistState.adapting
      else:
        self.state = SpeedLimitAssistState.active
    else:
      self.state = SpeedLimitAssistState.pending

  def _update_non_pcm_long_confirmed_state(self) -> bool:
    if self.target_set_speed_confirmed:
      return True

    # FORK(SPEED-LIMIT): or inactive inside the confirm grace, for a press that went down by its deadline
    in_grace = self.state == SpeedLimitAssistState.inactive and self._confirm_grace_open
    if self.state != SpeedLimitAssistState.preActive and not in_grace:
      return False

    req_plus, req_minus = compare_cluster_target(self.v_cruise_cluster, self._speed_limit_final_last, self.is_metric)
    # FORK(SPEED-LIMIT): limit-1227 - only a press that went down on this very number
    target = self.question_target
    req_plus, req_minus = req_plus and self._plus_release_saw == target, req_minus and self._minus_release_saw == target

    return self._get_button_release(req_plus, req_minus, self._grace_deadline if in_grace else None)

  @property
  def _confirm_grace_open(self) -> bool:
    """FORK(SPEED-LIMIT): a timed-out prompt still takes its button, for the limit it asked about. Which presses count
    is _get_button_release(down_by=deadline)'s: one that went down by the deadline, confirming on its release as in
    the prompt itself - so a press held past the deadline still counts, and one begun after it never does."""
    return self._grace_deadline > 0. and self.speed_limit_final_last_conv == self._grace_limit_conv

  @property
  def question_open(self) -> bool:
    """FORK(SPEED-LIMIT): limit-1227. The limit in force is being asked for: the 5 s prompt and the second after it, in
    which its key still counts - 6 s in all, one box."""
    return self.state == SpeedLimitAssistState.preActive or \
      (self.state == SpeedLimitAssistState.inactive and self._confirm_grace_open and time.monotonic() < self._grace_deadline)

  @property
  def _question_stale(self) -> bool:
    """FORK(SPEED-LIMIT): limit-0101. The map is on another limit already, which counts once it has held for 1 s
    (change_hold.py): the open question asks for a number that is out of date. It runs on unseen: no box, no flash, and a key
    let go now does not take that number. The new limit then gets its own 6 s. If the map goes back within the second, the
    question shows again for what is left of it."""
    return self._limit_waits and self.question_open

  @property
  def _plus_in_quiet_question(self) -> bool:
    """FORK(SPEED-LIMIT): limit-0101. '+' has just raised the set speed in a 'press -' question that is quiet because cruise
    came on, or because he drives far above the limit (cruise_ext._plus_steps): that is his answer, and the question is over.
    Only for a '+' that went down with this number in the box: one from just before it is a step, and he has not seen it."""
    return self.flash_quiet in QUIET_PLUS_STEPS and self._plus_beside == self.question_target and \
      time.monotonic() - self._raised_at < CARD_LATE

  def _limit_taken(self, pressed: bool = True) -> None:
    """FORK(SPEED-LIMIT): limit-1227. A limit that was asked for is the set speed now: a moment of quiet. `pressed`: a press
    took it, not a set speed that was that limit already."""
    now = time.monotonic()
    self._quiet_until = now + LIMIT_SET_QUIET
    if pressed:
      # not for the second press of a double press that is down already: the one that took the limit has been let go, or has
      # been down for half a second
      self._touched = any(down is not None and now - down < CARD_LATE for down in (self._plus_down, self._minus_down))

  def _start_confirm_grace(self) -> None:
    """FORK(SPEED-LIMIT): the prompt has just timed out."""
    self._grace_deadline = time.monotonic() + PRE_ACTIVE_CONFIRM_GRACE
    self._grace_limit_conv = self.speed_limit_final_last_conv

  def update_state_machine_pcm_op_long(self):
    self.long_engaged_timer = max(0, self.long_engaged_timer - 1)
    self.pre_active_timer = max(0, self.pre_active_timer - 1)

    # ACTIVE, ADAPTING, PENDING, PRE_ACTIVE, INACTIVE
    if self.state != SpeedLimitAssistState.disabled:
      if not self.long_enabled or not self.enabled:
        self.state = SpeedLimitAssistState.disabled

      else:
        # ACTIVE
        if self.state == SpeedLimitAssistState.active:
          if self.v_cruise_cluster_changed:
            self.state = SpeedLimitAssistState.inactive
          elif self.speed_limit_changed and self.apply_confirm_speed_threshold:
            self.state = SpeedLimitAssistState.preActive
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          elif self._has_speed_limit and self.v_offset < LIMIT_SPEED_OFFSET_TH:
            self.state = SpeedLimitAssistState.adapting

        # ADAPTING
        elif self.state == SpeedLimitAssistState.adapting:
          if self.v_cruise_cluster_changed:
            self.state = SpeedLimitAssistState.inactive
          elif self.speed_limit_changed and self.apply_confirm_speed_threshold:
            self.state = SpeedLimitAssistState.preActive
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          # FORK(SPEED-LIMIT): strict - the resolver dropped the carried limit, so there is nothing left to adapt to.
          elif self.map_strict and not self._has_speed_limit:
            self.state = SpeedLimitAssistState.active
          elif self.v_offset >= LIMIT_SPEED_OFFSET_TH:
            self.state = SpeedLimitAssistState.active

        # PENDING
        elif self.state == SpeedLimitAssistState.pending:
          if self.target_set_speed_confirmed:
            self._update_confirmed_state()
          elif self.speed_limit_changed:
            self.state = SpeedLimitAssistState.preActive
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)

        # PRE_ACTIVE
        elif self.state == SpeedLimitAssistState.preActive:
          if self.target_set_speed_confirmed:
            self._update_confirmed_state()
          elif self.pre_active_timer <= 0:
            # Timeout - session ended
            self.state = SpeedLimitAssistState.inactive

        # INACTIVE
        elif self.state == SpeedLimitAssistState.inactive:
          pass

    # DISABLED
    elif self.state == SpeedLimitAssistState.disabled:
      if self.long_enabled and self.enabled:
        # start or reset preActive timer if initially enabled or manual set speed change detected
        if not self.long_enabled_prev or self.v_cruise_cluster_changed:
          self.long_engaged_timer = int(DISABLED_GUARD_PERIOD / DT_MDL)

        elif self.long_engaged_timer <= 0:
          if self.target_set_speed_confirmed:
            self._update_confirmed_state()
          # FORK(SPEED-LIMIT): strict - engaging on an untagged road with only a carried limit is not a prompt.
          elif self._has_speed_limit and (not self.map_strict or self._speed_limit > 0.):
            self.state = SpeedLimitAssistState.preActive
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          else:
            self.state = SpeedLimitAssistState.pending
            if self.map_strict:
              self._last_nonzero_limit = 0.  # FORK(SPEED-LIMIT): the first real limit after engaging still prompts

    enabled = self.state in ENABLED_STATES
    active = self.state in ACTIVE_STATES

    return enabled, active

  def _now_confirm_presses(self) -> None:
    """FORK(SPEED-LIMIT): push9, sla-flash - first the press card swallowed as a 'now' arm since the last frame
    (update_now_consumed): armed while engaged, non-PCM, Speed Limit Assist on, and only on the offer this planner
    still stands by (_now_arm_ok). Then the '+'/'-' releases and, since limit-1227, the keys that are down now
    (NowConfirm.press, which only disarms: the other key cancels as it goes down), only while long control was engaged
    on the frame before, in active or inactive. A cancelled press is forgotten whole: its own release, a moment ago,
    must not answer the prompt either. Then the set speed this frame (NowConfirm.track): a walk card let through that
    took it past the armed target disarms."""
    arm, self._now_arm = self._now_arm, None
    presses, self._now_presses = self._now_presses, []
    engaged = not self.pcm_op_long and self.long_enabled and self.enabled
    if engaged and arm is not None and self._now_arm_ok(*arm):
      self.now_confirm.arm(time.monotonic(), *arm)
      self._cancelled.pop(arm[0], None)  # limit-1227: he wants it after all
    if engaged and self.long_enabled_prev and \
       self.state in (SpeedLimitAssistState.active, SpeedLimitAssistState.inactive):
      armed = self.now_confirm.armed
      held = [plus for plus, down in ((True, self._plus_down), (False, self._minus_down)) if down is not None]
      for plus in presses + held:
        self.now_confirm.press(time.monotonic(), plus, self.prev_v_cruise_cluster_conv)
      if armed and not self.now_confirm.armed:
        self._plus_hold = self._minus_hold = 0.
        self._cancelled[armed] = time.monotonic()
    self.now_confirm.track(self.v_cruise_cluster_conv)

  def _now_arm_ok(self, limit: int, plus: bool) -> bool:
    """FORK(SPEED-LIMIT): sla-flash (review 1). card's report of a press it took for `limit` on key `plus` arms only on
    the offer this planner published last - still self.now_offer here, before this frame's - which is the newest
    card can have taken it on; the report is a frame or two behind the press:
      - that limit on that key: a hand-over in between withdrew it - to the limit itself (the prompt then confirms on
        the press's own release, 5.3 of the design), or to ANOTHER one: no 50 armed on the prompt for a 70, no 50
        armed under a 40 the press confirmed; and a planner just restarted has offered nothing, so card's old tally is
        not a press;
      - if it was an arm's own key (the same key again while armed), that arm still standing: one that lapsed (or was
        capped) since must not be armed afresh by a press made while it held - another 2.5 s of flashing;
      - never the limit already in force on the frame before (the hand-over beat the report).
    Refused, the press is spent: card swallowed it and nothing moves, as with a lapse."""
    key, offered, _ = self.now_offer
    if key == 0 or offered != limit or (key > 0) != plus:
      return False
    nc = self.now_confirm
    if self._now_offer_arm is not None and not (nc.armed and nc.arm_seq == self._now_offer_arm):
      return False
    speed_conv = CV.MS_TO_KPH if self.is_metric else CV.MS_TO_MPH
    return limit != round(self.speed_limit_prev * speed_conv)

  def _now_confirm_take(self) -> bool:
    """FORK(SPEED-LIMIT): push9 - a new limit has come into force: confirmed by a 'now' press for exactly it?"""
    speed_conv = CV.MS_TO_KPH if self.is_metric else CV.MS_TO_MPH
    self.now_confirmed = self.now_confirm.take(round(self._speed_limit * speed_conv))
    if self.now_confirmed:
      self._limit_taken()  # limit-1227
    return self.now_confirmed

  @property
  def question_target(self) -> int:
    """FORK(SPEED-LIMIT): limit-1227. The set speed (display units) a confirm of the limit in force gives, as card
    stores it. 0: no limit."""
    if not self._has_speed_limit:
      return 0
    return set_speed_shown(self._speed_limit_final_last, is_metric=self.is_metric,
                           pcm_cruise_speed=bool(getattr(self.CP_SP, 'pcmCruiseSpeed', True)))

  def _asked(self) -> tuple[int, int]:
    """FORK(SPEED-LIMIT): limit-1227. (key, set speed) being asked for this frame: the question's own while it is open,
    else the 'now' offer while no press is held - but not where the set speed goes up to that limit by itself (active,
    both 80 km/h or more: apply_confirm_speed_threshold; no key since it last matched: _no_raise): nothing to press there.
    card still takes a '+' for it (nowKey stays), so it is no step to 81. (0, 0): nothing is asked. (key, 0): the question's
    number is out of date (_question_stale); card then lets that key do nothing. A PCM car's prompt asks for a set speed, not
    a key."""
    if self.pcm_op_long:
      return 0, 0
    if self.question_open:
      target = self.question_target
      if target <= 0 or target == self.v_cruise_cluster_conv:
        return 0, 0
      return (1 if target > self.v_cruise_cluster_conv else -1), 0 if self._limit_waits else target
    key, _, target = self.now_offer
    by_itself = key > 0 and self.state == SpeedLimitAssistState.active and not self._no_raise and \
      min(self.v_cruise_cluster_conv, target) >= CONFIRM_SPEED_THRESHOLD[self.is_metric]
    return (key, target) if key != 0 and not self.now_confirm.armed and not by_itself else (0, 0)

  def _update_flash(self) -> None:
    """FORK(SPEED-LIMIT): limit-1227. The number the cluster flashes: a held press's while it is held, whatever the
    setting; else the open question's, unless one of the QUIET_* reasons held when that limit began. Never for the
    offer before the sign: a third of those come to nothing."""
    if not self.long_enabled:
      self._first_limit = True
      self._cancelled.clear()
    limit = self.speed_limit_final_last_conv if self.question_open and not self.pcm_op_long else 0
    if limit != self._flash_limit and limit > 0:
      raw = round(self._speed_limit * (CV.MS_TO_KPH if self.is_metric else CV.MS_TO_MPH))
      self.flash_quiet = QUIET_FIRST if self._first_limit else \
        QUIET_FAR_ABOVE if self.v_ego - self._speed_limit_final_last > FAR_ABOVE * CV.KPH_TO_MS else \
        QUIET_CANCELLED if raw in self._cancelled and time.monotonic() - self._cancelled[raw] < CANCEL_KEEP else QUIET_NO
    self._flash_limit = limit
    # limit-0101: a question nobody has seen (on one plan at most, _number_asked) has not dealt with one: the next is still the
    # first
    if (limit > 0 and self.ask[1] > 0 and self.ask == self._ask_prev) or self.state == SpeedLimitAssistState.active:
      self._first_limit = False
    if limit == 0:
      self.flash_quiet = QUIET_NO
    elif self.flash_quiet in (QUIET_NO, QUIET_OFF):
      self.flash_quiet = QUIET_NO if self.dash_flash else QUIET_OFF
    asked = self.ask[1] if limit > 0 and self.flash_quiet == QUIET_NO else 0
    self.flash_target = self.now_confirm.armed_target if self.now_confirm.armed else asked

  def update_state_machine_non_pcm_long(self):
    self.long_engaged_timer = max(0, self.long_engaged_timer - 1)
    self.pre_active_timer = max(0, self.pre_active_timer - 1)
    # FORK(SPEED-LIMIT): push9 - a press during 'now' arms its limit; the limit coming into force takes it
    self.now_confirmed = False
    if self.v_cruise_cluster_conv > self.prev_v_cruise_cluster_conv:  # FORK(SPEED-LIMIT): limit-0101
      self._raised_at = time.monotonic()
    self._now_confirm_presses()
    if not (self.long_enabled and self.enabled):
      self.now_confirm.disarm(END_OFF)
      self._touched = False

    # ACTIVE, ADAPTING, PENDING, PRE_ACTIVE, INACTIVE
    if self.state != SpeedLimitAssistState.disabled:
      if not self.long_enabled or not self.enabled:
        self.state = SpeedLimitAssistState.disabled

      else:
        # ACTIVE
        if self.state == SpeedLimitAssistState.active:
          # FORK(SPEED-LIMIT): not on the frame a limit begins: it is the only one that shows it, and the limit was then never
          # asked for (50 taken with a press as the 100 began). Unless the set speed is that limit already
          if self.v_cruise_cluster_changed and (not self.speed_limit_changed or self.target_set_speed_confirmed):
            self.state = SpeedLimitAssistState.inactive

          # FORK(SPEED-LIMIT): limit-1227 - a higher limit after a key that moved nothing: the prompt as well (_no_raise)
          elif self.speed_limit_changed and (self.apply_confirm_speed_threshold or self._no_raise or self._set_speed_moving):
            # FORK(SPEED-LIMIT): push9 - confirmed by a press during 'now': stays active, and card writes the new limit
            # (cruise_ext: the final limit changed while active). Otherwise the prompt, as before.
            if not self._now_confirm_take():
              self.state = SpeedLimitAssistState.preActive
              self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          elif self.speed_limit_changed:
            # FORK(SPEED-LIMIT): push9 - a higher limit raises the set speed by itself anyway (card writes it)
            if self.now_confirm.armed:
              self._limit_taken()  # limit-1227
            self.now_confirm.disarm(END_SELF_RAISED)

        # PRE_ACTIVE
        elif self.state == SpeedLimitAssistState.preActive:
          if self._update_non_pcm_long_confirmed_state():
            self.state = SpeedLimitAssistState.active
            self._limit_taken(pressed=not self.target_set_speed_confirmed)  # FORK(SPEED-LIMIT): limit-1227
          # FORK(SPEED-LIMIT): limit-1227 - another limit begins inside the prompt: it gets its own 5 s
          elif self._new_limit:
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          elif self._plus_in_quiet_question:  # FORK(SPEED-LIMIT): limit-0101 - without the second after it
            self.state = SpeedLimitAssistState.inactive
          elif self.pre_active_timer <= 0:
            # Timeout - session ended
            self.state = SpeedLimitAssistState.inactive
            self._start_confirm_grace()  # FORK(SPEED-LIMIT): but its button still counts for a moment

        # INACTIVE
        elif self.state == SpeedLimitAssistState.inactive:
          if self.speed_limit_changed:
            # FORK(SPEED-LIMIT): push9 - confirmed by a press during 'now': straight to active, and card writes the
            # limit. Otherwise the prompt. (sla-flash: the press no longer steps the set speed, so SLA ACTIVE at the
            # press stays active and takes it in the branch above.)
            if self._now_confirm_take():
              self.state = SpeedLimitAssistState.active
            else:
              self.state = SpeedLimitAssistState.preActive
              self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          elif self._update_non_pcm_long_confirmed_state():  # FORK(SPEED-LIMIT): incl. the confirm grace
            if self._confirm_grace_open:
              self._limit_taken()  # limit-1227
            # limit-1227: stepped onto the limit by hand. Not the frame after a limit was set, which looks the same but for
            # the set speed: it changed the frame before (active, inactive, active)
            elif self.v_cruise_cluster_changed:
              self._touched = False
            self.state = SpeedLimitAssistState.active
          elif self.question_open and self._plus_in_quiet_question:  # FORK(SPEED-LIMIT): limit-0101 - in the sixth second
            self._grace_deadline = 0.

    # DISABLED
    elif self.state == SpeedLimitAssistState.disabled:
      if self.long_enabled and self.enabled:
        # start or reset preActive timer if initially enabled or manual set speed change detected
        if not self.long_enabled_prev or self.v_cruise_cluster_changed:
          self.long_engaged_timer = int(DISABLED_GUARD_PERIOD / DT_MDL)

        elif self.long_engaged_timer <= 0:
          if self._update_non_pcm_long_confirmed_state():
            self.state = SpeedLimitAssistState.active
          # FORK(SPEED-LIMIT): strict - engaging with only a carried limit, or a tunnel's frozen one, is not a prompt.
          elif self._has_speed_limit and (not self.map_strict or (self._speed_limit > 0. and not self._map_limit_frozen)):
            self.state = SpeedLimitAssistState.preActive
            self.pre_active_timer = int(PRE_ACTIVE_GUARD_PERIOD[self.pcm_op_long] / DT_MDL)
          else:
            self.state = SpeedLimitAssistState.inactive
            # FORK(SPEED-LIMIT): the first real limit after engaging still prompts. Not in a tunnel: there the frozen
            # limit must stay the reference, or it would read as new and prompt the moment GPS returns.
            if self.map_strict and not self._map_limit_frozen:
              self._last_nonzero_limit = 0.

    # FORK(SPEED-LIMIT): the confirm grace belongs to the prompt that timed out, i.e. to this inactive spell only
    if self.state != SpeedLimitAssistState.inactive:
      self._grace_deadline = 0.

    enabled = self.state in ENABLED_STATES
    active = self.state in ACTIVE_STATES

    return enabled, active

  def update_events(self, events_sp: EventsSP) -> None:
    if self.state == SpeedLimitAssistState.preActive:
      events_sp.add(EventNameSP.speedLimitPreActive)

    if self.state == SpeedLimitAssistState.pending and self._state_prev != SpeedLimitAssistState.pending:
      events_sp.add(EventNameSP.speedLimitPending)

    if self.is_active:
      if self._state_prev not in ACTIVE_STATES:
        self.update_active_event(events_sp)

      # FORK(SPEED-LIMIT): strict - the same limit coming back after a junction gap is not a new one, so no chime.
      elif self.map_strict:
        if self.speed_limit_changed:
          self.update_active_event(events_sp)

      # only notify if we acquire a valid speed limit
      # do not check has_speed_limit here
      elif self._speed_limit != self.speed_limit_prev:
        if self.speed_limit_prev <= 0:
          self.update_active_event(events_sp)
        elif self.speed_limit_prev > 0 and self._speed_limit > 0:
          self.update_active_event(events_sp)

  def update(self, long_enabled: bool, long_override: bool, v_ego: float, a_ego: float, v_cruise_cluster: float, speed_limit: float,
             speed_limit_final_last: float, has_speed_limit: bool, distance: float, events_sp: EventsSP,
             map_limit_frozen: bool = False, limit_waits: bool = False) -> None:
    # FORK(SPEED-LIMIT): SpeedLimitResolver.map_limit_frozen; limit-0101: SpeedLimitChangeHold.holding
    self.long_enabled = long_enabled
    self._map_limit_frozen = map_limit_frozen
    self._limit_waits = limit_waits
    self.v_ego = v_ego
    self.a_ego = a_ego

    self._has_speed_limit = has_speed_limit
    self._speed_limit = speed_limit
    self._speed_limit_final_last = speed_limit_final_last
    self._distance = distance

    self.update_params()
    self.update_calculations(v_cruise_cluster)

    self._state_prev = self.state
    if self.pcm_op_long:
      self._now_presses.clear()  # FORK(SPEED-LIMIT): push9 - only the non-PCM flow takes a 'now' press
      self._now_arm = None       # FORK(SPEED-LIMIT): sla-flash - nor an arm (card never takes one on a PCM car)
      self.is_enabled, self.is_active = self.update_state_machine_pcm_op_long()
    else:
      self.is_enabled, self.is_active = self.update_state_machine_non_pcm_long()

    self.update_events(events_sp)

    # FORK(SPEED-LIMIT): sla-flash - the key card may take as a 'now' arm on its next frames, with every guard push9's
    # press had: non-PCM, long control engaged this frame and the one before (a '-' that engages is the engagement),
    # Speed Limit Assist on, in active or inactive (preActive is the prompt's own). Before the *_prev bookkeeping.
    offer_ok = not self.pcm_op_long and self.long_enabled and self.long_enabled_prev and self.enabled and \
      self.state in (SpeedLimitAssistState.active, SpeedLimitAssistState.inactive)
    # limit-1227: one thing at a time - no offer for the next limit while this one is still being asked for, nor for a
    # moment after one was taken
    if not self.now_confirm.armed and (self.question_open or time.monotonic() < self._quiet_until):
      offer_ok = False
    self.now_offer = self.now_confirm.offer(self.v_cruise_cluster_conv) if offer_ok else (0, 0, 0)
    self._now_offer_arm = self.now_confirm.arm_seq if self.now_offer[0] and self.now_confirm.armed else None
    self._ask_prev, self.ask, self._ask_t = self.ask, self._asked(), time.monotonic()  # FORK(SPEED-LIMIT): limit-1227
    if self._question_stale:  # limit-0101: no press made up to now is an answer any more, also should the map go back
      self._plus_saw = self._minus_saw = self._plus_release_saw = self._minus_release_saw = 0
    self._update_flash()

    # Update change tracking variables
    # FORK(SPEED-LIMIT): after the state machine and events, so a change is visible for exactly one frame.
    if self._speed_limit > 0.:
      self._last_nonzero_limit = self._speed_limit
    elif not self._has_speed_limit:
      self._last_nonzero_limit = 0.  # the resolver dropped the carried limit: the next tagged road prompts, same number or not
    self.speed_limit_prev = self._speed_limit
    self.v_cruise_cluster_prev = self.v_cruise_cluster
    self.long_enabled_prev = self.long_enabled
    self.prev_target_set_speed_conv = self.target_set_speed_conv
    self.prev_v_cruise_cluster_conv = self.v_cruise_cluster_conv
    self.prev_speed_limit_final_last_conv = self.speed_limit_final_last_conv

    self.output_v_target = self.get_v_target_from_control()
    self.output_a_target = self.get_a_target_from_control()

    self.frame += 1
