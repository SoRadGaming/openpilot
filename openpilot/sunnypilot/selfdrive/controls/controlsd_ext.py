"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import time

import openpilot.cereal.messaging as messaging
from openpilot.cereal import log, custom

from opendbc.car import structs
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.sunnypilot import PARAMS_UPDATE_PERIOD
from openpilot.sunnypilot.livedelay.helpers import get_lat_delay
from openpilot.sunnypilot.modeld_v2.modeld_base import ModelStateBase
from openpilot.sunnypilot.selfdrive.controls.lib.blinker_pause_lateral import BlinkerPauseLateral
from openpilot.sunnypilot.selfdrive.controls.lib.latcontrol_torque_v0 import LatControlTorque as LatControlTorqueV0
from openpilot.sunnypilot.selfdrive.controls.lib.steer_saturated import SteerSaturatedAlert
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.now_confirm import NowFlashHold  # FORK(SPEED-LIMIT)


class ControlsExt(ModelStateBase):
  def __init__(self, CP: structs.CarParams, params: Params):
    ModelStateBase.__init__(self)
    self.CP = CP
    self.params = params
    self._param_update_time: float = 0.0
    self.blinker_pause_lateral = BlinkerPauseLateral()
    self.steer_saturated = SteerSaturatedAlert()  # FORK(LKAS-GATEWAY): 0x500 OP_SATURATED, see state_control_ext
    self.now_flash = NowFlashHold()  # FORK(SPEED-LIMIT): sla-flash - the cluster's set-speed flash, see state_control_ext
    self.lat_active = False
    self._lead_frame = -1
    self._leads: tuple[dict, dict] = ({}, {})

    cloudlog.info("controlsd_ext is waiting for CarParamsSP")
    self.CP_SP = messaging.log_from_bytes(params.get("CarParamsSP", block=True), custom.CarParamsSP)
    cloudlog.info("controlsd_ext got CarParamsSP")

    # FORK(SPEED-LIMIT): longitudinalPlanSP, for the 'now' arm's cluster flash (sla-flash). controlsd checks no service
    # list as a whole (all_checks only names lateralTorqueParameters), so the subscription changes nothing else.
    self.sm_services_ext = ['radarState', 'selfdriveStateSP', 'longitudinalPlanSP']
    self.pm_services_ext = ['carControlSP']

  def initialize_lateral_control(self, lac, CI, dt):
    if self.CP.lateralTuning.which() == 'torque' and self.params.get("TorqueControlTune") == 0.0:
      return LatControlTorqueV0(self.CP, self.CP_SP, CI, dt)
    return lac

  def get_params_sp(self, sm: messaging.SubMaster) -> None:
    if time.monotonic() - self._param_update_time > PARAMS_UPDATE_PERIOD:
      self.blinker_pause_lateral.get_params()

      if self.CP.lateralTuning.which() == 'torque':
        self.lat_delay = get_lat_delay(self.params, sm["lateralDelay"].lateralDelay)

      self._param_update_time = time.monotonic()

  def get_lat_active(self, sm: messaging.SubMaster) -> bool:
    self.lat_active = self._get_lat_active(sm)
    return self.lat_active

  def _get_lat_active(self, sm: messaging.SubMaster) -> bool:
    if self.blinker_pause_lateral.update(sm['carState']):
      return False

    ss_sp = sm['selfdriveStateSP']
    if ss_sp.mads.available:
      return bool(ss_sp.mads.active)

    # MADS not available, use stock state to engage
    return bool(sm['selfdriveState'].active)

  @staticmethod
  def get_lead_data(src: log.RadarState.LeadData) -> dict:
    return {
      'dRel': src.dRel,
      'yRel': src.yRel,
      'vRel': src.vRel,
      'aRel': src.deprecated.aRel,
      'vLead': src.vLead,
      'dPath': src.deprecated.dPath,
      'vLat': src.deprecated.vLat,
      'vLeadK': src.vLeadK,
      'aLeadK': src.aLeadK,
      'fcw': src.deprecated.fcw,
      'status': src.present,
      'aLeadTau': src.aLeadTau,
      'modelProb': src.modelProb,
      'radar': src.radar,
      'radarTrackId': src.radarTrackId,
    }

  def state_control_ext(self, sm: messaging.SubMaster, lac_log=None, LaC=None) -> custom.CarControlSP:
    if sm.recv_frame['radarState'] != self._lead_frame:
      self._lead_frame = sm.recv_frame['radarState']
      self._leads = (self.get_lead_data(sm['radarState'].leadOne), self.get_lead_data(sm['radarState'].leadTwo))

    # MADS state
    mads_src = sm['selfdriveStateSP'].mads
    mads = {
      'state': mads_src.state,
      'enabled': mads_src.enabled,
      'active': mads_src.active,
      'available': mads_src.available,
    }

    # ICBM state
    icbm_src = sm['selfdriveStateSP'].intelligentCruiseButtonManagement
    icbm = {
      'state': icbm_src.state,
      'sendButton': icbm_src.sendButton,
      'vTarget': icbm_src.vTarget,
    }

    CC_SP = custom.CarControlSP.new_message(leadOne=self._leads[0], leadTwo=self._leads[1], mads=mads,
                                            intelligentCruiseButtonManagement=icbm)

    # Lateral controller state for the car layer. The CarController cannot see
    # controlsState, and the LIN-bus gateway needs the integrator over SP_HUD_STATUS v2
    # to refuse its first engagement while |i| is large. Only torque/PID states carry an
    # integrator; the angle controller's log has no such field and reports zero.
    fields = lac_log.schema.fieldnames if (lac_log is not None and hasattr(lac_log, 'schema')) else ()
    if lac_log is not None and 'i' in fields:
      CC_SP.lateralControl.integrator = float(lac_log.i)
      CC_SP.lateralControl.saturated = bool(lac_log.saturated)
    # FORK(LKAS-GATEWAY): what 0x500 OP_SATURATED carries - selfdrived's steerSaturated decision, not the raw
    # timer (steer_saturated.py). Same inputs selfdrived uses, one frame earlier: it reads this frame's
    # controlsState (curvature, lac) on its next carState. curvature is controlsd's (Controls sets it in
    # state_control, before this runs). Evaluated every frame so the 2 s steering-press window is never missed.
    if lac_log is not None and hasattr(lac_log, 'saturated') and hasattr(lac_log, 'active'):
      CS = sm['carState']
      CC_SP.lateralControl.steerSaturated = self.steer_saturated.update(
        bool(CS.steeringPressed), bool(lac_log.active), bool(lac_log.saturated), float(CS.vEgo),
        float(getattr(self, 'curvature', 0.0)), float(sm['modelV2'].action.desiredCurvature), bool(self.CP.notCar))
    if LaC is not None:
      CC_SP.lateralControl.integratorFrozen = bool(getattr(LaC, 'integrator_frozen', False))

    CC_SP.speedLimitNowFlash = self.now_flash_speed(sm)  # FORK(SPEED-LIMIT): sla-flash

    return CC_SP

  def now_flash_speed(self, sm) -> float:
    """FORK(SPEED-LIMIT): sla-flash. The set speed the cluster flashes (m/s, 0 = none) while Speed Limit Assist holds a
    press made at 'now' or, since limit-1227, asks for a new limit: the plan's flashSpeed while the plan is still
    arriving, held NOW_FLASH_HOLD_FRAMES cycles after it drops so the take hands over to the new set speed with no
    frame of the old one (now_confirm.NowFlashHold). Only the honda carcontroller reads it, for openpilot's own
    ACC_HUD."""
    hold = getattr(self, 'now_flash', None)
    if hold is None:   # built without __init__ (tests): no flash yet
      hold = self.now_flash = NowFlashHold()
    alive = getattr(sm, 'alive', None)
    flash = 0.
    if alive is not None and alive.get('longitudinalPlanSP', False):
      flash = float(sm['longitudinalPlanSP'].speedLimit.assist.flashSpeed)
    return hold.update(flash)

  @staticmethod
  def publish_ext(CC_SP: custom.CarControlSP, sm: messaging.SubMaster, pm: messaging.PubMaster) -> None:
    cc_sp_send = messaging.new_message('carControlSP')
    cc_sp_send.valid = sm['carState'].canValid
    cc_sp_send.carControlSP = CC_SP

    pm.send('carControlSP', cc_sp_send)

  def run_ext(self, sm: messaging.SubMaster, pm: messaging.PubMaster, lac_log=None, LaC=None) -> None:
    CC_SP = self.state_control_ext(sm, lac_log, LaC)
    self.publish_ext(CC_SP, sm, pm)
