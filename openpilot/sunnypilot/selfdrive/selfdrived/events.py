"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import openpilot.cereal.messaging as messaging
from openpilot.cereal import log, custom
from opendbc.car.structs import car
from openpilot.common.constants import CV
from openpilot.sunnypilot.selfdrive.selfdrived.events_base import EventsBase, Priority, ET, Alert, \
  NoEntryAlert, ImmediateDisableAlert, EngagementAlert, AlertCallbackType, wrong_car_mode_alert
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit import PCM_LONG_REQUIRED_MAX_SET_SPEED, CONFIRM_SPEED_THRESHOLD
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.helpers import compare_cluster_target  # FORK(SPEED-LIMIT)
from openpilot.common.hardware import HARDWARE

AlertSize = log.SelfdriveState.AlertSize
AlertStatus = log.SelfdriveState.AlertStatus
VisualAlert = car.CarControl.HUDControl.VisualAlert
AudibleAlert = car.CarControl.HUDControl.AudibleAlert
AudibleAlertSP = custom.SelfdriveStateSP.AudibleAlert
EventNameSP = custom.OnroadEventSP.EventName


# get event name from enum
EVENT_NAME_SP = {v: k for k, v in EventNameSP.schema.enumerants.items()}

IS_MICI = HARDWARE.get_device_type() == 'mici'


def speed_limit_adjust_alert(CP: car.CarParams, CS: car.CarState, sm: messaging.SubMaster, metric: bool, soft_disable_time: int, personality) -> Alert:
  speedLimit = sm['longitudinalPlanSP'].speedLimit.resolver.speedLimit
  speed = round(speedLimit * (CV.MS_TO_KPH if metric else CV.MS_TO_MPH))
  message = f'Adjusting to {speed} {"km/h" if metric else "mph"} speed limit'
  return Alert(
    message,
    "",
    AlertStatus.normal, AlertSize.small,
    Priority.LOW, VisualAlert.none, AudibleAlert.none, 4.)


def speed_limit_pre_active_alert(CP: car.CarParams, CS: car.CarState, sm: messaging.SubMaster, metric: bool, soft_disable_time: int, personality) -> Alert:
  speed_conv = CV.MS_TO_KPH if metric else CV.MS_TO_MPH
  v_cruise_cluster = CS.vCruiseCluster
  set_speed = sm['controlsState'].deprecated.vCruise if v_cruise_cluster == 0.0 else v_cruise_cluster

  speed_limit_final_last = sm['longitudinalPlanSP'].speedLimit.resolver.speedLimitFinalLast
  speed_limit_final_last_conv = round(speed_limit_final_last * speed_conv)
  alert_1_str = ""
  alert_size = AlertSize.small

  if CP.openpilotLongitudinalControl and CP.pcmCruise:
    # PCM long
    cst_low, cst_high = PCM_LONG_REQUIRED_MAX_SET_SPEED[metric]
    pcm_long_required_max = cst_low if speed_limit_final_last_conv < CONFIRM_SPEED_THRESHOLD[metric] else cst_high
    pcm_long_required_max_set_speed_conv = round(pcm_long_required_max * speed_conv)
    speed_unit = "km/h" if metric else "mph"

    alert_1_str = f"Speed Limit Assist: set to {pcm_long_required_max_set_speed_conv} {speed_unit} to engage"
  else:
    # FORK(SPEED-LIMIT): limit-0101 - no text while the map is on another limit already: that number is no longer asked for
    assist = getattr(sm['longitudinalPlanSP'].speedLimit, 'assist', None)
    stale = assist is not None and assist.askKey != 0 and assist.askTarget == 0
    if IS_MICI and not stale:
      # FORK(SPEED-LIMIT): set_speed is km/h (CS.vCruiseCluster); upstream converted it again as if m/s (x3.6), so the
      # text said '-' whenever '+' was needed. The same comparison the confirm itself accepts (speed_limit_assist.py).
      req_plus, req_minus = compare_cluster_target(set_speed * CV.KPH_TO_MS, speed_limit_final_last, metric)
      if req_plus:
        alert_1_str = "Press + to confirm speed limit"
      elif req_minus:
        alert_1_str = "Press - to confirm speed limit"
    else:
      alert_size = AlertSize.none

  return Alert(
    alert_1_str,
    "",
    AlertStatus.normal, alert_size,
    Priority.LOW, VisualAlert.none, AudibleAlertSP.promptSingleLow, .1)


