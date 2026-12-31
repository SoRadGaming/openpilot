"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
from dataclasses import dataclass

import numpy as np

from openpilot.cereal import custom
from opendbc.car.structs import car
from opendbc.car import structs
from openpilot.common.constants import CV
from openpilot.common.params import Params
from openpilot.sunnypilot.selfdrive.car.intelligent_cruise_button_management.helpers import get_minimum_set_speed
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.now_confirm import set_speed_shown  # FORK(SPEED-LIMIT)
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.speed_limit_assist import ACTIVE_STATES as SLA_ACTIVE_STATES, \
  QUIET_PLUS_STEPS  # FORK(SPEED-LIMIT): limit-0101
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.helpers import compare_cluster_target

ButtonType = car.CarState.ButtonEvent.Type
SpeedLimitAssistState = custom.LongitudinalPlanSP.SpeedLimit.AssistState

CRUISE_BUTTON_TIMER = {ButtonType.decelCruise: 0, ButtonType.accelCruise: 0,
                       ButtonType.setCruise: 0, ButtonType.resumeCruise: 0,
                       ButtonType.cancel: 0, ButtonType.mainCruise: 0}

V_CRUISE_MIN = 8
V_CRUISE_MAX = 145
V_CRUISE_UNSET = 255
# FORK(SPEED-LIMIT): sla-flash - a press's first action: a short press's release (button timer <= this) or a long
# press's first long-press step (== this). cruise.CRUISE_LONG_PRESS, which cruise.py cannot be imported for here (it
# imports this module); test_speed_limit_now_confirm asserts the two are equal.
NOW_FIRST_ACTION_FRAMES = 50
# FORK(SPEED-LIMIT): limit-1227
KEY_OF_BUTTON = {ButtonType.accelCruise: 1, ButtonType.decelCruise: -1}
SAME_KEY_QUIET_FRAMES = 100   # card frames: for 1 s after a press has set a limit, the same key does nothing
REPORT_FRAMES = 20            # ... : a press card has just taken at 'now' is on a plan again within this (0.05-0.1 s)


@dataclass
class KeyPress:
  """FORK(SPEED-LIMIT): limit-1227. One press of '+' or '-', and what it is for. That is settled when the key goes down
  (VCruiseHelperSP.speed_limit_key_down): a press takes the number the driver saw then, or nothing."""
  frame: int              # the card frame the key went down on
  saw: int = 0            # the set speed this key would have given (display units); 0: an ordinary press
  question: bool = False  # ... for a limit already in force (the prompt and the second after it), not a coming one
  wrong: bool = False     # the other key of such a question: it may lower the set speed, never raise it
  spent: bool = False     # the rest of this press does nothing
  asked: bool = False     # the planner takes this one, for the limit in force, as it is let go


def write_speed_limit_now(CS_SP, vch: 'VCruiseHelperSP') -> None:
  """FORK(SPEED-LIMIT): sla-flash. card's report of the presses it took as a 'now' arm (VCruiseHelperSP.now_consumed_*)
  onto the CarStateSP capnp builder card publishes (carStateSP.speedLimitNow), for plannerd to arm exactly those."""
  n = CS_SP.speedLimitNow
  n.consumedSeq = int(vch.now_consumed_seq) & 0xFFFFFFFF
  n.consumedLimit = max(0, min(0xFFFF, int(vch.now_consumed_limit)))
  n.consumedPlus = bool(vch.now_consumed_plus)


def update_manual_button_timers(CS: car.CarState, button_timers: dict[car.CarState.ButtonEvent.Type, int]) -> None:
  # increment timer for buttons still pressed
  for k in button_timers:
    if button_timers[k] > 0:
      button_timers[k] += 1

  for b in CS.buttonEvents:
    if b.type.raw in button_timers:
      # Start/end timer and store current state on change of button pressed
      button_timers[b.type.raw] = 1 if b.pressed else 0


