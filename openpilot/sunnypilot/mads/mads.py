"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""

from openpilot.cereal import log, custom

from opendbc.car import structs
from opendbc.car.hyundai.values import HyundaiFlags
from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP  # FORK(HONDA_ACCORD_9G_AU): stock ACC mode
from openpilot.common.params import Params
from openpilot.common.realtime import DT_CTRL
from openpilot.common.swaglog import cloudlog
from openpilot.sunnypilot.mads.helpers import MadsSteeringModeOnBrake, read_steering_mode_param, MADS_NO_ACC_MAIN_BUTTON
from openpilot.selfdrive.selfdrived.events import ET
from openpilot.sunnypilot.mads.state import StateMachine, GEARS_ALLOW_PAUSED_SILENT

State = custom.ModularAssistiveDrivingSystem.ModularAssistiveDrivingSystemState
ButtonType = structs.CarState.ButtonEvent.Type
EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName
GearShifter = structs.CarState.GearShifter
SafetyModel = structs.CarParams.SafetyModel

SET_SPEED_BUTTONS = (ButtonType.accelCruise, ButtonType.resumeCruise, ButtonType.decelCruise, ButtonType.setCruise)
IGNORED_SAFETY_MODES = (SafetyModel.silent, SafetyModel.noOutput)

# carStateSP.linbusGateway.grantReason, "driver override" -- the LIN-bus gateway has handed
# the wheel back because the driver overpowered it. See cereal/custom.capnp LinbusGateway.
LINBUS_REASON_DRIVER_OVERRIDE = 4

# FORK(LKAS-GATEWAY): how long a driver-override pause waits for the board to say anything at
# all before MADS treats the board as gone. selfdrived runs MADS at 100 Hz, so 300 frames = 3 s.
#
# The pause ends on a NEW 0x70B frame that says the override is over (grantSeq moved), never on
# the old frame going stale: route 121 t=57.40 resumed exactly 0.50 s after the last override
# frame, the 500 ms grantValid window, while the next frame was 2.4 s away. But a board that
# stops talking for good must not leave lateral paused behind dashed lanes for the rest of the
# drive, so after this long without one MADS does what it does for a board that never sent
# 0x70B: no gateway pause, the ordinary resume. Why 3 s:
#   * it is above the 2.4 s gap of the route 121 incident, so that resume waits for the frame;
#   * at 10 Hz it is 30 frames in a row - after the board's Tx-slot fix (EPS-LKAS fix-70b) not
#     a scheduling gap but a board that has stopped. On routes 102-121 (every image before
#     fix-70b), 18 of the 21 gaps over 2 s that followed an override frame were over 3 s anyway
#     (the longest 29 s, route 110), so 5 s would buy little and leave lateral off longer;
#   * the board stays the authority: it drops its override on driver torque alone and does not
#     steer through one, so resuming into an override that is in fact still on costs one
#     paused -> enabled -> paused round trip when its next frame arrives, not torque against
#     the driver.
GATEWAY_SILENT_RESUME_FRAMES = 300

# EMERGENCY TAKEOVER: the driver moved the wheel FAST. This is the tier above the gateway's
# ordinary driver-torque release - that one pauses and comes back by itself, this one turns
# MADS off and waits to be asked again, which is what the driver wants out of a swerve.
#
# Steering rate separates the two cases far better than torque ever did. Pooled over 18
# routes and 7,438 SECONDS of the gateway actually steering:
#
#     |steeringRateDeg|   p50 0   p95 3   p99 10   p99.9 51   MAX 151 deg/s
#     frames at or above 200 deg/s while engaged: ZERO
#
# and over the same logs including manual driving, p99 is 243 and the maximum 840 - so a
# real grab lives an order of magnitude above anything lane keeping has ever produced. 200
# is 1.32x the highest single sample ever recorded under assist, and that sample was one
# frame. Compare that with driver torque, where the engaged distribution and the takeover
# distribution overlap so badly that nine EPS upsets on record range from 7 to 150 counts.
#
# Two frames because one sample at 200 deg/s with nothing either side of it is a decode
# glitch, not a driver. 20 ms costs nothing against a maneuver that sustains hundreds.
#
# FORK(LKAS-GATEWAY): a setting since 2026-09-30. MadsEmergencySteerDisable (default on) turns
# the takeover off entirely; MadsEmergencySteerRate picks the threshold from EMERGENCY_STEER_RATES.
# 150 sits on the single highest sample ever seen under assist, so it can fire on hard lane
# keeping; 250 and 300 need a harder yank. Any other stored value reads as the default, so a
# typo from a backup or the app can never make the takeover hair-trigger or unreachable.
# The frame count is not a setting.
EMERGENCY_STEER_RATE = 200.0   # deg/s, the default
EMERGENCY_STEER_RATES = (150, 200, 250, 300)   # deg/s, the only values MadsEmergencySteerRate may take
EMERGENCY_STEER_FRAMES = 2