# FORK(HONDA_ACCORD_9G_AU): the speed the VSA's stored fault cleared at on route 113 (35.3 km/h; one observation - route
# 111 never moved), for the texts
VSA_CLEAR_SPEED_TEXT = {True: "35 km/h", False: "22 mph"}
VSA_LIVE_NO_ENTRY_TEXT = "VSA Fault: Brakes Degraded"
VSA_LIVE_BANNER_TEXT = ("VSA Fault", "Brakes, ACC, CMBS degraded. Have VSA codes read")


def _vsa_fault_live(sm) -> bool:
  """carStateSP.vsaFault, the live bits. vsaStoredFault's event also carries a live fault that upstream's accFaulted is
  not raised beside (CAN invalid, so no car events; or live bits without BRAKE_ERROR, never seen): then the live texts."""
  try:
    return bool(sm['carStateSP'].vsaFault)
  except Exception:
    return False


def vsa_stored_fault_no_entry_alert(CP: car.CarParams, CS: car.CarState, sm: messaging.SubMaster, metric: bool, soft_disable_time: int, personality) -> Alert:
  if _vsa_fault_live(sm):
    return NoEntryAlert(VSA_LIVE_NO_ENTRY_TEXT)
  return NoEntryAlert(f"VSA Fault: Clears Above {VSA_CLEAR_SPEED_TEXT[bool(metric)]}")


def vsa_stored_fault_permanent_alert(CP: car.CarParams, CS: car.CarState, sm: messaging.SubMaster, metric: bool, soft_disable_time: int, personality) -> Alert:
  text1, text2 = VSA_LIVE_BANNER_TEXT if _vsa_fault_live(sm) else \
    ("VSA Fault Stored", f"Clears after driving above {VSA_CLEAR_SPEED_TEXT[bool(metric)]}")
  return Alert(
    text1, text2,
    AlertStatus.normal, AlertSize.mid,
    Priority.LOWER, VisualAlert.none, AudibleAlert.none, .2)


class EventsSP(EventsBase):
  def __init__(self):
    super().__init__()
    self.event_counters = dict.fromkeys(EVENTS_SP.keys(), 0)

  def get_events_mapping(self) -> dict[int, dict[str, Alert | AlertCallbackType]]:
    return EVENTS_SP

  def get_event_name(self, event: int):
    return EVENT_NAME_SP[event]

  def get_event_msg_type(self):
    return custom.OnroadEventSP.Event


