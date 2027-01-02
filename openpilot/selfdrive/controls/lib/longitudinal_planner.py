#!/usr/bin/env python3
import numpy as np

import openpilot.cereal.messaging as messaging
from opendbc.car.interfaces import ACCEL_MIN, ACCEL_MAX
from openpilot.common.constants import CV
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.selfdrive.controls.lib.accel_boost import AccelBoost
from openpilot.selfdrive.controls.lib.curve_speed import CurveSpeed
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import LongitudinalMpc, LongitudinalPlanSource
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import T_IDXS as T_IDXS_MPC
from openpilot.selfdrive.controls.lib.drive_helpers import CONTROL_N, get_accel_from_plan, should_stop
from openpilot.selfdrive.car.cruise import V_CRUISE_MAX, V_CRUISE_UNSET
from openpilot.common.swaglog import cloudlog

from openpilot.sunnypilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlannerSP
from openpilot.sunnypilot.selfdrive.controls.lib.stopping_tune import STOPPING_SPEED  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.controls.lib.e2e_stop import E2EStopEntry, e2e_stop_applies  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.controls.lib.held_lead import real_lead  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.controls.lib.reentry_ramp import ReentryRamp, lead_decel, reentry_ramp_applies  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.common.params import Params  # FORK(CLOSE-FOLLOW)
from openpilot.sunnypilot.selfdrive.controls.lib.close_follow import CloseFollow, close_follow_applies, read_mode  # FORK(CLOSE-FOLLOW)
from openpilot.sunnypilot.selfdrive.controls.lib.lead_brake_assist import lead_brake_planner  # FORK(LEAD-BRAKE)
from openpilot.sunnypilot.selfdrive.controls.lib.stop_gap import StopGap, stop_gap_applies  # FORK(STOP-GAP)
from openpilot.sunnypilot.selfdrive.controls.lib.follow_time import elesys_follow_time, get_t_follow  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.controls.lib.speed_hold import SpeedHold, speed_hold_applies  # FORK(HONDA_ACCORD_9G_AU)
from opendbc.car.honda.values import HONDA_ELESYS  # FORK(HONDA_ACCORD_9G_AU): the accel boost and radar-only lead gates

J_CRUISE_VALS = [1.6, 1.2, 0.8, 0.6]
J_CRUISE_BP = [0., 10.0, 25., 40.]
A_CRUISE_MIN = -0.5
A_FORCE_DECEL_MIN = -1.2  # unresponsive driver, soft disable
CONTROL_N_T_IDX = ModelConstants.T_IDXS[:CONTROL_N]
# FORK(CLOSE-FOLLOW): the model's throttle permission, as the planner computed it before sync1207 (upstream removed
# allow_throttle with chill mode). It now feeds close follow only (Inhibit.coast), never the plan's own candidates.
ALLOW_THROTTLE_THRESHOLD = 0.4
MIN_ALLOW_THROTTLE_SPEED = 2.5


def elesys_accel_boost_off(CP) -> bool:
  """FORK(HONDA_ACCORD_9G_AU): upstream's personality accel boost (#39248/#39440) is off on the Elesys Accord unless the
  ElesysAccelBoost param is set (sync1207 decision D4). A positive bias on the e2e candidate is the 'less brake, stops
  later' direction the red-light work is still on. Every other car runs the boost, as upstream."""
  if CP.carFingerprint not in HONDA_ELESYS:
    return False
  try:
    return not Params().get_bool("ElesysAccelBoost")
  except Exception:
    return True


def get_cruise_accel(v_cruise, v_ego, a_cruise_prev, a_target_prev, dt, a_min=A_CRUISE_MIN):
  target_accel = np.clip(v_cruise - v_ego, a_min, ACCEL_MAX)
  j_cruise = np.interp(v_ego, J_CRUISE_BP, J_CRUISE_VALS)
  target_accel = float(np.clip(target_accel, min(a_cruise_prev, a_target_prev) - j_cruise * dt, a_cruise_prev + j_cruise * dt))

  return target_accel


