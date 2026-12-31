"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import time

from openpilot.cereal import messaging, custom
from opendbc.car import structs
from opendbc.car.honda.values import HONDA_ELESYS  # FORK(HONDA_ACCORD_9G_AU): NoStopHold
from openpilot.common.constants import CV
from openpilot.selfdrive.car.cruise import V_CRUISE_MAX
from openpilot.selfdrive.controls.lib.curve_speed import CurveSpeed
from openpilot.sunnypilot.selfdrive.controls.lib.e2e_alerts_helper import E2EAlertsHelper
from openpilot.sunnypilot.selfdrive.controls.lib.smart_cruise_control.smart_cruise_control import SmartCruiseControl
from openpilot.sunnypilot.selfdrive.controls.lib.smart_cruise_control.bend_ease import BendEase  # FORK(BENDS)
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.speed_limit_assist import SpeedLimitAssist
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.change_hold import SpeedLimitChangeHold  # FORK(SPEED-LIMIT)
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.speed_limit_resolver import SpeedLimitResolver
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import StopHold
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP
from openpilot.sunnypilot.models.helpers import get_active_bundle

LongitudinalPlanSource = custom.LongitudinalPlanSP.LongitudinalPlanSource
SpeedLimitSource = custom.LongitudinalPlanSP.SpeedLimit.Source


class NoCurveSpeed:
  def reset(self):
    pass

  def update(self, model, roll) -> float:
    return 0.0


class NoStopHold:
  """FORK(HONDA_ACCORD_9G_AU): StopHold's interface with no debounce: a release is passed on in the frame it comes."""
  should_stop = False

  def update(self, should_stop: bool) -> bool:
    self.should_stop = should_stop
    return self.should_stop