EVENTS_SP: dict[int, dict[str, Alert | AlertCallbackType]] = {
  # sunnypilot
  EventNameSP.lkasEnable: {
    ET.ENABLE: EngagementAlert(AudibleAlert.engage),
  },

  EventNameSP.lkasDisable: {
    ET.USER_DISABLE: EngagementAlert(AudibleAlert.disengage),
  },

  EventNameSP.manualSteeringRequired: {
    ET.USER_DISABLE: Alert(
      "Automatic Lane Centering is OFF",
      "Manual Steering Required",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.disengage, 1.),
  },

  EventNameSP.manualLongitudinalRequired: {
    ET.WARNING: Alert(
      "Smart/Adaptive Cruise Control: OFF",
      "Manual Speed Control Required",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, 1.),
  },

  EventNameSP.silentLkasEnable: {
    ET.ENABLE: EngagementAlert(AudibleAlert.none),
  },

  EventNameSP.silentLkasDisable: {
    ET.USER_DISABLE: EngagementAlert(AudibleAlert.none),
  },

  EventNameSP.silentBrakeHold: {
    ET.WARNING: EngagementAlert(AudibleAlert.none),
    ET.NO_ENTRY: NoEntryAlert("Brake Hold Active"),
  },

  EventNameSP.silentWrongGear: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 0.),
    ET.NO_ENTRY: Alert(
      "Gear not D",
      "openpilot Unavailable",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, 0.),
  },

  EventNameSP.silentReverseGear: {
    ET.PERMANENT: Alert(
      "Reverse\nGear",
      "",
      AlertStatus.normal, AlertSize.full,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, .2, creation_delay=0.5),
    ET.NO_ENTRY: NoEntryAlert("Reverse Gear"),
  },

  EventNameSP.silentDoorOpen: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 0.),
    ET.NO_ENTRY: NoEntryAlert("Door Open"),
  },

  EventNameSP.silentSeatbeltNotLatched: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 0.),
    ET.NO_ENTRY: NoEntryAlert("Seatbelt Unlatched"),
  },

  EventNameSP.silentParkBrake: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 0.),
    ET.NO_ENTRY: NoEntryAlert("Parking Brake Engaged"),
  },

  EventNameSP.controlsMismatchLateral: {
    ET.IMMEDIATE_DISABLE: ImmediateDisableAlert("Controls Mismatch: Lateral"),
    ET.NO_ENTRY: NoEntryAlert("Controls Mismatch: Lateral"),
  },

  EventNameSP.wrongCarModeAlertOnly: {
    ET.WARNING: wrong_car_mode_alert,
  },

  EventNameSP.pedalPressedAlertOnly: {
    ET.WARNING: NoEntryAlert("Pedal Pressed")
  },

  EventNameSP.laneTurnLeft: {
    ET.WARNING: Alert(
      "Turning Left",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, 1.),
  },

  EventNameSP.laneTurnRight: {
    ET.WARNING: Alert(
      "Turning Right",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, 1.),
  },

  EventNameSP.speedLimitActive: {
    ET.WARNING: Alert(
      "Auto adjusting to speed limit",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlertSP.promptSingleHigh, 5.),
  },

  EventNameSP.speedLimitChanged: {
    ET.WARNING: Alert(
      "Set speed changed",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlertSP.promptSingleHigh, 5.),
  },

  EventNameSP.speedLimitPreActive: {
    ET.WARNING: speed_limit_pre_active_alert,
  },

  EventNameSP.speedLimitPending: {
    ET.WARNING: Alert(
      "Auto adjusting to last speed limit",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlertSP.promptSingleHigh, 5.),
  },

  EventNameSP.e2eChime: {
    ET.PERMANENT: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.MID, VisualAlert.none, AudibleAlert.prompt, 3.),
  },

  EventNameSP.laneChangeRoadEdge: {
    ET.WARNING: Alert(
      "Lane Change Unavailable: Road Edge",
      "",
      AlertStatus.userPrompt, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 0.1),
  },

  # FORK(HUD): one chime for a lane-change nudge a block refused, with the comma 4's lane-block sign on (raised by
  # lane_block_alert.py on the nudge's first frame, at most once in 2 s; the sign flashes for it). Nothing drawn.
  # Priority.LOWER: above steerOverride (LOWEST, restarted on every new steeringPressed - a tie it would win, cutting
  # the chime short), below every alert at LOW and up, whose place it never takes. With one of those up there is no chime,
  # and where that alert draws something no sign to flash either (hud_lane_block.py); the speed limit's question and the set
  # speed notices draw nothing over the road, so the sign flashes then, silently. The few banners at LOWER or LOWEST (such as
  # experimental mode switched, bookmark saved, startup, the EPS-latched reminder) it does preempt, as the newer alert of a
  # tie: the chime plays and the banner is off the screen for its 0.2 s.
  EventNameSP.laneChangeNudgeRefused: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWER, VisualAlert.none, AudibleAlert.prompt, 0.2),
  },

  EventNameSP.bigModelReady: {
    ET.PERMANENT: Alert(
      "Big Model Ready",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 2.),
  },

  # FORK(LKAS-GATEWAY): the EPS latched until key-off. ET.WARNING only - no NO_ENTRY or any disable type,
  # so longitudinal and engagement are untouched. Raised by eps_latch_alert.py: the first once per latch
  # with one prompt, then the silent reminder at most every 5 minutes. Priority.LOW, below driver
  # monitoring's stage 2 (MID): a tie goes to the newer alert, so MID would let a latch hide it for 6 s.
  EventNameSP.lkasGatewayEpsLatched: {
    ET.WARNING: Alert(
      "Steering Fault",
      "Turn the car off and on to clear it",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 6.),
  },

  EventNameSP.lkasGatewayEpsLatchedReminder: {
    ET.WARNING: Alert(
      "Steering Off Until Restart",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 4.),
  },

  # FORK(BRAKE-LAMP-RELAY): the BLR-v1 brake-lamp board (brake_lamp_alert.py). Warnings only, like the EPS latch: a
  # failing board costs the lamps of openpilot's own braking, never engagement or longitudinal. Priority.LOWER: never
  # over steerSaturated's "Take Control" (LOW), LDW or driver monitoring; the reminder stays LOWEST.
  EventNameSP.brakeLampBoardOffline: {
    ET.WARNING: Alert(
      "Brake Light Board Offline",
      "Brake lights may not show when openpilot brakes",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.prompt, 6.),
  },

  EventNameSP.brakeLampBoardLatched: {
    ET.WARNING: Alert(
      "Brake Light Board Fault",
      "Turn the car off and on to clear it",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.prompt, 6.),
  },

  EventNameSP.brakeLampsNotLighting: {
    ET.WARNING: Alert(
      "Brake Lights Not Lighting",
      "Cars behind may not see openpilot brake",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.prompt, 6.),
  },

  EventNameSP.brakeLampsStuckOn: {
    ET.WARNING: Alert(
      "Brake Lights Stuck On",
      "Check the brake light board",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.prompt, 6.),
  },

  EventNameSP.brakeLampBoardReminder: {
    ET.WARNING: Alert(
      "Brake Light Fault",
      "",
      AlertStatus.normal, AlertSize.small,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 4.),
  },

  # FORK(HONDA_ACCORD_9G_AU): the VSA's own fault, raised by vsa_fault_alert.py, which also drops the upstream
  # alerts these replace ("Cruise Fault: Restart the Car" - a restart does not clear it). vsaFault is raised only
  # beside upstream's accFaulted, which keeps doing the disengaging, so its IMMEDIATE_DISABLE/NO_ENTRY add nothing
  # accFaulted does not already do; it only names the cause. vsaStoredFault refuses nothing by itself either:
  # carNotReady, beside it in `events`, is what selfdrived's state machine reads; it is also the event for a live
  # fault without accFaulted (CAN invalid), and then shows the live texts (_vsa_fault_live). The banners are silent and
  # Priority.LOWER (upstream's level for accFaulted's own banner); the one sound is vsaFaultAnnounce's, once per
  # fault, 3.5 s - shorter than a disengagement alert, so a live onset that disengages plays only that one.
  EventNameSP.vsaFault: {
    ET.IMMEDIATE_DISABLE: ImmediateDisableAlert("Stability Control (VSA) Fault"),
    ET.NO_ENTRY: NoEntryAlert(VSA_LIVE_NO_ENTRY_TEXT),
    ET.PERMANENT: Alert(
      *VSA_LIVE_BANNER_TEXT,
      AlertStatus.normal, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.none, .2),
  },

  EventNameSP.vsaStoredFault: {
    ET.NO_ENTRY: vsa_stored_fault_no_entry_alert,
    ET.PERMANENT: vsa_stored_fault_permanent_alert,
  },

  EventNameSP.vsaFaultAnnounce: {
    ET.PERMANENT: Alert(
      "Stability Control Fault",
      "Brakes, ACC, CMBS degraded",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 3.5),
  },

  # FORK(HONDA_ACCORD_9G_AU): stock ACC mode (HondaElesysStockAcc), raised by car_specific.py for the first seconds of
  # every drive in that mode only. PERMANENT and silent: it shows engaged or not, and refuses or disengages nothing.
  EventNameSP.hondaElesysStockAcc: {
    ET.PERMANENT: Alert(
      "Stock ACC Mode",
      "Car's cruise does gas and brake, openpilot steers",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, 1.),
  },

  # FORK(HONDA_ACCORD_9G_AU): the car left stock on purpose (KTuner, 2026-10-19), raised by car_stock_alert.py, which
  # also puts upstream's carNotReady into `events` as the refusal and drops its "Car Not Ready". All static, so the
  # comma 4's alert walk (test_hud_cluster.every_alert) checks them, and none is on its compact-banner list.
  # A diagnostic tool on the car bus while parked: a silent note, LOW so the engine-off EPS's "LKAS Fault" (LOWER) does
  # not cover it; every refusal, disengagement, FCW/AEB and DM alert still takes the screen over it.
  EventNameSP.diagnosticToolStock: {
    ET.PERMANENT: Alert(
      "Diagnostic Tool Connected",
      "openpilot paused, car is stock",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.none, .2),
    ET.NO_ENTRY: NoEntryAlert("Diagnostic Tool Connected"),
  },

  # The car bus went bus-off: stock until the ignition is switched off. The vsaFault pattern - a silent LOWER banner,
  # one prompt from carBusOffAnnounce (LOW, 3.5 s: shorter than a disengagement alert, which then covers it), and the
  # disengagement text in its own event, raised only while something is engaged, so a paused MADS in P is not knocked
  # to disabled with a critical alarm by an IMMEDIATE_DISABLE sitting in events_sp.
  EventNameSP.carBusOffStock: {
    ET.PERMANENT: Alert(
      "Car Bus Error",
      "car is stock, openpilot off until restart",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.none, .2),
    ET.NO_ENTRY: NoEntryAlert("Car Bus Error: Restart Car"),
  },

  EventNameSP.carBusOffAnnounce: {
    ET.PERMANENT: Alert(
      "Car Bus Error",
      "car is stock, openpilot off until restart",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 3.5),
  },

  EventNameSP.carBusOffDisengage: {
    ET.IMMEDIATE_DISABLE: ImmediateDisableAlert("Car Bus Error: Car Is Stock"),
  },

  # FORK(HONDA_ACCORD_9G_AU) push20: the driver's confirmed VSA OFF switch (carStateSP.vsaOffSwitch), raised by
  # vsa_off_alert.py, which also drops upstream's espDisabled alerts on those frames ("TAKE CONTROL IMMEDIATELY", the
  # looped warningSoft, steerRequired - which the EPS-LKAS board turns into its dash lamp and chime - and the red
  # warningImmediateSystem of the last half second). Upstream's espDisabled stays in `events`, so openpilot still soft-disables
  # over 3 s and refuses entry exactly as upstream; these only say it calmly. No alert here carries a visual: 0x500
  # STEERING_REQUIRED stays 0. One prompt per switch episode (the soft disable's, or vsaOffAnnounce's when only MADS was
  # engaged), one disengage chime when openpilot's soft disable ends, then a silent banner while VSA stays off. A refused
  # engagement plays the refuse sound per press, as upstream. Static, so the comma 4's alert walk checks them all. The soft
  # disable's lasts 0.2 s past its last frame (upstream's 2 s would leave "will disengage" up after VSA is back on).
  EventNameSP.vsaOffSwitch: {
    ET.SOFT_DISABLE: Alert(
      "openpilot will disengage",
      "VSA switched off",
      AlertStatus.userPrompt, AlertSize.mid,
      Priority.MID, VisualAlert.none, AudibleAlert.prompt, .2),
    ET.NO_ENTRY: NoEntryAlert("VSA Off: Turn VSA On to Engage"),
    ET.PERMANENT: Alert(
      "VSA Off",
      "Turn VSA back on to use openpilot",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOWER, VisualAlert.none, AudibleAlert.none, .2),
  },

  # MADS's pause while the switch keeps VSA off (mads.py, the silentDoorOpen pattern): on GEARS_ALLOW_PAUSED_SILENT, so
  # MADS does not try its silent resume (which would meet espDisabled's NO_ENTRY on every frame) until VSA is on again.
  EventNameSP.silentVsaOff: {
    ET.WARNING: Alert(
      "",
      "",
      AlertStatus.normal, AlertSize.none,
      Priority.LOWEST, VisualAlert.none, AudibleAlert.none, 0.),
  },

  # the one prompt when only MADS was engaged at the switch (it pauses; openpilot's own soft disable carries its prompt)
  EventNameSP.vsaOffAnnounce: {
    ET.PERMANENT: Alert(
      "VSA Off",
      "Lane keeping paused until VSA is on",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.prompt, 3.),
  },

  # the disengage chime when openpilot's soft disable over the switch has run out (upstream would have played the red
  # warningImmediateSystem for its last half second instead)
  EventNameSP.vsaOffDisengaged: {
    ET.PERMANENT: Alert(
      "VSA Off",
      "openpilot disengaged",
      AlertStatus.normal, AlertSize.mid,
      Priority.LOW, VisualAlert.none, AudibleAlert.disengage, 2.),
  },

  # a fault indication (or a VSA silence) ended a confirmed episode with VSA still off - vsa_switch.py dropped the flag:
  # push19's end state. MADS, paused by the switch, is disabled, so it never resumes by itself, with push19's words,
  # sound and visual (upstream's espDisabled ends its soft disable on this alert). Raised by vsa_off_alert.py only while
  # MADS is paused by the switch and openpilot is off, and not beside another IMMEDIATE_DISABLE (accFaulted, which brings
  # the VSA's own text); selfdrived's state machine never reads events_sp, so it moves only MADS.
  EventNameSP.vsaOffFault: {
    ET.IMMEDIATE_DISABLE: ImmediateDisableAlert("Electronic Stability Control Disabled"),
  },
}
