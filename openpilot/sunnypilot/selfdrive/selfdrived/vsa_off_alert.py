"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU) push20: the driver's VSA OFF switch, said calmly (owner decision 2026-11-18, option A).

carState.espDisabled (0x1A4 ESP_DISABLED, the VSA OFF lamp) raises upstream's espDisabled: SOFT_DISABLE with "TAKE CONTROL
IMMEDIATELY / Electronic Stability Control Disabled", the looped warningSoft, VisualAlert.steerRequired (which the
EPS-LKAS board turns into the dash's Steering Required lamp and a chime, through 0x500 STEERING_REQUIRED), the red
warningImmediateSystem for the last half second, then NO_ENTRY. On route 191 the driver pressed VSA OFF at a red light with
only MADS engaged and got all of it, then two refuse sounds trying to turn lane keeping back on.

ONLY THE CONFIRMED SWITCH. opendbc's vsa_switch.py sets carStateSP.vsaOffSwitch only when ESP_DISABLED rose while the
SCM's VSA button was held (a second ECU) with no VSA fault indication this drive. Everything calm here acts only on
frames with upstream's espDisabled in `events` AND that flag; an unconfirmed ESP_DISABLED is push19's frame for frame.

A FAULT DURING AN EPISODE. vsa_switch.py drops the flag at once on any fault indication (or a VSA silence, or its own
error) while ESP_DISABLED is still set, and never confirms again that drive. From that frame upstream's espDisabled
alerts are back, and the end state is push19's: a paused MADS is disabled - not left paused, so it never resumes by
itself - with vsaOffFault, push19's own words, sound and visual ("TAKE CONTROL IMMEDIATELY / Electronic Stability Control
Disabled", the alert upstream's espDisabled ends its soft disable on). The calm texts come off the screen. With
openpilot still soft-disabling, upstream's soft disable just carries on, as in push19, and MADS ends with it. No calm
presentation again until ESP_DISABLED has cleared. brake320 latches in opendbc on the same fault.

carStateSP CAN BE A FRAME AHEAD. selfdrived takes carState with recv_one (the oldest queued) and carStateSP with
sm.update(0) (the newest); card sends carStateSP first, so a carStateSP newer than the carState being processed means
selfdrived is behind. When VSA comes back on the flag clears two fresh 0x1A4 frames after carState.espDisabled, so a
newer carStateSP can show the flag gone beside an older espDisabled - which is not a fault. While carStateSP is ahead
(selfdrived compares logMonoTime: sp_ahead) a drop of the flag waits, at most AHEAD_HOLD_FRAMES, for the carState it
belongs to. A rise is taken at once.

WHAT STAYS. espDisabled stays in `events`, the only list selfdrived's state machine reads: openpilot still soft-disables
over 3 s, comes back if VSA is switched on inside them, and refuses entry while VSA is off - upstream's semantics, and
the owner's choice. Nothing is spoofed on any bus.

WHAT CHANGES (the SP events, EVENTS_SP):
  * vsaOffSwitch carries the texts: SOFT_DISABLE "openpilot will disengage / VSA switched off" (userPrompt, mid size, one
    prompt, no visual, no escalation), NO_ENTRY "VSA Off: Turn VSA On to Engage" (the refuse sound per press, as
    upstream), PERMANENT "VSA Off" - a silent banner while VSA stays off. adjust_alerts() drops upstream's espDisabled
    alerts on those frames, and ends any already in the AlertManager (one made on a frame before the flag arrived must
    not run on for its 2 s).
  * silentVsaOff pauses MADS instead of disabling it (mads.py; on GEARS_ALLOW_PAUSED_SILENT, the silentDoorOpen
    pattern), and keeps it paused without a silent-resume attempt per frame; MADS resumes by itself when VSA is on.
  * vsaOffAnnounce: the one prompt when MADS was engaged and openpilot was not (MADS pauses with no alert of its own).
  * vsaOffDisengaged: one disengage chime when openpilot's soft disable over the switch has run out.
  * vsaOffFault: the fault ending above.