class LongitudinalPlannerSP:
  dt: float

  def __init__(self, CP: structs.CarParams, CP_SP: structs.CarParamsSP, mpc):
    self.events_sp = EventsSP()
    self.resolver = SpeedLimitResolver()
    self.scc = SmartCruiseControl()
    self.bend_ease = BendEase(CP, CP_SP)  # FORK(BENDS): HONDA_ELESYS only; inert on every other car
    self.resolver = SpeedLimitResolver()
    self.sla = SpeedLimitAssist(CP, CP_SP)
    self.limit_hold = SpeedLimitChangeHold()  # FORK(SPEED-LIMIT): what SLA, card and the UI take as the limit
    self.generation = int(model_bundle.generation) if (model_bundle := get_active_bundle()) else None
    self.source = LongitudinalPlanSource.cruise
    self.e2e_alerts_helper = E2EAlertsHelper()
    self.openpilot_longitudinal = CP.openpilotLongitudinalControl

    self.output_v_target = 0.
    self.output_a_target = 0.
    # FORK(HONDA_ACCORD_9G_AU): StopHold (sunnypilot #2178) keeps a stop 0.1 s past its release. Bypassed on HONDA_ELESYS
    # so the stop release, and with it the red-light stop (e2e_stop.py, stop_gap.py, elesys_stop.py), stays exactly as it
    # was before sync1207. To take upstream's debounce on this car, drop this condition. Every other car has it.
    self.stop_hold = NoStopHold() if CP.carFingerprint in HONDA_ELESYS else StopHold()

  # LongitudinalPlanner assigns this every frame: a release shorter than the debounce keeps the stop
  @property
  def output_should_stop(self) -> bool:
    return self.stop_hold.should_stop

  @output_should_stop.setter
  def output_should_stop(self, should_stop: bool) -> None:
    self.stop_hold.update(should_stop)

  def update_targets(self, sm: messaging.SubMaster, v_ego: float, a_ego: float, v_cruise: float) -> tuple[float, float]:
    CS = sm['carState']
    v_cruise_cluster_kph = min(CS.vCruiseCluster, V_CRUISE_MAX)
    v_cruise_cluster = v_cruise_cluster_kph * CV.KPH_TO_MS

    long_enabled = sm['carControl'].enabled
    long_override = sm['carControl'].cruiseControl.override

    # Smart Cruise Control
    self.scc.update(sm, long_enabled, long_override, v_ego, a_ego, v_cruise)
    # FORK(BENDS): ease off for bends this car's EPS can't hold (smart_cruise_control/bend_ease.py)
    self.bend_ease.update(sm, long_enabled, long_override)

    # Speed Limit Resolver
    self.resolver.update(v_ego, sm)
    # FORK(SPEED-LIMIT): a new limit counts once it has held for 1 s (speed_limit/change_hold.py)
    self.limit_hold.update(self.resolver)
    limit = self.limit_hold

    # FORK(SPEED-LIMIT): push9 - the 'now' window, the same one the comma 4 has, so a press in it can be the confirm
    self.update_now_window(sm)

    # Speed Limit Assist
    has_speed_limit = limit.speed_limit_valid or limit.speed_limit_last_valid
    self.sla.update(long_enabled, long_override, v_ego, a_ego, v_cruise_cluster, limit.speed_limit,
                    limit.speed_limit_final_last, has_speed_limit, self.resolver.distance, self.events_sp,
                    map_limit_frozen=self.resolver.map_limit_frozen, limit_waits=limit.holding)  # FORK(SPEED-LIMIT)

    targets = {
      LongitudinalPlanSource.cruise: (v_cruise, a_ego),
      LongitudinalPlanSource.sccVision: (self.scc.vision.output_v_target, self.scc.vision.output_a_target),
      LongitudinalPlanSource.sccMap: (self.scc.map.output_v_target, self.scc.map.output_a_target),
      LongitudinalPlanSource.speedLimitAssist: (self.sla.output_v_target, self.sla.output_a_target),
    }

    self.source = min(targets, key=lambda k: targets[k][0])
    self.output_v_target, self.output_a_target = targets[self.source]
    # FORK(BENDS): live mode only - a lower bend speed takes over as sccVision; the accel the MPC starts from stays the
    # chosen source's. Shadow and off: whether it would have (logged), nothing changed.
    self.source, self.output_v_target = self.bend_ease.apply(self.source, self.output_v_target)
    return self.output_v_target, self.output_a_target

  def update_now_window(self, sm: messaging.SubMaster) -> None:
    """FORK(SPEED-LIMIT): push9 (speed_limit/now_confirm.py). The same inputs the HUD's ApproachState reads: mapd's
    look-ahead (liveMapDataSP, run down by vEgo between its 1 Hz messages), the limit in force when it is a map limit
    (the held limit this planner publishes), carState. Missing or stale: no window. The coming limit switched off
    (HudApproachingLimit, SpeedLimitAssist.now_card): no window either. The resolver's offset and the car's
    pcmCruiseSpeed give the set speed a press would confirm, the number - and the key - the side panel's box shows."""
    if not all(hasattr(sm, a) for a in ('seen', 'alive', 'recv_frame')):
      # the longitudinal-maneuver plant and the DEC gate tests pass a plain mapping: no map look-ahead, so no window
      self.sla.now_confirm.reset()
      return
    lmd, cs = sm['liveMapDataSP'], sm['carState']
    limit = self.limit_hold
    conv = CV.MS_TO_KPH if self.sla.is_metric else CV.MS_TO_MPH
    in_force = int(round(limit.speed_limit_last * conv)) \
      if (limit.speed_limit_valid or limit.speed_limit_last_valid) and self.resolver.source == SpeedLimitSource.map else 0
    # limit-1227: the limit the change hold is holding back, unless only the offset under it changed
    pending = int(round(limit.pending_last * conv))
    if pending == int(round(limit.speed_limit_last * conv)):
      pending = 0
    self.sla.now_confirm.update(
      time.monotonic(), map_ok=bool(sm.seen['liveMapDataSP'] and sm.alive['liveMapDataSP']),
      map_frame=sm.recv_frame['liveMapDataSP'], ahead_valid=bool(lmd.speedLimitAheadValid),
      ahead_ms=float(lmd.speedLimitAhead), ahead_dist=float(lmd.speedLimitAheadDistance),
      nsw_state=int(lmd.nswZone.state), car_ok=bool(sm.seen['carState'] and sm.alive['carState']),
      v_ego=float(cs.vEgo), standstill=bool(cs.standstill), limit=max(0, in_force), is_metric=self.sla.is_metric,
      holding=limit.holding, pending=max(0, pending), enabled=self.sla.now_card, offset_type=int(self.resolver.offset_type or 0),
      offset_value=float(self.resolver.offset_value or 0.0), pcm_cruise_speed=bool(getattr(self.sla.CP_SP, 'pcmCruiseSpeed', True)))

  def _update_curve_speed(self) -> None:
    # with Smart Cruise Control vision on, curve slowdown is its job, not upstream's e2e curve offset
    scc_curves = self.scc.vision.enabled and self.openpilot_longitudinal
    if scc_curves != isinstance(self.curve_speed, NoCurveSpeed):
      self.curve_speed = NoCurveSpeed() if scc_curves else CurveSpeed(self.dt)

  def update(self, sm: messaging.SubMaster) -> None:
    self._update_curve_speed()

    self.events_sp.clear()
    self.e2e_alerts_helper.update(sm, self.events_sp)

  def publish_longitudinal_plan_sp(self, sm: messaging.SubMaster, pm: messaging.PubMaster) -> None:
    plan_sp_send = messaging.new_message('longitudinalPlanSP')

    plan_sp_send.valid = sm.all_checks(service_list=['carState', 'controlsState'])

    longitudinalPlanSP = plan_sp_send.longitudinalPlanSP
    longitudinalPlanSP.longitudinalPlanSource = self.source
    longitudinalPlanSP.vTarget = float(self.output_v_target)
    longitudinalPlanSP.aTarget = float(self.output_a_target)
    longitudinalPlanSP.events = self.events_sp.to_msg()

    # Smart Cruise Control
    smartCruiseControl = longitudinalPlanSP.smartCruiseControl
    # Vision Control
    sccVision = smartCruiseControl.vision
    sccVision.state = self.scc.vision.state
    sccVision.vTarget = float(self.scc.vision.output_v_target)
    sccVision.aTarget = float(self.scc.vision.output_a_target)
    sccVision.currentLateralAccel = float(self.scc.vision.current_lat_acc)
    sccVision.maxPredictedLateralAccel = float(self.scc.vision.max_pred_lat_acc)
    sccVision.enabled = self.scc.vision.is_enabled
    sccVision.active = self.scc.vision.is_active
    # Map Control
    sccMap = smartCruiseControl.map
    sccMap.state = self.scc.map.state
    sccMap.vTarget = float(self.scc.map.output_v_target)
    sccMap.aTarget = float(self.scc.map.output_a_target)
    sccMap.enabled = self.scc.map.is_enabled
    sccMap.active = self.scc.map.is_active

    # Speed Limit
    speedLimit = longitudinalPlanSP.speedLimit
    resolver = speedLimit.resolver
    # FORK(SPEED-LIMIT): the held limit (SpeedLimitChangeHold), so card, selfdrived and the UI agree with SLA.
    # Distance and source stay live. The raw limit is liveMapDataSP's / carStateSP's.
    limit = self.limit_hold
    resolver.speedLimit = float(limit.speed_limit)
    resolver.speedLimitLast = float(limit.speed_limit_last)
    resolver.speedLimitFinal = float(limit.speed_limit_final)
    resolver.speedLimitFinalLast = float(limit.speed_limit_final_last)
    resolver.speedLimitValid = limit.speed_limit_valid
    resolver.speedLimitLastValid = limit.speed_limit_last_valid
    resolver.speedLimitOffset = float(limit.speed_limit_offset)
    resolver.distToSpeedLimit = float(self.resolver.distance)
    resolver.source = self.resolver.source
    assist = speedLimit.assist
    assist.state = self.sla.state
    assist.enabled = self.sla.is_enabled
    assist.active = self.sla.is_active
    assist.vTarget = float(self.sla.output_v_target)
    assist.aTarget = float(self.sla.output_a_target)
    # FORK(SPEED-LIMIT): sla-flash - the key card may take as a 'now' arm, and the arm held (speed_limit/now_confirm.py)
    assist.nowKey, assist.nowLimit, assist.nowTarget = self.sla.now_offer
    nc = self.sla.now_confirm
    unit = CV.KPH_TO_MS if self.sla.is_metric else CV.MPH_TO_MS
    assist.armedLimit, assist.armedTarget = nc.armed, nc.armed_target
    assist.armedSpeed = float(nc.armed_target * unit) if nc.armed else 0.
    assist.armSeq, assist.armEnd = nc.arm_seq & 0xFFFF, nc.last_end
    # FORK(SPEED-LIMIT): limit-1227 - what is being asked, for the screen and card, and what the cluster flashes
    assist.askKey, assist.askTarget = self.sla.ask
    assist.flashSpeed, assist.flashQuiet = float(self.sla.flash_target * unit), self.sla.flash_quiet

    # E2E Alerts
    e2eAlerts = longitudinalPlanSP.e2eAlerts
    e2eAlerts.greenLightAlert = self.e2e_alerts_helper.green_light_alert
    e2eAlerts.leadDepartAlert = self.e2e_alerts_helper.lead_depart_alert

    pm.send('longitudinalPlanSP', plan_sp_send)
    self.bend_ease.publish(pm)  # FORK(BENDS): customReserved11, HONDA_ELESYS only