class LongitudinalPlanner(LongitudinalPlannerSP):
  def __init__(self, CP, CP_SP, init_v=0.0, init_a=0.0, dt=DT_MDL):
    self.CP = CP
    self.mpc = LongitudinalMpc(dt=dt)
    LongitudinalPlannerSP.__init__(self, self.CP, CP_SP, self.mpc)
    self.fcw = False
    self.dt = dt
    self.accel_boost = AccelBoost()
    # FORK(HONDA_ACCORD_9G_AU): read once; while off, neither update() nor reset() runs (elesys_accel_boost_off)
    self.accel_boost_off = elesys_accel_boost_off(CP)
    self.curve_speed = CurveSpeed(dt)
    self.allow_throttle = True  # FORK(CLOSE-FOLLOW): close follow's only (ALLOW_THROTTLE_THRESHOLD)
    # FORK(HONDA_ACCORD_9G_AU): relaxed keeps 1.75 s on HONDA_ELESYS (follow_time.py, sync1207 D5); upstream's elsewhere
    self.elesys_follow_time = elesys_follow_time(CP)
    # FORK(HONDA_ACCORD_9G_AU): upstream's MPC mixes the model's predicted lead accel into the radar's lead (#39445/#39525,
    # process_lead() in long_mpc.py). On HONDA_ELESYS it is given no model leads, so it follows radarState's leads alone,
    # as before sync1207: the owner's choice for the first release on openpilot 1.0. To take upstream's fusion on
    # this car, drop this condition - the plan's MPC, close follow's and the lead brake's comparison all solve with
    # mpc_model. Every other car has the fusion.
    self.mpc_radar_only = CP.carFingerprint in HONDA_ELESYS

    self.v_desired_filter = FirstOrderFilter(init_v, 2.0, self.dt)
    self.a_cruise = init_a
    self.output_a_target = init_a
    self.output_should_stop = False
    # FORK(HONDA_ACCORD_9G_AU): per-car stopping speed (stopping_tune.py); None keeps upstream's for every other car.
    self.v_ego_stopping = STOPPING_SPEED.get(CP.carFingerprint)
    # FORK(HONDA_ACCORD_9G_AU): the red-light stop entry at STOPPING_SPEED (e2e_stop.py); None on every other car, in stock
    # ACC mode and with HondaDynamicTuningEnabled off (no soft stop), which keeps upstream's e2e stop (v_ego < 0.3) bit for bit
    self.e2e_stop = E2EStopEntry(self.v_ego_stopping) if self.v_ego_stopping is not None and e2e_stop_applies(CP, CP_SP) else None
    # FORK(HONDA_ACCORD_9G_AU): the ramp-in after the driver lifts off the gas (reentry_ramp.py); None on every other
    # car and in stock ACC mode, which keeps upstream's plan bit for bit.
    self.reentry_ramp = ReentryRamp(dt) if reentry_ramp_applies(CP, CP_SP) else None
    # FORK(CLOSE-FOLLOW): close follow in queues (close_follow.py): live while the user's CloseFollow switch is on (the
    # default) AND (push14) the dash is in its 1-bar mode (selfdriveStateSP.closeFollowOneBar, distance_bars.py),
    # shadow (logged only) otherwise - the switch read here, then every 3 s and at every engage, the 1-bar mode every
    # plan, by close follow itself. None on every other car and in stock ACC mode: upstream's plan bit for bit.
    self.close_follow = None
    if close_follow_applies(CP, CP_SP):
      params = Params()
      self.close_follow = CloseFollow(read_mode(params), dt, params=params, one_bar_gate=True)
    # FORK(LEAD-BRAKE): brake sooner when the lead brakes hard (lead_brake_assist.py). None on every other car, in stock
    # ACC mode and with LeadBrakeAssistMode 0, which keeps upstream's plan bit for bit.
    self.lead_brake = lead_brake_planner(CP, CP_SP, dt)
    # FORK(STOP-GAP): a gentle queue stop finishes at the normal distance (stop_gap.py): below 2.5 m/s behind a stopped,
    # radar-tracked, camera-confirmed lead the plan may be raised by at most 0.3 m/s^2 toward a landing at 5.2 m. The stop
    # itself is today's - the same 0.8 m/s entry, never deferred. None on every other car, in stock ACC mode and with
    # HondaDynamicTuningEnabled off (no soft stop), which keeps upstream's plan bit for bit.
    self.stop_gap = StopGap(self.v_ego_stopping, dt) if (self.v_ego_stopping is not None and stop_gap_applies(CP, CP_SP)) else None

    # FORK(HONDA_ACCORD_9G_AU): keep the set speed on a free road (speed_hold.py, the ElesysSpeedHold switch): the model's
    # request is raised there, never once it asks for a shut pedal or the brakes. None on every other car, in stock ACC mode and
    # with upstream's boost on, which keeps the plan without it bit for bit.
    self.speed_hold = SpeedHold(Params(), dt) if self.accel_boost_off and speed_hold_applies(CP, CP_SP) else None

    self.v_desired_trajectory = np.zeros(CONTROL_N)
    self.a_desired_trajectory = np.zeros(CONTROL_N)
    self.j_desired_trajectory = np.zeros(CONTROL_N)

  def update(self, sm):
    LongitudinalPlannerSP.update(self, sm)

    v_ego = sm['carState'].vEgo
    personality = sm['selfdriveState'].personality
    v_cruise_kph = min(sm['carState'].vCruise, V_CRUISE_MAX)
    v_cruise = v_cruise_kph * CV.KPH_TO_MS
    a_cruise_min = A_CRUISE_MIN
    if sm['controlsState'].forceDecel:
      v_cruise = 0.0
      a_cruise_min = A_FORCE_DECEL_MIN

    long_control_off = sm['controlsState'].longControlState == LongCtrlState.off

    # Reset current state when not engaged, or user is controlling the speed
    reset_state = long_control_off if self.CP.openpilotLongitudinalControl else not sm['selfdriveState'].enabled
    # PCM cruise speed may be updated a few cycles later, check if initialized
    v_cruise_initialized = sm['carState'].vCruise != V_CRUISE_UNSET
    reset_state = reset_state or not v_cruise_initialized

    # FORK(CLOSE-FOLLOW): the model's throttle permission, for close follow only (ALLOW_THROTTLE_THRESHOLD)
    throttle_probs = sm['modelV2'].meta.disengagePredictions.gasPressProbs
    throttle_prob = throttle_probs[1] if len(throttle_probs) > 1 else 1.0
    self.allow_throttle = throttle_prob > ALLOW_THROTTLE_THRESHOLD or v_ego <= MIN_ALLOW_THROTTLE_SPEED

    if reset_state:
      self.v_desired_filter.x = v_ego
      self.output_a_target = np.clip(sm['carState'].aEgo, ACCEL_MIN, ACCEL_MAX)
      self.a_cruise = self.output_a_target
      if not self.accel_boost_off:  # FORK(HONDA_ACCORD_9G_AU)
        self.accel_boost.reset()
      self.curve_speed.reset()

    # Prevent divergence, smooth in current v_ego
    self.v_desired_filter.x = max(0.0, self.v_desired_filter.update(v_ego))

    # No change cost when user is controlling the speed, or when standstill
    prev_accel_constraint = not (reset_state or sm['carState'].standstill)

    # Get new v_cruise and a_target from Smart Cruise Control and Speed Limit Assist
    prev_output_a_target = self.output_a_target  # the cruise law's lower bound, before update_targets reseeds it
    v_cruise, self.output_a_target = LongitudinalPlannerSP.update_targets(self, sm, self.v_desired_filter.x, self.output_a_target, v_cruise)

    self.mpc.set_weights(prev_accel_constraint, personality=personality)
    if self.CP.openpilotLongitudinalControl:
      self.mpc.set_cur_state(self.v_desired_filter.x, self.output_a_target)
      mpc_model = None if self.mpc_radar_only else sm['modelV2']  # FORK(HONDA_ACCORD_9G_AU): no model leads on HONDA_ELESYS
    else:
      self.mpc.set_cur_state(v_ego, sm['carState'].aEgo)
      mpc_model = None
    # FORK(LEAD-BRAKE): the MPC's radarState - the projected leadOne in mode 2 (live), radarState itself in mode 1 (shadow).
    # Anything else that solves an MPC on the lead in this plan must be handed radar_state, not sm['radarState'], and
    # mpc_model, not sm['modelV2'].
    # Between set_cur_state() and the solve, as before sync1207: before_mpc() snapshots the warm start the solve uses.
    radar_state = sm['radarState']
    if self.lead_brake is not None:
      radar_state = self.lead_brake.before_mpc(radar_state, self.mpc, v_ego, personality, prev_accel_constraint,
                                               sm['modelV2'], sm.logMonoTime['radarState'], mpc_model=mpc_model)
    # FORK(HONDA_ACCORD_9G_AU): the personality's follow time through follow_time.py (relaxed 1.75 s on HONDA_ELESYS)
    self.mpc.update(mpc_model, radar_state, personality=personality,
                    t_follow=get_t_follow(personality, self.elesys_follow_time))

    self.v_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.v_solution)
    self.a_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.a_solution)
    self.j_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC[:-1], self.mpc.j_solution)

    # TODO counter is only needed because radar is glitchy, remove once radar is gone
    self.fcw = self.mpc.crash_cnt > 2 and not sm['carState'].standstill
    if self.fcw:
      cloudlog.info("FCW triggered")

    # Save starting point for next iteration
    a_prev = self.output_a_target

    action_t =  self.CP.longitudinalActuatorDelay + DT_MDL
    # FORK(HONDA_ACCORD_9G_AU): the model is always a candidate. Upstream removed chill mode (#39097) and DEC (#2056); the
    # fork's planner hooks (close follow, e2e_stop) still take the flag, and before sync1207 it was True on every frame
    # of this car (ExperimentalMode on, DEC off).
    is_e2e = True
    # FORK(CLOSE-FOLLOW): close follow's own MPC (a closer follow time below the hand-back, 17-22 km/h) beside the plan's,
    # from the same state. Live blends its trajectory in by the gap's authority - the plan's own while it is out; shadow
    # only records the call and runs it in publish_deferred(), after plannerd's sends, and only logs it (close_follow.py).
    if self.close_follow is not None:
      cf_trajectories = self.close_follow.update_mpc(sm, reset_state, self.v_desired_filter.x, self.output_a_target,
                                                     prev_accel_constraint, self.fcw, self.mpc,
                                                     (self.v_desired_trajectory, self.a_desired_trajectory,
                                                      self.j_desired_trajectory),
                                                     CONTROL_N_T_IDX, action_t, is_e2e, self.allow_throttle,
                                                     radar_state=radar_state,  # FORK(LEAD-BRAKE): the MPC's view of the lead
                                                     mpc_model=mpc_model)
      if self.close_follow.live:
        self.v_desired_trajectory, self.a_desired_trajectory, self.j_desired_trajectory = cf_trajectories

    output_a_target_mpc = get_accel_from_plan(self.v_desired_trajectory, self.a_desired_trajectory, CONTROL_N_T_IDX,
                                              action_t=action_t)
    output_should_stop_mpc = should_stop(v_ego, output_a_target_mpc, v_ego_stopping=self.v_ego_stopping)  # FORK(HONDA_ACCORD_9G_AU)
    curve_offset = self.curve_speed.update(sm['modelV2'], sm['vehicleParameters'].roll)
    output_a_target_e2e = sm['modelV2'].action.desiredAcceleration + curve_offset
    output_should_stop_e2e = sm['modelV2'].action.shouldStop

    # FORK(HONDA_ACCORD_9G_AU): at a red light ask to stop below 0.8 m/s, as the MPC already does behind a lead, once the
    # model's own plan is below 0.1 m/s 2 s out and the grade is -2.5..+1 deg; latched while should_stop holds. The model's
    # own flag passes through untouched; only the e2e candidate's stop flag changes, never an accel (e2e_stop.py)
    if self.e2e_stop is not None:
      orientation = sm['carControl'].orientationNED
      output_should_stop_e2e = self.e2e_stop.update(v_ego, output_a_target_e2e, output_should_stop_e2e, sm['modelV2'].velocity.x,
                                                    is_e2e and not reset_state,
                                                    pitch=orientation[1] if len(orientation) == 3 else None)
      if self.e2e_stop.log_line is not None:
        cloudlog.info(self.e2e_stop.log_line)

    self.a_cruise = get_cruise_accel(v_cruise, self.v_desired_filter.x, self.a_cruise, prev_output_a_target, self.dt, a_cruise_min)
    cruise_should_stop = should_stop(v_ego, self.a_cruise, v_ego_stopping=self.v_ego_stopping)  # FORK(HONDA_ACCORD_9G_AU)

    # FORK(HONDA_ACCORD_9G_AU): upstream's accel boost (#39248/#39440) runs here, before close follow's lift (which starts
    # from the boosted accel), where the fork's gas override boost ran before sync1207; never while accel_boost_off
    if not self.accel_boost_off:
      output_a_target_e2e = self.accel_boost.update(sm, output_a_target_e2e, curve_offset)

    # FORK(HONDA_ACCORD_9G_AU): the set speed on a free road: raises the e2e candidate only, so the MPC's and the cruise
    # law's still bound it in the min() below; the model's own request once it asks for a shut pedal or less (speed_hold.py)
    if self.speed_hold is not None:
      output_a_target_e2e = self.speed_hold.update(sm, output_a_target_e2e, v_cruise, curve_offset, not reset_state, self.limit_hold)

    # FORK(CLOSE-FOLLOW): the lift - the model's e2e accel toward close follow's MPC candidate, never past it or
    # cruise. Live takes it as the e2e candidate; shadow records it for publish() and only logs it (close_follow.py)
    if self.close_follow is not None:
      cf_e2e = self.close_follow.update_lift(sm, output_a_target_e2e, self.a_cruise, is_e2e, self.allow_throttle, self.fcw)
      if self.close_follow.live:
        output_a_target_e2e = cf_e2e

    candidates = [(output_a_target_mpc, self.mpc.source, output_should_stop_mpc),
                  (self.a_cruise, LongitudinalPlanSource.cruise, cruise_should_stop),
                  (output_a_target_e2e, LongitudinalPlanSource.e2e, output_should_stop_e2e)]

    output_a_target, self.mpc.source, _ = min(candidates, key=lambda c: c[0])
    if self.close_follow is not None:  # FORK(CLOSE-FOLLOW): what its candidates' min() would have been, for the log
      self.close_follow.finish(output_a_target, candidates[0][1], self.a_cruise, is_e2e)
    # FORK(LEAD-BRAKE): the plan the other way (mode 1: with the projection; mode 2: without), for CustomReserved13
    if self.lead_brake is not None:
      self.lead_brake.after_plan(output_a_target, [c[0] for c in candidates], action_t, self.fcw, sm['carState'].standstill,
                                 not reset_state, v_ego)
    # FORK(HONDA_ACCORD_9G_AU): for 1.5 s after the driver lifts off the gas the plan may fall at most 1.5 m/s^3, from
    # min(aEgo, 0); skipped on FCW, the MPC's crash flag, a plan (or the MPC's next 2.5 s) under -2.0, or a lead
    # braking harder than that (reentry_ramp.py)
    if self.reentry_ramp is not None:
      output_a_target = self.reentry_ramp.update(reset_state, v_ego, sm['carState'].aEgo, output_a_target,
                                                 min(output_a_target_mpc, float(np.min(self.a_desired_trajectory))),
                                                 self.fcw, self.mpc.crash_cnt, sm['carState'].gasPressed,
                                                 lead_decel((radar_state.leadOne, radar_state.leadTwo) +
                                                            # FORK(LEAD-BRAKE): mode 2, the lead it acted on a moment ago
                                                            (self.lead_brake.still_braking() if self.lead_brake is not None else ())))
    # FORK(STOP-GAP): after the min() and the re-entry ramp, before shouldStop. Changes the plan's accel only (raised by at
    # most 0.3 m/s^2; after a lift, the catch lowers it by at most as much); the candidates' stop flags are never touched.
    if self.stop_gap is not None:
      md = sm['modelV2']
      cam = md.leadsV3[0] if len(md.leadsV3) else None
      ned = sm['carControl'].orientationNED
      output_a_target = self.stop_gap.update(not reset_state, v_ego, output_a_target,
                                             output_should_stop_mpc or cruise_should_stop, sm['radarState'].leadOne,
                                             cam.prob if cam is not None else 0.0,
                                             cam.x[0] if (cam is not None and len(cam.x)) else float('nan'),
                                             sm['carState'].standstill, ned[1] if len(ned) == 3 else 0.0,
                                             self.fcw, self.mpc.crash_cnt, sm['carState'].gasPressed)
      if self.stop_gap.log_line is not None:
        cloudlog.info(self.stop_gap.log_line)
    self.output_should_stop = any(should_stop for _, _, should_stop in candidates)
    self.output_a_target = np.clip(output_a_target, ACCEL_MIN, ACCEL_MAX)

    self.v_desired_filter.x = self.v_desired_filter.x + self.dt * (self.output_a_target + a_prev) / 2.0

  def publish(self, sm, pm):
    plan_send = messaging.new_message('longitudinalPlan')

    plan_send.valid = sm.all_checks()

    longitudinalPlan = plan_send.longitudinalPlan
    longitudinalPlan.modelMonoTime = sm.logMonoTime['modelV2']
    longitudinalPlan.processingDelay = (plan_send.logMonoTime - sm.logMonoTime['modelV2']) / 1e9
    longitudinalPlan.solverExecutionTime = self.mpc.solve_time

    longitudinalPlan.speeds = self.v_desired_trajectory.tolist()
    longitudinalPlan.accels = self.a_desired_trajectory.tolist()
    longitudinalPlan.jerks = self.j_desired_trajectory.tolist()

    # FORK(HONDA_ACCORD_9G_AU): a held lead (radard's clutter guard, held_lead.py) is no lead to show or learn from;
    # upstream's leadOne or leadTwo, each through real_lead()
    longitudinalPlan.hasLead = real_lead(sm['radarState'].leadOne) or real_lead(sm['radarState'].leadTwo)
    longitudinalPlan.longitudinalPlanSource = self.mpc.source
    longitudinalPlan.fcw = self.fcw

    longitudinalPlan.aTarget = float(self.output_a_target)
    longitudinalPlan.shouldStop = bool(self.output_should_stop)
    longitudinalPlan.allowBrake = True

    pm.send('longitudinalPlan', plan_send)

    self.publish_longitudinal_plan_sp(sm, pm)
    if self.lead_brake is not None:  # FORK(LEAD-BRAKE)
      self.lead_brake.publish(pm, plan_send.valid, self.output_a_target)

  def publish_deferred(self, pm):
    """FORK(CLOSE-FOLLOW): plannerd calls this once longitudinalPlan, longitudinalPlanSP and driverAssistance are sent.
    Shadow runs close follow here (its second MPC solve never delays a message controlsd acts on; live it ran inline in
    update()), then customReserved15, what close follow did (would do)."""
    if self.close_follow is not None:
      self.close_follow.run_deferred()
      self.close_follow.publish(pm)