def read_emergency_steer_rate(params) -> float:
  """FORK(LKAS-GATEWAY): MadsEmergencySteerRate in deg/s; anything outside EMERGENCY_STEER_RATES is the default."""
  try:
    rate = float(params.get("MadsEmergencySteerRate", return_default=True))
  except (TypeError, ValueError):
    return EMERGENCY_STEER_RATE
  return rate if rate in EMERGENCY_STEER_RATES else EMERGENCY_STEER_RATE


class ModularAssistiveDrivingSystem:
  def __init__(self, selfdrive):
    self.CP = selfdrive.CP
    self.CP_SP = selfdrive.CP_SP
    self.params = selfdrive.params

    self.enabled = False
    self.active = False
    self.available = False
    self._gw_paused = False
    self._gw_grant_seq: int | None = None   # FORK(LKAS-GATEWAY): carStateSP grantSeq as last seen
    self._gw_silent = 0                     # FORK(LKAS-GATEWAY): MADS frames since a new 0x70B frame
    self._fast_steer = 0
    self.lateral_mismatch_counter = 0
    self.allow_always = False
    self.no_main_cruise = False
    self.selfdrive = selfdrive
    self.selfdrive.enabled_prev = False
    self.state_machine = StateMachine(self)
    self.events = self.selfdrive.events
    self.events_sp = self.selfdrive.events_sp
    self.disengage_on_accelerator = Params().get_bool("DisengageOnAccelerator")
    if self.CP.brand == "hyundai":
      if self.CP.flags & (HyundaiFlags.HAS_LDA_BUTTON | HyundaiFlags.CANFD):
        self.allow_always = True
    if self.CP.brand == "tesla":
      self.allow_always = True

    if self.CP.brand in MADS_NO_ACC_MAIN_BUTTON:
      self.no_main_cruise = True

    # read params on init
    self.enabled_toggle = self.params.get_bool("Mads")
    self.main_enabled_toggle = self.params.get_bool("MadsMainCruiseAllowed")
    self.steering_mode_on_brake = read_steering_mode_param(self.CP, self.CP_SP, self.params)
    self.unified_engagement_mode = self.params.get_bool("MadsUnifiedEngagementMode")
    # FORK(LKAS-GATEWAY): the fast-wheel takeover's switch and threshold, re-read every 0.1 s below
    self.emergency_steer_disable = self.params.get_bool("MadsEmergencySteerDisable")
    self.emergency_steer_rate = read_emergency_steer_rate(self.params)
    # FORK(HONDA_ACCORD_9G_AU): stock ACC mode (HondaElesysStockAcc): pcmCruise on a Nidec Honda, so selfdrived follows
    # the car's ACC_STATUS. See update_events() and update().
    self.elesys_stock_acc = self.CP.brand == "honda" and bool(self.CP_SP.flags & HondaFlagsSP.ELESYS_STOCK_ACC)
    self._stock_acc_drop_alerts: list[int] = []
    self._stock_acc_refused = False

  def read_params(self):
    self.main_enabled_toggle = self.params.get_bool("MadsMainCruiseAllowed")
    self.unified_engagement_mode = self.params.get_bool("MadsUnifiedEngagementMode")
    # FORK(LKAS-GATEWAY): selfdrived's params thread calls this every 0.1 s, so both apply without a reboot
    self.emergency_steer_disable = self.params.get_bool("MadsEmergencySteerDisable")
    self.emergency_steer_rate = read_emergency_steer_rate(self.params)

  def pedal_pressed_non_gas_pressed(self, CS: structs.CarState) -> bool:
    # ignore `pedalPressed` events caused by gas presses
    if self.events.has(EventName.pedalPressed) and not (CS.gasPressed and not self.selfdrive.CS_prev.gasPressed and self.disengage_on_accelerator):
      return True

    return False

  def should_silent_lkas_enable(self, CS: structs.CarState) -> bool:
    # FORK(LKAS-GATEWAY): the gateway pause holds until the board lets go, ahead of upstream's guards.
    # The gateway's pause holds for as long as the board reports the driver override, the
    # same way the brake and gear pauses below hold for as long as their cause. Without
    # this, the resume just below the gateway block lifted our pause on the very next frame
    # and the block paused it again: carControl.latActive read 0101... for the whole of
    # every override (route 00000103 t=58.5, 31 s of it). See update_events().
    if self._gw_paused:
      return False

    if self.steering_mode_on_brake == MadsSteeringModeOnBrake.PAUSE and (CS.brakePressed or CS.regenBraking or self.pedal_pressed_non_gas_pressed(CS)):
      return False

    if self.events_sp.contains_in_list(GEARS_ALLOW_PAUSED_SILENT):
      return False

    return True

  def block_unified_engagement_mode(self) -> bool:
    # UEM disabled
    if not self.unified_engagement_mode:
      return True

    # FORK(HONDA_ACCORD_9G_AU) push20: VSA off by the driver's confirmed switch (silentVsaOff). openpilot refuses SET/RES
    # (upstream's espDisabled NO_ENTRY), and the refused press must not arm MADS paused either: lateral would then come
    # on by itself when VSA is back on. As with UEM off; an LKAS press still arms it (vsa_off_alert.py).
    if self.events_sp.has(EventNameSP.silentVsaOff):
      return True

    if self.enabled:
      return True

    if self.selfdrive.enabled and self.selfdrive.enabled_prev:
      return True

    return False

  def get_wrong_car_mode(self, alert_only: bool) -> None:
    if alert_only:
      if self.events.has(EventName.wrongCarMode):
        self.replace_event(EventName.wrongCarMode, EventNameSP.wrongCarModeAlertOnly)
    else:
      self.events.remove(EventName.wrongCarMode)

  def transition_paused_state(self):
    if self.state_machine.state != State.paused:
      self.events_sp.add(EventNameSP.silentLkasDisable)

  def replace_event(self, old_event: int, new_event: int):
    self.events.remove(old_event)
    self.events_sp.add(new_event)

  def data_sample(self):
    # When the safety and selfdrived do not agree on controls_allowed_lateral
    # we want to disengage sunnypilot. However the status from the panda goes through
    # another socket other than the CAN messages and one can arrive earlier than the other.
    # Therefore we allow a mismatch for two samples, then we trigger the disengagement.
    if not self.active or self.selfdrive.enabled:
      self.lateral_mismatch_counter = 0
    elif any(not ps.controlsAllowedLateral for ps in self.selfdrive.sm['pandaStates']
             if ps.safetyModel not in IGNORED_SAFETY_MODES):
      self.lateral_mismatch_counter += 1

  def update_events(self, CS: structs.CarState):
    # FORK(HONDA_ACCORD_9G_AU): stock ACC mode. Stock ACC dropping out by itself disengages openpilot on this frame with
    # upstream's alert: the non-critical speedTooLow below minEnableSpeed + 2 m/s (it lets go at ~22 km/h), the
    # critical cruiseDisabled above (a fault at speed: gas and brake are gone). The strip just below would take that
    # alert away with the event while MADS keeps lateral, so it is put back in update(), after MADS's own state
    # machine has run and cannot read it - the same alert as with MADS off. A drop the driver causes (brake, CANCEL)
    # follows its edge by 0.03 s or more, and openpilot disengages on the edge: by the drop frame it is already off.
    drop = self.elesys_stock_acc and self.enabled and not self.selfdrive.enabled and self.selfdrive.enabled_prev
    self._stock_acc_drop_alerts = [e for e in (EventName.speedTooLow, EventName.cruiseDisabled) if drop and self.events.has(e)]
    # and a stock engagement below minEnableSpeed that openpilot refused keeps its NO_ENTRY alert (see below)
    self._stock_acc_refused = (self.elesys_stock_acc and not self.selfdrive.enabled and
                               self.events.has(EventName.pcmEnable) and self.events.has(EventName.belowEngageSpeed))

    if not self.selfdrive.enabled and self.enabled:
      if CS.standstill:
        if self.events.has(EventName.doorOpen):
          self.replace_event(EventName.doorOpen, EventNameSP.silentDoorOpen)
          self.transition_paused_state()
        if self.events.has(EventName.seatbeltNotLatched):
          self.replace_event(EventName.seatbeltNotLatched, EventNameSP.silentSeatbeltNotLatched)
          self.transition_paused_state()
      if self.events.has(EventName.wrongGear) and (CS.vEgo < 2.5 or CS.gearShifter == GearShifter.reverse):
        self.replace_event(EventName.wrongGear, EventNameSP.silentWrongGear)
        self.transition_paused_state()
      if self.events.has(EventName.reverseGear):
        self.replace_event(EventName.reverseGear, EventNameSP.silentReverseGear)
        self.transition_paused_state()
      if self.events.has(EventName.brakeHold):
        self.replace_event(EventName.brakeHold, EventNameSP.silentBrakeHold)
        self.transition_paused_state()
      if self.events.has(EventName.parkBrake):
        self.replace_event(EventName.parkBrake, EventNameSP.silentParkBrake)
        self.transition_paused_state()
      # FORK(HONDA_ACCORD_9G_AU) push20: the driver's confirmed VSA OFF switch (selfdrived's vsa_off_alert.py raises
      # silentVsaOff beside upstream's espDisabled). Pause, do not disable: upstream's espDisabled SOFT_DISABLE would take
      # MADS to disabled after 3 s with "TAKE CONTROL IMMEDIATELY"; the pause's USER_DISABLE comes first in the state
      # machine, and silentVsaOff on GEARS_ALLOW_PAUSED_SILENT holds it until VSA is on, when MADS resumes by itself.
      # espDisabled is NOT removed: it is the truth in onroadEvents and keeps `engageable` false. Inside this block, so
      # with openpilot engaged MADS follows openpilot's (calm) soft disable and pauses as it ends.
      if self.events_sp.has(EventNameSP.silentVsaOff):
        self.transition_paused_state()

      if self.steering_mode_on_brake == MadsSteeringModeOnBrake.PAUSE:
        if CS.brakePressed or CS.regenBraking or self.pedal_pressed_non_gas_pressed(CS):
          self.transition_paused_state()

      self.events.remove(EventName.preEnableStandstill)
      self.events.remove(EventName.belowEngageSpeed)
      self.events.remove(EventName.speedTooLow)
      self.events.remove(EventName.cruiseDisabled)
      self.events.remove(EventName.manualRestart)
      self.events.remove(EventName.espActive)

    # FORK(HONDA_ACCORD_9G_AU): stock ACC mode. pcmCruise raises belowEngageSpeed (NO_ENTRY) on every frame below
    # minEnableSpeed (19 mph), and upstream strips it only once MADS is on, so MADS could not be switched on below
    # 30 km/h or at a standstill - with openpilot off, or engaged on stock ACC and slowing. Lateral has no cruise
    # speed floor: MADS turns on at any speed, as with the toggle off. openpilot's own refusal is unchanged -
    # selfdrived's state machine has already run on this frame - and its alert comes back in update().
    if self.elesys_stock_acc:
      self.events.remove(EventName.belowEngageSpeed)

    selfdrive_enable_events = self.events.has(EventName.pcmEnable) or self.events.has(EventName.buttonEnable)
    set_speed_btns_enable = any(be.type in SET_SPEED_BUTTONS for be in CS.buttonEvents)

    # wrongCarMode alert only or actively block control
    self.get_wrong_car_mode(selfdrive_enable_events or set_speed_btns_enable)

    if selfdrive_enable_events:
      if self.pedal_pressed_non_gas_pressed(CS):
        self.events_sp.add(EventNameSP.pedalPressedAlertOnly)

      if self.block_unified_engagement_mode():
        self.events.remove(EventName.pcmEnable)
        self.events.remove(EventName.buttonEnable)
    else:
      if self.main_enabled_toggle:
        if CS.cruiseState.available and not self.selfdrive.CS_prev.cruiseState.available:
          self.events_sp.add(EventNameSP.lkasEnable)

    for be in CS.buttonEvents:
      if be.type == ButtonType.cancel:
        if not self.selfdrive.enabled and self.selfdrive.enabled_prev:
          self.events_sp.add(EventNameSP.manualLongitudinalRequired)
      if be.type == ButtonType.lkas and be.pressed and (CS.cruiseState.available or self.allow_always):
        if self.enabled:
          if self.selfdrive.enabled:
            self.events_sp.add(EventNameSP.manualSteeringRequired)
          else:
            self.events_sp.add(EventNameSP.lkasDisable)
        else:
          self.events_sp.add(EventNameSP.lkasEnable)

    if not CS.cruiseState.available and not self.no_main_cruise:
      self.events.remove(EventName.buttonEnable)
      if self.selfdrive.CS_prev.cruiseState.available:
        self.events_sp.add(EventNameSP.lkasDisable)

    if self.steering_mode_on_brake == MadsSteeringModeOnBrake.DISENGAGE:
      if self.pedal_pressed_non_gas_pressed(CS):
        if self.enabled:
          self.events_sp.add(EventNameSP.lkasDisable)
        else:
          # block lkasEnable if being sent, then send pedalPressedAlertOnly event
          if self.events_sp.contains(EventNameSP.lkasEnable):
            self.events_sp.remove(EventNameSP.lkasEnable)
            self.events_sp.add(EventNameSP.pedalPressedAlertOnly)

    # EMERGENCY TAKEOVER FIRST: a fast wheel outranks everything below. See
    # EMERGENCY_STEER_RATE. MADS goes OFF here, not paused - a swerve is not something to
    # resume out of 300 ms later, and the driver asked for stock behavior, which is off.
    # FORK(LKAS-GATEWAY): with MadsEmergencySteerDisable off the counter never runs, so
    # `emergency` stays False and the gateway block below behaves exactly as without it.
    if self.emergency_steer_disable and abs(CS.steeringRateDeg) >= self.emergency_steer_rate:
      self._fast_steer += 1
    else:
      self._fast_steer = 0
    emergency = self._fast_steer >= EMERGENCY_STEER_FRAMES and self.enabled
    if emergency:
      self.events_sp.add(EventNameSP.lkasDisable)
      self._gw_paused = False

    # THE GATEWAY HAS THE WHEEL: PAUSE, DO NOT DISABLE.
    #
    # On HONDA_ELESYS nothing openpilot can see says the car has stopped following it. The
    # board releases on driver torque and latActive stayed true regardless, so the command
    # kept going out and the cluster kept showing lateral engaged while the wheel was the
    # driver's. On routes dd and de the board was released and openpilot was still asking on
    # 100% of the frames above 110 counts.
    #
    # Route 000000e2 is the first drive with openpilot following the board, and the
    # difference is large. Against 000000e1, the same road on the previous build:
    #
    #             board engaged   peak |driver|   EPS latch
    #     e1          42.7%           256          YES at t=945
    #     e2          79.7%           173          none
    #
    # Stopping the command when the board stops is what keeps a disagreement short.
    #
    # PAUSED, NOT DISABLED. The first version raised lkasDisable, which turns MADS off and
    # makes the driver press the button again. That is wrong for this: the board's release is
    # a momentary thing - the episodes are seconds long and end by themselves - and the
    # driver asked for the cluster to keep its dashed lanes throughout so the system is
    # visibly still armed and comes back on its own. State.paused is in ENABLED_STATES but
    # not ACTIVE_STATES, which is exactly that: MADS stays enabled, lateral goes inactive,
    # and it resumes without a button.
    #
    # `_gw_paused` exists so we only ever resume a pause WE caused. A pause from the brake,
    # the gear or a door is not ours to lift.
    #
    # `granted` is false whenever `grantValid` is, so a board too old to send 0x70B, or one
    # that has gone quiet, can never trigger this. `present` keeps it off every other car.
    #
    # THE PAUSE HOLDS, AND THE RESUME IS THE ORDINARY ONE. While `_gw_paused` is set,
    # should_silent_lkas_enable() says no, so nothing lifts the pause mid-override. When the
    # board stops reporting the override we only clear the flag; the generic block below
    # then resumes through should_silent_lkas_enable(), so a brake held in Pause mode, or a
    # gear event, keeps it paused exactly as it would any other pause. This relies on the
    # board ending reason 4 on driver torque alone (GW_DRIVER_LATCH is 0 in the Stage 10
    # image): it does not wait for openpilot to ask again.
    #
    # "THE BOARD STOPS REPORTING THE OVERRIDE" MEANS A NEW FRAME SAYS SO. FORK(LKAS-GATEWAY):
    # grantValid stays true for 500 ms after a frame, so the override frame going stale used
    # to read as the release: route 121 resumed at 57.40, 0.50 s after the last override frame
    # at 56.90, and the board's next frame was at 59.30. The flag is cleared only on a frame
    # whose grantSeq MADS has not seen, saying anything but driver override - or, if no frame
    # at all arrives for GATEWAY_SILENT_RESUME_FRAMES, because the board is then treated as
    # absent, which is what a car with no 0x70B gets (see the constant). Entering the pause
    # is unchanged: any frame inside the 500 ms window.
    #
    # An emergency takeover on this frame outranks the pause: its lkasDisable must turn MADS
    # off, and a silentLkasDisable alongside it would turn that into a pause (state.py).
    #
    # FORK(LKAS-GATEWAY): MADS being turned ON during an override counts too. self.enabled is
    # still False on that frame, so without the ENABLE check MADS went disabled -> enabled
    # (active, one request frame) and only paused on the next one. With it, the state machine
    # sees silentLkasDisable beside the ENABLE and enters paused directly (state.py DISABLED).
    try:
      gw = self.selfdrive.sm['carStateSP'].linbusGateway
    except KeyError:
      gw = None  # FORK(LKAS-GATEWAY): an sm without carStateSP (upstream's MADS tests) has no gateway
    gw_override = bool(gw is not None and gw.present and gw.grantValid and not gw.granted and
                       gw.grantReason == LINBUS_REASON_DRIVER_OVERRIDE)
    # FORK(LKAS-GATEWAY): did a 0x70B frame arrive since the last MADS frame?
    gw_seq = int(gw.grantSeq) if gw is not None and gw.present else None
    gw_fresh = gw is not None and gw_seq is not None and gw_seq != self._gw_grant_seq and bool(gw.grantValid)
    self._gw_grant_seq = gw_seq
    self._gw_silent = 0 if gw_fresh else min(self._gw_silent + 1, GATEWAY_SILENT_RESUME_FRAMES)
    if gw_override and (self.enabled or self.state_machine.check_contains(ET.ENABLE)) and not emergency:
      # Set even when something else paused MADS first: releasing the brake must not
      # resume lateral while the board still reports the driver's hands on the wheel.
      self._gw_paused = True
      self.transition_paused_state()
    elif self._gw_paused and gw_fresh and not gw_override:
      self._gw_paused = False   # a new frame, and it is not an override: the board has let go
    elif self._gw_paused and self._gw_silent >= GATEWAY_SILENT_RESUME_FRAMES:
      self._gw_paused = False   # no frame for 3 s: no board to wait for
      cloudlog.warning(f"MADS: no 0x70B for {GATEWAY_SILENT_RESUME_FRAMES * DT_CTRL:.1f} s in a driver-override pause, resuming")

    if self.should_silent_lkas_enable(CS):
      if self.state_machine.state == State.paused:
        self.events_sp.add(EventNameSP.silentLkasEnable)

    if self.lateral_mismatch_counter >= 200:
      self.events_sp.add(EventNameSP.controlsMismatchLateral)

    self.events.remove(EventName.pcmDisable)
    self.events.remove(EventName.buttonCancel)
    self.events.remove(EventName.pedalPressed)
    self.events.remove(EventName.wrongCruiseMode)

  def update(self, CS: structs.CarState):
    if not self.enabled_toggle:
      return

    self.data_sample()

    self.update_events(CS)

    if not self.CP.passive and self.selfdrive.initialized:
      self.enabled, self.active = self.state_machine.update()

    # FORK(HONDA_ACCORD_9G_AU): stock ACC mode's alerts, back for selfdrived's alerts now that MADS has decided without
    # them (update_events): the drop-out's while MADS keeps lateral, and a refused engagement's "drive above"
    if self.enabled:
      for e in self._stock_acc_drop_alerts:
        self.events.add(e)
    if self._stock_acc_refused:
      self.events.add(EventName.belowEngageSpeed)

    # Copy of previous SelfdriveD states for MADS events handling
    self.selfdrive.enabled_prev = self.selfdrive.enabled