So the driver hears one prompt and, if openpilot was engaged, one disengage chime; the board gets no
STEERING_REQUIRED, so no lamp and no chime from it. ONE PROMPT holds against the AlertManager too: it keeps an alert for
its whole duration and shows it again when a higher-priority one ends, and soundd plays whenever alertSound changes - so
on route 191 the 3 s prompt came back after the LKAS press's disengage, and a press's refuse after the next press's
disengage. adjust_alerts() takes the episode's one-shot alerts (ONE_SHOT) off when a new sounding alert arrives, and
when the episode ends. Each sound then belongs to a press or an event.
"""
from openpilot.cereal import log, custom
from openpilot.common.realtime import DT_CTRL
from openpilot.sunnypilot.selfdrive.selfdrived.events import ET, AudibleAlert

EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName
State = log.SelfdriveState.OpenpilotState

ANNOUNCE_FRAMES = int(0.1 / DT_CTRL)     # frames vsaOffAnnounce is raised; its alert then runs its duration
DISENGAGED_FRAMES = int(0.1 / DT_CTRL)   # the same for vsaOffDisengaged
AHEAD_HOLD_FRAMES = int(0.5 / DT_CTRL)   # the longest a drop of the flag waits while carStateSP is ahead of carState

# upstream's espDisabled alerts. soft_disable_alert()'s ImmediateDisableAlert (its last half second) is made under the
# SOFT_DISABLE type too, so it carries "espDisabled/softDisable" as well.
REPLACES = ("espDisabled/softDisable", "espDisabled/noEntry")
# the episode's alerts that are raised once and then run their 2-3 s: shown once, never brought back by the AlertManager
ONE_SHOT = ("vsaOffAnnounce/permanent", "vsaOffDisengaged/permanent", "vsaOffSwitch/noEntry")


def sp_ahead(sm, car_state_mono_time: int) -> bool:
  """selfdrived: is the carStateSP in `sm` from a later card frame than the carState being processed? card creates
  carStateSP before carState on each frame, so a newer carStateSP has a larger logMonoTime. Never raises (False)."""
  try:
    return int(sm.logMonoTime['carStateSP']) > int(car_state_mono_time)
  except Exception:
    return False


def _end(am, frame: int, types) -> None:
  for t in types:
    entry = am.alerts.get(t)
    if entry is not None and entry.active(frame):
      entry.end_frame = -1


class VsaOffAlert:
  def __init__(self):
    self.switch = False             # this frame: upstream's espDisabled is raised AND carStateSP.vsaOffSwitch
    self.fault_end = False          # an episode ended by the flag dropping with VSA still off; until ESP_DISABLED clears
    self._episode = False
    self._ended = False             # this frame: an episode ended, either way
    self._announce_left = 0
    self._disengaged_left = 0
    self._soft_disabling = False    # last frame: openpilot soft-disabling over the switch
    self._flag = False              # the flag as used on the last frame
    self._ahead_held = 0            # frames a drop of the flag has waited for carState

  def update(self, events, cs_sp, ss_state, soft_disable_timer: int, enabled: bool, mads_enabled: bool,
             sp_ahead: bool = False) -> list[int]:
    """One selfdrived frame, after the car events. Returns the EventNameSP to add; never edits `events`.

    events: selfdrived's Events. cs_sp: carStateSP. ss_state / soft_disable_timer: selfdrived's state machine as the
    last frame left it. enabled / mads_enabled: openpilot / MADS enabled as of the last frame. sp_ahead: cs_sp is from a
    later card frame than this frame's carState (sp_ahead() above).
    """
    try:
      raw = bool(getattr(cs_sp, "vsaOffSwitch", False))
    except Exception:
      raw = False
    if raw or not sp_ahead:
      flag, self._ahead_held = raw, 0
    elif self._flag and self._ahead_held < AHEAD_HOLD_FRAMES:
      flag, self._ahead_held = True, self._ahead_held + 1
    else:
      flag = False
    self._flag = flag

    esp = events.has(EventName.espDisabled)
    if not esp:
      self.fault_end = False
    self.switch = esp and flag and not self.fault_end
    self._ended = self._episode and not self.switch

    out: list[int] = []
    if self.switch:
      out += [EventNameSP.vsaOffSwitch, EventNameSP.silentVsaOff]
      if not self._episode:
        self._episode = True
        if mads_enabled and not enabled:
          self._announce_left = ANNOUNCE_FRAMES
      # openpilot's soft disable over the switch ran out on the last frame (a user or immediate disable leaves time on
      # the timer, and brings its own sound)
      if self._soft_disabling and ss_state == State.disabled and soft_disable_timer <= 0:
        self._disengaged_left = DISENGAGED_FRAMES
    else:
      if self._ended and esp:
        # the flag dropped with VSA still off: vsa_switch.py saw a fault indication (or a VSA silence, or failed)
        self.fault_end = True
      self._episode = False
      self._announce_left = 0
      self._disengaged_left = 0
    self._soft_disabling = self.switch and ss_state == State.softDisabling

    if self._announce_left > 0:
      self._announce_left -= 1
      out.append(EventNameSP.vsaOffAnnounce)
    if self._disengaged_left > 0:
      self._disengaged_left -= 1
      out.append(EventNameSP.vsaOffDisengaged)
    # push19's end state after a fault: MADS, paused by the switch, disabled. Only while it is still enabled with
    # openpilot off (so paused: the switch's pause), and not when something else already disables it this frame
    # (accFaulted, with its own VSA text)
    if self.fault_end and mads_enabled and not enabled and not events.contains(ET.IMMEDIATE_DISABLE):
      out.append(EventNameSP.vsaOffFault)
    return out

  def adjust_alerts(self, alerts: list, alerts_sp: list, am, frame: int) -> tuple[list, list]:
    """selfdrived's update_alerts(), between create_alerts and AM.add_many: upstream's espDisabled alerts out while the
    switch is confirmed, including any already in the AlertManager; the episode's one-shot alerts off when it ends, and
    when a new sounding alert arrives."""
    if self._ended:
      _end(am, frame, ONE_SHOT)
    if not self.switch:
      return alerts, alerts_sp
    _end(am, frame, REPLACES)
    alerts = [a for a in alerts if a.alert_type not in REPLACES]
    now = alerts + alerts_sp
    if any(getattr(a, "audible_alert", AudibleAlert.none) != AudibleAlert.none and
           not self._continuing(am, a.alert_type, frame) for a in now):
      keep = {a.alert_type for a in now}
      _end(am, frame, [t for t in ONE_SHOT if t not in keep])
    return alerts, alerts_sp

  @staticmethod
  def _continuing(am, alert_type: str, frame: int) -> bool:
    """The alert was in the AlertManager on the last frame too (not new this frame)."""
    entry = am.alerts.get(alert_type)
    return entry is not None and entry.just_added(frame)