class VCruiseHelperSP:
  def __init__(self, CP: structs.CarParams, CP_SP: structs.CarParamsSP) -> None:
    self.CP = CP
    self.CP_SP = CP_SP
    self.v_cruise_kph = V_CRUISE_UNSET
    self.v_cruise_cluster_kph = V_CRUISE_UNSET
    self.params = Params()
    self.v_cruise_min = 0
    self.enabled_prev = False

    self.custom_acc_enabled = self.params.get_bool("CustomAccIncrementsEnabled")
    self.short_increment = self.params.get("CustomAccShortPressIncrement", return_default=True)
    self.long_increment = self.params.get("CustomAccLongPressIncrement", return_default=True)

    self.enable_button_timers = CRUISE_BUTTON_TIMER

    # Speed Limit Assist
    self.sla_state = SpeedLimitAssistState.disabled
    self.prev_sla_state = SpeedLimitAssistState.disabled
    self.has_speed_limit = False
    self.speed_limit_final_last = 0.
    self.speed_limit_final_last_kph = 0.
    self.prev_speed_limit_final_last_kph = 0.
    self.req_plus = False
    self.req_minus = False
    # FORK(SPEED-LIMIT): the second after the confirm prompt's 5 s, in which its key still counts. Card frames since the
    # planner's prompt timed out (-1: none to speak of), and the limit that prompt asked about.
    self._sla_state_seen = SpeedLimitAssistState.disabled
    self._sla_grace_frames = -1
    self._sla_grace_limit_kph = 0.
    self._sla_frame = 0                           # card frames, to tell one press from the next
    # FORK(SPEED-LIMIT): sla-flash - a '+'/'-' press while a coming limit is 'now' arms that limit and moves nothing
    # (speed_limit/now_confirm.py). The plan's offer, and what card took, reported to the planner on carStateSP.
    self._now_key = 0                             # the plan's nowKey: +1 '+', -1 '-', 0 none
    self._now_limit = 0                           # ... the limit that press arms (display units)
    # FORK(SPEED-LIMIT): limit-1227 - the rest of what the plan says, and the presses
    self._sla_metric = True
    self._now_target = 0                          # the set speed nowLimit gives
    self._ask_key = 0                             # the key in the box, before and after the sign ...
    self._ask_target = 0                          # ... and its number
    self._quiet = 0                               # why the dash does not flash an open question (flashQuiet)
    self._armed = 0                               # the limit the planner holds a press for ...
    self._armed_before = 0                        # ... on the card frame before
    self._presses: dict = {}                      # the last KeyPress of each button
    self._report_frame = -1000                    # when card last took a press at 'now' and no plan has shown it yet
    self._took_frame = -1000                      # when card last left a press to the planner, there or in the prompt;
    #                                               for one held in the prompt, when it was let go
    self._set_key, self._set_frame = 0, -1000     # the last limit a press has set: the key's way, and when
    self._wrote_frame = -1000                     # when a limit last became the set speed, by a press or by itself
    self.now_consumed_seq = 0                     # card -> planner (CarStateSP.speedLimitNow): presses taken so far ...
    self.now_consumed_limit = 0                   # ... the latest one's limit (display units) ...
    self.now_consumed_plus = False                # ... and its key

  def read_custom_set_speed_params(self) -> None:
    self.custom_acc_enabled = self.params.get_bool("CustomAccIncrementsEnabled")
    self.short_increment = self.params.get("CustomAccShortPressIncrement", return_default=True)
    self.long_increment = self.params.get("CustomAccLongPressIncrement", return_default=True)

  def update_v_cruise_delta(self, long_press: bool, v_cruise_delta: float) -> tuple[bool, float]:
    if not self.custom_acc_enabled:
      v_cruise_delta = v_cruise_delta * (5 if long_press else 1)
      return long_press, v_cruise_delta

    # Apply user-specified multipliers to the base increment
    short_increment = np.clip(self.short_increment, 1, 10)
    long_increment = np.clip(self.long_increment, 1, 10)

    actual_increment = long_increment if long_press else short_increment
    round_to_nearest = actual_increment in (5, 10)
    v_cruise_delta = v_cruise_delta * actual_increment

    return round_to_nearest, v_cruise_delta

  def get_minimum_set_speed(self, is_metric: bool) -> None:
    if self.CP_SP.pcmCruiseSpeed:
      self.v_cruise_min = V_CRUISE_MIN
      return

    self.v_cruise_min = get_minimum_set_speed(is_metric)

  def update_enabled_state(self, CS: car.CarState, enabled: bool) -> bool:
    # special enabled state for non pcmCruiseSpeed, unchanged for non pcmCruise
    if not self.CP_SP.pcmCruiseSpeed:
      update_manual_button_timers(CS, self.enable_button_timers)
      button_pressed = any(self.enable_button_timers[k] > 0 for k in self.enable_button_timers)

      if enabled and not self.enabled_prev:
        self.enabled_prev = not button_pressed
        enabled = False
      elif not enabled:
        self.enabled_prev = enabled

      return enabled and self.enabled_prev

    return enabled

  def update_speed_limit_assist(self, is_metric, LP_SP: custom.LongitudinalPlanSP, plan_alive: bool = True) -> None:
    """FORK(SPEED-LIMIT): `plan_alive` (card's sm.alive['longitudinalPlanSP']): a plan no longer arriving offers no
    'now' arm (sla-flash)."""
    resolver = LP_SP.speedLimit.resolver
    self.has_speed_limit = resolver.speedLimitValid or resolver.speedLimitLastValid
    self.speed_limit_final_last = LP_SP.speedLimit.resolver.speedLimitFinalLast
    self.speed_limit_final_last_kph = self.speed_limit_final_last * CV.MS_TO_KPH
    self.sla_state = LP_SP.speedLimit.assist.state
    self.req_plus, self.req_minus = compare_cluster_target(self.v_cruise_cluster_kph * CV.KPH_TO_MS,
                                                           self.speed_limit_final_last, is_metric)

    # FORK(SPEED-LIMIT): the confirm grace. preActive -> inactive is the prompt timing out (the non-PCM planner
    # leaves preActive otherwise only for active or disabled); it lasts while the planner stays inactive on that limit.
    if self.sla_state == SpeedLimitAssistState.inactive and self._sla_state_seen == SpeedLimitAssistState.preActive:
      self._sla_grace_frames = 0
      self._sla_grace_limit_kph = self.speed_limit_final_last_kph
    elif self._sla_grace_frames >= 0:
      same = self.sla_state == SpeedLimitAssistState.inactive and self.speed_limit_final_last_kph == self._sla_grace_limit_kph
      self._sla_grace_frames = self._sla_grace_frames + 1 if same else -1
    self._sla_state_seen = self.sla_state
    self._sla_frame += 1
    # FORK(SPEED-LIMIT): sla-flash - the key the planner offers as a 'now' arm, with every SLA guard applied; limit-1227 -
    # what it asks for and what it holds (a plan without the fields - a test's stand-in - has none of it)
    assist = LP_SP.speedLimit.assist
    now_key, now_limit, now_target, ask_key, ask_target, armed, quiet = \
      (int(getattr(assist, f, 0) or 0) if plan_alive else 0 for f in
       ('nowKey', 'nowLimit', 'nowTarget', 'askKey', 'askTarget', 'armedLimit', 'flashQuiet'))
    self._now_key, self._now_limit, self._now_target = now_key, now_limit, now_target
    self._ask_key, self._ask_target, self._quiet = ask_key, ask_target, quiet
    self._armed_before, self._armed = self._armed, armed
    if armed or now_key == 0:               # the plan holds the press, or no longer offers its key: then it never will
      self._report_frame = -1000
    self._sla_metric = bool(is_metric)
    if self._question_stale:                # limit-0101: a press made for the old number is over
      for p in self._presses.values():
        if p.saw != 0:
          p.spent, p.asked = True, False

  @property
  def update_speed_limit_final_last_changed(self) -> bool:
    return self.has_speed_limit and bool(self.speed_limit_final_last_kph != self.prev_speed_limit_final_last_kph)

  # ---- FORK(SPEED-LIMIT): limit-1227 - what a press is for, settled as its key goes down
  @property
  def _question_open(self) -> bool:
    """The box asks for the limit in force (all 6 s of it), not for a coming one: the planner offers no nowKey then."""
    return self._ask_key != 0 and self._now_key == 0

  @property
  def _question_stale(self) -> bool:
    """limit-0101: ... but the map is on another limit already, which counts within a second. No box shows, and the key it
    asked for does nothing: not the old number, not a step (under the gas a '-' would jump up to the speed driven)."""
    return self._question_open and self._ask_target == 0

  @property
  def _plus_steps(self) -> bool:
    """limit-0101: a 'press -' question that is quiet because cruise came on a moment ago, or because he drives far above the
    limit. '+' is an ordinary step in it and ends it (SpeedLimitAssist._plus_in_quiet_question). In every other one it is
    dead: the dash flashes a lower number there, and up is never the answer to that."""
    return self._question_open and self._ask_key < 0 and self._quiet in QUIET_PLUS_STEPS

  def _held_key(self) -> int:
    """The key of the press the planner holds for the coming limit (+1, -1), 0: none. Card's own report counts until a
    plan can have shown it, or no longer offers that key (the limit has begun, or 'now' is over)."""
    if self._armed > 0 and self._now_key != 0:
      return self._now_key
    if self._armed > 0 or self._sla_frame - self._report_frame <= REPORT_FRAMES:
      return 1 if self.now_consumed_plus else -1
    return 0

  def speed_limit_key_down(self, button_type: car.CarState.ButtonEvent.Type) -> None:
    """cruise.py calls this on the frame '+' or '-' goes down. Non-PCM cruise only, as everything below."""
    key = KEY_OF_BUTTON.get(button_type, 0)
    if self.CP.pcmCruise or key == 0:
      return
    p = self._presses[button_type] = KeyPress(self._sla_frame)
    held = self._held_key()
    if held:
      if key == held:
        p.saw = self._now_target          # his own key again: nothing moves until the sign
      else:
        p.spent = True                    # the other key cancels (the planner sees it go down): that is all it does
        self._report_frame = -1000
    elif key == self._set_key and self._sla_frame - self._set_frame <= SAME_KEY_QUIET_FRAMES and key != self._ask_key:
      p.spent = True                      # a double press: the first one has just set the limit
    elif self._ask_key != 0:
      p.question = self._question_open
      if key == self._ask_key:
        p.saw = self._ask_target
        p.spent = self._question_stale
      else:
        p.wrong = p.question and not self._plus_steps   # before the sign the other key is an ordinary one
    elif key == self._now_key:
      p.saw = self._now_target            # the set speed goes up by itself at the sign; an early '+' is held all the same

  def speed_limit_key_up(self, button_type: car.CarState.ButtonEvent.Type) -> None:
    """... and on the frame it is let go. The planner takes a long press then too, up to 0.5 s after its last step here."""
    p = self._presses.get(button_type)
    if p is not None and p.asked:
      self._took_frame = self._sla_frame

  def _press(self, button_type: car.CarState.ButtonEvent.Type, held_frames: int) -> KeyPress:
    """The press that went down `held_frames` ago."""
    frame = self._sla_frame - max(held_frames, 0)
    p = self._presses.get(button_type)
    if p is None or p.frame != frame:     # it went down before anything here was listening: an ordinary press
      p = self._presses[button_type] = KeyPress(frame)
    return p

  def _limit_set(self, v_cruise_kph_prev: float) -> None:
    """A press has just set a limit, `v_cruise_kph_prev` the set speed before: its key does nothing more for 1 s, and a
    press of it that is still down is over."""
    if self.v_cruise_kph == v_cruise_kph_prev:
      return
    self._set_key, self._set_frame = 1 if self.v_cruise_kph > v_cruise_kph_prev else -1, self._sla_frame
    for button_type, key in KEY_OF_BUTTON.items():
      if key == self._set_key and button_type in self._presses:
        self._presses[button_type].spent = True

  def update_speed_limit_assist_pre_active_confirmed(self, button_type: car.CarState.ButtonEvent.Type,
                                                     held_frames: int = 0) -> bool:
    """True: the press moves no set speed of its own. cruise.py calls this on a short press's release and on each
    long-press step. FORK(SPEED-LIMIT): `held_frames` is how many frames ago the button went down (cruise.py's button
    timer). limit-1227: in this order -
      - a press that is spent (KeyPress): nothing;
      - inside the prompt, the asked-for key: the planner sets the limit on its release, if it went down on that number;
      - in the second after it: card sets the limit itself, by the same rule (_sla_grace_confirm);
      - at 'now': the press is taken and reported (_sla_now_consume);
      - the number it went down on is gone meanwhile: nothing."""
    asked = (button_type == ButtonType.decelCruise and self.req_minus) or (button_type == ButtonType.accelCruise and self.req_plus)
    in_prompt = self.sla_state == SpeedLimitAssistState.preActive or self.prev_sla_state == SpeedLimitAssistState.preActive
    if self.CP.pcmCruise:
      return bool(in_prompt and asked)

    p = self._press(button_type, held_frames)
    if p.spent:
      return True

    if in_prompt and asked:
      p.spent = p.saw != self._ask_target or self._question_stale
      p.asked = not p.spent
      if p.asked:
        self._took_frame = self._sla_frame
      return True

    if self._sla_grace_frames >= 0 and asked:
      if p.saw != 0 and p.saw == set_speed_shown(self.speed_limit_final_last, is_metric=self._sla_metric,
                                                 pcm_cruise_speed=self.CP_SP.pcmCruiseSpeed):
        self._sla_grace_confirm(p)
        return True
      if p.question or self._question_open:
        p.spent = True
        return True

    # FORK(SPEED-LIMIT): sla-flash - never inside the prompt: a press there is the prompt's own, either way
    if not in_prompt and self._sla_now_consume(button_type, held_frames, p):
      return True

    p.spent = p.saw != 0
    return p.spent

  def _sla_now_consume(self, button_type: car.CarState.ButtonEvent.Type, held_frames: int, p: KeyPress) -> bool:
    """FORK(SPEED-LIMIT): sla-flash. The press 'now' takes: its first action (a short press's release, a long press's
    first long-press step) on the key the plan offers (nowKey) while the plan is still arriving. It is swallowed - the
    set speed does not move - and reported to the planner (now_consumed_*), which arms the coming limit; the limit is
    then set once, when it comes into force. The rest of the press is swallowed with it. A walk whose first step came
    before 'now', a press the other way, and every press with nowKey 0 are ordinary. Non-PCM cruise only (the planner
    never offers a key on a PCM car either). limit-1227: a press that went down on another number, or before there was
    one, is swallowed and books nothing."""
    if held_frames > NOW_FIRST_ACTION_FRAMES or self._now_limit <= 0:
      return False
    key = KEY_OF_BUTTON.get(button_type, 0)
    if key == 0 or key != self._now_key:
      return False
    p.spent = True
    if p.saw == self._now_target:
      self.now_consumed_seq = (self.now_consumed_seq + 1) & 0xFFFFFFFF
      self.now_consumed_limit, self.now_consumed_plus = self._now_limit, key > 0
      self._took_frame = self._sla_frame
      if not self._armed:
        self._report_frame = self._sla_frame
    return True

  def _sla_grace_confirm(self, p: KeyPress) -> None:
    """FORK(SPEED-LIMIT): a press confirmed in the second after the prompt - on its release, or on its first long-press
    step if held. Set the limit here, as update_speed_limit_assist_v_cruise_non_pcm() does once the planner goes active:
    inside the prompt the planner confirms first, but after the timeout it confirms on this, the set speed now matching
    the limit (speed_limit_assist.py), so card does not depend on the planner's 20 Hz view of the button agreeing to the
    frame. The rest of this press stays swallowed, so a held button cannot walk the set speed on past the limit it has
    just confirmed."""
    before = self.v_cruise_kph
    self.v_cruise_kph = np.clip(round(self.speed_limit_final_last_kph, 1), self.v_cruise_min, V_CRUISE_MAX)
    self._sla_grace_frames = -1
    self._wrote_frame = self._sla_frame
    p.spent = True
    self._limit_set(before)

  def update_speed_limit_assist_pre_active_raise_blocked(self, button_type: car.CarState.ButtonEvent.Type,
                                                         v_cruise_kph_prev: float) -> bool:
    """FORK(SPEED-LIMIT): True when a press the OTHER way while the 'press + (or -) to confirm' prompt is up would RAISE
    the set speed; cruise.py then keeps the set speed it had. '-' with the gas down took the set speed UP to vEgo
    (route 114, 50 -> 72.5 km/h, still asking for '+'), and '+' during a '-' prompt raises it. A wrong-way press that
    lowers the set speed (115: '-', 60 -> 59), or leaves it, works as always, so the driver can always slow down. Neither
    confirms (the planner takes only the asked-for button), so the prompt stays until the right press or its timeout.
    The asked-for press is update_speed_limit_assist_pre_active_confirmed()'s, as upstream. Non-PCM cruise only: that
    prompt's flow (PCM long asks for a set speed instead). limit-1227: for all 6 s the box is up, and for the whole of a
    press that began (or ran) inside them, however long it is held. limit-0101: not a '+' where _plus_steps."""
    if self.CP.pcmCruise or self.v_cruise_kph <= v_cruise_kph_prev:
      return False
    p = self._presses.get(button_type)
    if p is not None and p.wrong:
      return True
    if button_type == ButtonType.accelCruise and self._plus_steps:
      return False
    if SpeedLimitAssistState.preActive not in (self.sla_state, self.prev_sla_state) and not self._question_open:
      return False
    wrong_way = (button_type == ButtonType.decelCruise and self.req_plus) or \
                (button_type == ButtonType.accelCruise and self.req_minus)
    if wrong_way and p is not None:
      p.wrong = True
    return bool(wrong_way)

  def update_speed_limit_assist_v_cruise_non_pcm(self) -> None:
    changed = self.update_speed_limit_final_last_changed
    # FORK(SPEED-LIMIT): limit-1227 - for a frame or two after a limit became the set speed the planner still has the old
    # one: active, inactive, active. That sets nothing again - a step made in between went back up after a '-'
    echo = self.prev_sla_state == SpeedLimitAssistState.inactive and not changed and \
      self._sla_frame - self._wrote_frame <= REPORT_FRAMES
    if self.sla_state in SLA_ACTIVE_STATES and (self.prev_sla_state not in SLA_ACTIVE_STATES or changed) and not echo:
      before = self.v_cruise_kph
      self.v_cruise_kph = np.clip(round(self.speed_limit_final_last_kph, 1), self.v_cruise_min, V_CRUISE_MAX)
      # FORK(SPEED-LIMIT): limit-1227 - a press took this one: held since 'now', or let go a moment ago (in the prompt also
      # longer ago, when the plan is late). Not a set speed that was this limit already and is only written exactly now
      # (72.8 to 72.4 km/h, both 45 mph): the limit went back to it, or it was stepped there by hand
      self._wrote_frame = self._sla_frame
      moved = round(abs(self.v_cruise_kph - before) * (1. if self._sla_metric else CV.KPH_TO_MPH), 1)
      if self._armed_before or self._sla_frame - self._took_frame <= REPORT_FRAMES or \
         (self.prev_sla_state == SpeedLimitAssistState.preActive and moved >= 1.):
        self._limit_set(before)

    self.prev_sla_state = self.sla_state
    self.prev_speed_limit_final_last_kph = self.speed_limit_final_last_kph
