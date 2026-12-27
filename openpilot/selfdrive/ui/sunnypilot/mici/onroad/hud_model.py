"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): what the comma 4 HUD shows, decided from the messages - no drawing here (hud_alerts.py, hud_bar.py and
hud_renderer.py draw it), so every rule is testable without a window.

Round 5 (2026-10-09, the owner's option A) removed the live speed, the speed-limit sign with its school-zone lamps and
electronic-sign styling, and the next lower limit, with their settings: the car's own dash has the speed. Nothing on the
screen marks a school zone now. 2026-12-27: the stop timer and the planned stop's distance are gone too (hud_settings.py),
and the coming limit, its question and the curve moved from the camera picture into the black side panel (hud_bar.py).

THE COMING LIMIT (HudApproachingLimit, ApproachState; drawn by hud_bar.py), from:
  longitudinalPlanSP    the resolver's limit (speedLimitLast while valid or last-valid), source map: a car-sourced limit
                        is never paired with a map look-ahead, as sunnypilot's own sign does. Missing or stale: nothing.
  liveMapDataSP         the next limit (speedLimitAhead*, exactly what mapd published - never nswZone's own look-ahead,
                        which mapd deliberately does not publish while dead reckoning in a tunnel, where the look-ahead
                        gave limits that never came). nswZone.state 4 or 7 (dead reckoning, or GPS still lost after it):
                        nothing, whatever else says so. Missing or stale: nothing.
                        It arrives once a second: between messages the distance is run down by the car's own speed (vEgo),
                        for at most one period, so its line runs out smoothly instead of in ~30 m steps.
  carState              vEgo, standstill: never at a standstill.
A limit LOWER or HIGHER than the one now in force, once it is within 15 s of travel or 500 m (next_window_m). While the
same change is coming its distance only counts down - unless mapd's figure comes back up by more than one period's
run-down plus APPROACH_JUMP_M, which is news (the map matched it elsewhere), taken as it is.
When the look-ahead stops giving it, what happens depends on how far away it was (the last distance shown, run down by
vEgo since):
  REACHED - within APPROACH_NEAR_S of travel, or under sunnypilot's 'Near' (50 m, 100 ft): HELD, drawn 'now', until the
            resolver's limit becomes it (the question at the sign takes over in the same place), for at most
            APPROACH_HOLD_S after the look-ahead ended: mapd stops giving a limit up to a second before it is in force,
            and the panel would be empty for that second.
  WAITING - the map already has another limit here and plannerd holds the change back for a second (change_hold.py): a
            limit announced beyond it is not the next one, so the panel is empty until the new one is in force or asked
            for (waiting_limit, now_confirm's `pending`: the planner drops the same one on the same message).
  further out - a 1 Hz message missed, the window shrinking as the car slows: the distance keeps running down, drawn as
            a distance, for at most APPROACH_GAP_S; it becomes held if it reaches the change in that time, and goes if
            not. Never a jump to 'now' (route 10f t 196.7-202.2, braking for a red light with the 70 still 40-65 m off:
            'now' for 8 s for a limit that never came, before round 5's fix round 1).

COMPACT ALERTS (HudCompactLimitPrompts / HudCompactDisengage / HudCompactTurn, drawn by hud_alerts.py): an alert is drawn
small only when its FULL ALERT TYPE (event name AND event type, COMPACT_TYPES) is in an enabled group below AND it is
AlertStatus.normal AND VisualAlert.none AND it is not an 'openpilot Unavailable'. Anything else - any critical or
userPrompt alert, any 'take control' or steer-required one but the two named below, AEB / FCW, a no-entry ('openpilot
unavailable', which is itself normal / LOW / none, so the status test alone would not stop it), the UI's own 'system
unresponsive' alerts (no event name), an alert upstream adds tomorrow, under a new name or a new type of a listed one -
is drawn exactly as stock.
test_hud_cluster walks every event, proves no listed one can be anything but normal / LOW / none, and fails if a listed
name gains or loses an event type.

THE TWO TAKE-CONTROL PROMPTS (HudStoppedBanner, PROMPT_TYPES; 2026-12-26). The two orange userPrompt / LOW alerts this car
raises in ordinary driving are the only exceptions to 'any userPrompt is stock', each under its one full type AND its
one status AND its one visual:
  manualRestart         'TAKE CONTROL / Resume Driving Manually', up for the whole of every stop: nothing over the road,
                        also when the car ahead moves off. Upstream's orange wheel says it (augmented_road_view).
  steerSaturated        'take control / turn exceeds limit': STEER_LIMIT_ALERT picks a small orange banner (and the orange
                        wheel) or the orange wheel alone. The sound is soundd's, from selfdriveState: untouched.
With the setting off both are upstream's full-screen alerts.

THE CURVE (HudCurve, CurveState; drawn by hud_bar.py), what feeds it and what a missing message does:
  modelV2               the predicted yaw rate, for the curve's direction. Missing: the arrow keeps its last one.
  longitudinalPlanSP    smart cruise control: the curve while vision is entering/turning, or the map is turning, AND it
                        is the target the cruise speed is limited by (longitudinalPlanSource sccVision / sccMap), with
                        its vTarget - openpilot's own target speed for the curve - and only while that target is under
                        the car's speed (it appears 2 km/h under, goes 3 km/h over: the car is slowing for it).
                        The driver taking over (smart cruise control overriding, or carControl.longActive off) hides it
                        on the frame.
  customReserved11      FORK(BENDS): the bend ease (bend_ease.py, the Elesys Accord only). Live, it takes over the
                        cruise target AS sccVision, whatever SCC-V's own state - so while it says it is live, limiting
                        and in an episode, the curve is its vGoal (the speed its target is heading for), not SCC-V's.
  carState              vEgo; at a standstill nothing is shown.
Missing or stale (not this drive, or no longer arriving): longitudinalPlanSP or carState - no curve.
The curve's figure is held so it can be read: it moves in 5 km/h (5 mph) steps with a margin before it changes.
FORK(CLOSE-FOLLOW) release13: close follow's mark at the foot of the confidence ball's strip (CloseFollowCue,
HudCloseFollow; hud_close_follow.py draws it) is from customReserved15 - while close follow is live and raising the plan
(following closer than without it); gone on the frame close follow drops out or openpilot disengages.
"""
import math
from dataclasses import dataclass

from openpilot.common.constants import CV
from openpilot.cereal import custom, log
from opendbc.car.structs import car
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import HudSettings
# FORK(SPEED-LIMIT): push9 - the coming limit's state machine is shared with the planner, which takes a press during
# 'now' as the confirm (speed_limit/now_confirm.py): ApproachState below is its ComingLimit fed from the UI's SubMaster,
# so the screen and the planner cannot disagree about 'now'. The geometry and the confirm's target live there too.
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.now_confirm import (  # noqa: F401 - re-exported
  APPROACH_GAP_S, APPROACH_HOLD_S, APPROACH_JUMP_M, APPROACH_NEAR_S, CRUISE_MAX_KPH, CRUISE_MIN_KPH, KM_TO_MILE,
  MAP_EXTRAPOLATE_MAX_S, NEAR_FT, NEAR_M, NEXT_MAX_M, NEXT_MAX_S, NSW_NO_LOOKAHEAD, OFFSET_FIXED, OFFSET_PERCENT,
  Approach, ComingLimit, confirm_target, cruise_min_kph, is_now, look_ahead, next_window_m, reached)

SpeedLimitSource = custom.LongitudinalPlanSP.SpeedLimit.Source
PlanSourceSP = custom.LongitudinalPlanSP.LongitudinalPlanSource
VisionState = custom.LongitudinalPlanSP.SmartCruiseControl.VisionState
MapState = custom.LongitudinalPlanSP.SmartCruiseControl.MapState
AlertStatus = log.SelfdriveState.AlertStatus
VisualAlert = car.CarControl.HUDControl.VisualAlert

# The coming limit's constants are imported above from speed_limit/now_confirm.py (push9), which the planner shares:
# NEXT_MAX_M / NEXT_MAX_S (500 m, 15 s: the window it shows from, next_window_m), MAP_EXTRAPOLATE_MAX_S (1 s:
# liveMapDataSP is 1 Hz, the distance is run down for at most one period, then held), APPROACH_HOLD_S (3 s: once the
# look-ahead ends at the change, the coming limit is held as 'now' this long at most for the resolver to take it -
# mapd's last look-ahead to the limit in force took 1.05 s on route 10f, and plannerd's 1 s stability hold,
# speed_limit/change_hold.py, comes on top), APPROACH_NEAR_S (2 s: the change is REACHED once the distance left is
# within this much travel ...), NEAR_M / NEAR_FT (... or under sunnypilot's 'Near', SpeedLimitRenderer._format_dist:
# 50 m / 100 ft, which is drawn 'now'), APPROACH_GAP_S (2 s: the look-ahead lost further out, the distance runs
# down by vEgo this long at most, then it goes), APPROACH_JUMP_M (10 m: mapd's figure coming back up by one period's
# run-down + this is noise, held; more is news), NSW_NO_LOOKAHEAD and reached().

# the two take-control prompts HudStoppedBanner draws small (above)
STANDSTILL_EVENT = 'manualRestart'
STEER_LIMIT_EVENT = 'steerSaturated'
# HOW 'turn exceeds limit' IS DRAWN, the one word to change:
#   "banner"  a small orange banner top left and the orange wheel
#   "wheel"   the orange wheel alone
STEER_LIMIT_ALERT = "banner"

# FORK(SPEED-LIMIT): sla-flash - a speed that is not set yet flashes, on the dash and in the side panel (hud_bar.py)
ARM_FLASH_ON_S = 0.4    # lit 0.4 s ...
ARM_FLASH_OFF_S = 0.2   # ... dim 0.2 s - the Elesys radar's own CRUISE_SPEED flash (4 frames N, 2 blank at 10 Hz),
#                         1.67 Hz, under the 3 Hz photosensitivity line
ARM_FLASH_FLOOR = 0.25  # dim, not gone: the screen is where the driver reads the number, so it stays legible

# the compact alerts, by event name (hud_alerts.py draws them), each only under the one event type it has today
# (COMPACT_TYPES): a new type of a listed name - a '/noEntry' 'openpilot Unavailable', which is normal / LOW / none like
# these - would otherwise be drawn compact, under these banners' words or as nothing at all.
# 'press + (or -) to confirm speed limit': nothing over the road either - the side panel's box asks (hud_bar.py). On a car
# whose own cruise control has the speed it asks for a set speed, not a key, and no box does: a banner
CONFIRM_EVENT = 'speedLimitPreActive'
# the set speed was changed: nothing over the road - the stock MAX number shows the new set speed
COMPACT_QUIET = frozenset({'speedLimitActive', 'speedLimitChanged', 'speedLimitPending'})
COMPACT_LIMIT = COMPACT_QUIET | {CONFIRM_EVENT}
# The driver's own disengagement, which these normal alerts spell out: the cancel button ending cruise with lane
# centering kept (mads.py), the LKAS button ending lane centering with cruise on. Every other normal alert that ends or refuses
# something is not the driver's doing (speedTooLow 'openpilot Canceled', HIGH), refuses an engagement
# (pedalPressedAlertOnly, 'openpilot Unavailable'), or is a fault (lkasGatewayEpsLatchedReminder, steerUnavailable,
# accFaulted): those stay full screen. lkasDisable, buttonCancel and pcmDisable draw nothing anyway (AlertSize.none).
COMPACT_DISENGAGE = frozenset({'manualLongitudinalRequired', 'manualSteeringRequired'})
COMPACT_TURN = frozenset({'laneTurnLeft', 'laneTurnRight'})
# the one event type each listed name is raised with (events.py / sunnypilot's events.py); test_hud_cluster fails if
# either table gives a listed name any other
COMPACT_TYPES = dict.fromkeys(COMPACT_LIMIT | COMPACT_TURN | {'manualLongitudinalRequired'}, 'warning')
COMPACT_TYPES['manualSteeringRequired'] = 'userDisable'
# the two prompts: the one (event type, visual) each is raised with, always userPrompt; anything else is stock
PROMPT_TYPES = {STANDSTILL_EVENT: ('warning', VisualAlert.none), STEER_LIMIT_EVENT: ('warning', VisualAlert.steerRequired)}
NO_ENTRY_TEXT = 'openpilot unavailable'   # NoEntryAlert's words: never compact, whatever its type
COMPACT_NONE, COMPACT_LIMIT_KIND, COMPACT_DISENGAGE_KIND, COMPACT_TURN_KIND = 0, 1, 2, 3
COMPACT_STANDSTILL_KIND, COMPACT_STEER_KIND = 4, 5
# the banners' words: the stock texts, shortened to fit top left ('Smart/Adaptive Cruise Control: OFF / Manual Speed
# Control Required', 'Automatic Lane Centering is OFF / Manual Steering Required', 'Turning Left')
COMPACT_TEXT = {
  'manualLongitudinalRequired': ("CRUISE OFF", "manual speed control"),
  'manualSteeringRequired': ("LANE CENTERING OFF", "manual steering"),
  'laneTurnLeft': ("TURNING LEFT", ""),
  'laneTurnRight': ("TURNING RIGHT", ""),
  STEER_LIMIT_EVENT: ("TAKE CONTROL", "turn exceeds limit"),
}


def received(sm, service: str, started_frame: int) -> bool:
  """Received at least once since this drive started."""
  return bool(sm.seen[service]) and sm.recv_frame[service] >= started_frame


def fresh(sm, service: str, started_frame: int) -> bool:
  """Received this drive and still arriving (SubMaster's alive: within its expected period)."""
  return received(sm, service, started_frame) and bool(sm.alive[service])


# ------------------------------------------------------------------------------------------- the coming limit
# Approach (limit, lower, dist, frac, held) and ComingLimit, the state machine, are now_confirm.py's (imported above).
def approach_text(dist_text: str, held: bool) -> str:
  """How far it is: sunnypilot's own rounding (SpeedLimitRenderer._format_dist, '180 m'), which says 'Near' close in -
  that, and a held limit, is 'now'."""
  return "now" if held or not dist_text[:1].isdigit() else dist_text


def resolver_map_limit(sm, started_frame: int, conv: float) -> int:
  """The limit in force as the resolver has it (display units), when it is a map limit; 0 otherwise."""
  if not fresh(sm, 'longitudinalPlanSP', started_frame):
    return 0
  res = sm['longitudinalPlanSP'].speedLimit.resolver
  if not (res.speedLimitValid or res.speedLimitLastValid) or res.source != SpeedLimitSource.map:
    return 0
  return max(0, int(round(res.speedLimitLast * conv)))


def waiting_limit(sm, started_frame: int, conv: float, limit: int) -> int:
  """The limit the map already has here while plannerd still holds the change from `limit` (resolver_map_limit) back
  (change_hold.py, 1 s), display units; 0 none. No field of the plan says it, and none has to: with source map the resolver
  takes liveMapDataSP.speedLimit as it is, and what the plan has is the held one."""
  if limit <= 0 or not fresh(sm, 'liveMapDataSP', started_frame):
    return 0
  lmd = sm['liveMapDataSP']
  if not getattr(lmd, 'speedLimitValid', False):   # (the planner's tests feed a look-ahead alone, with no such field)
    return 0
  here = max(0, int(round(lmd.speedLimit * conv)))
  return here if here != limit else 0


def approach_now(sm, *, started_frame: int, is_metric: bool, limit: int, map_age_s: float) -> Approach | None:
  """What mapd's look-ahead says this frame, before any hold: a limit other than `limit` (the resolver's map limit, display
  units) within the window, or None (now_confirm.look_ahead, on this SubMaster). Pure."""
  cs, lmd = sm['carState'], sm['liveMapDataSP']
  return look_ahead(limit=limit, map_ok=fresh(sm, 'liveMapDataSP', started_frame), car_ok=fresh(sm, 'carState', started_frame),
                    standstill=bool(cs.standstill), ahead_valid=bool(lmd.speedLimitAheadValid),
                    ahead_ms=float(lmd.speedLimitAhead), ahead_dist=float(lmd.speedLimitAheadDistance),
                    nsw_state=int(lmd.nswZone.state), v_ego=float(cs.vEgo), map_age_s=map_age_s, is_metric=is_metric)


def press_words(lower: bool, target: int) -> str:
  """FORK(SPEED-LIMIT): push9's words for the press 'now' takes: 'press - to set 100' ('+' when not lower); '' with no
  target."""
  return f"press {'-' if lower else '+'} to set {target}" if target > 0 else ""


def now_prompt(limit: int, set_speed: int, *, is_metric: bool, offset_type: int = 0, offset_value: float = 0.0,
               pcm_cruise_speed: bool = True) -> str:
  """FORK(SPEED-LIMIT): push9. The press 'now' takes, in words: 'press - to set 100' when the set speed that limit gives
  is under the set speed, 'press + to set 100' over it; '' when neither (the set speed is already it). The number - and
  so the key - is the set speed the press gives once the limit is in force: the limit with the user's offset as the
  resolver adds it, clamped and rounded as the confirm stores it (now_confirm.confirm_target). Pure. Not drawn: the
  screen shows what the planner says it asks for (assist.askKey, hud_bar.py); this is the reference its offer is tested
  against (test_speed_limit_now_confirm.py)."""
  if limit <= 0 or set_speed <= 0:
    return ""
  target = confirm_target(limit, is_metric=is_metric, offset_type=offset_type, offset_value=offset_value,
                          pcm_cruise_speed=pcm_cruise_speed)
  if target <= 0 or target == set_speed:
    return ""
  return press_words(target < set_speed, target)


def arm_flash(t: float) -> float:
  """FORK(SPEED-LIMIT): sla-flash. A flashing number's strength t seconds into its flash: 1 for ARM_FLASH_ON_S, then
  ARM_FLASH_FLOOR for ARM_FLASH_OFF_S, repeating - lit first, the cluster's own rhythm. (A microsecond added so a frame
  clock that sums 0.05 s steps - 1.2 s as 1.1999999 - lands in the phase it means.)"""
  return 1.0 if (max(0.0, t) + 1e-6) % (ARM_FLASH_ON_S + ARM_FLASH_OFF_S) < ARM_FLASH_ON_S else ARM_FLASH_FLOOR


def plan_assist(sm, started_frame: int):
  """FORK(SPEED-LIMIT): longitudinalPlanSP's Speed Limit Assist while the plan is this drive's and still arriving, else
  None."""
  return sm['longitudinalPlanSP'].speedLimit.assist if fresh(sm, 'longitudinalPlanSP', started_frame) else None


def flash_speed(assist) -> float:
  """FORK(SPEED-LIMIT): the speed the dash flashes, m/s, 0: it is steady (assist.flashSpeed). Where the message does not
  have that field yet, the press held at 'now' - all the dash flashes then."""
  return 0.0 if assist is None else float(getattr(assist, 'flashSpeed', assist.armedSpeed))


class ApproachState:
  """The coming limit, frame by frame, with its run-down and hold: now_confirm.ComingLimit - the planner's 'now' is the
  same machine - fed from the UI's SubMaster, behind its settings. One per HUD; update() is idempotent within a frame
  (the same now)."""
  def __init__(self):
    self.core = ComingLimit()

  def reset(self) -> None:
    self.core.reset()

  @property
  def frame(self) -> Approach | None:
    return self.core.frame

  def update(self, sm, s: HudSettings, *, started_frame: int, now: float, is_metric: bool,
             speed_limit_mode_on: bool) -> Approach | None:
    if not (s.approaching_limit and speed_limit_mode_on):
      self.core.reset()
      return None
    conv = CV.MS_TO_KPH if is_metric else CV.MS_TO_MPH
    cs, lmd = sm['carState'], sm['liveMapDataSP']
    limit = resolver_map_limit(sm, started_frame, conv)
    return self.core.update(now, map_frame=sm.recv_frame['liveMapDataSP'], limit=limit,
                            map_ok=fresh(sm, 'liveMapDataSP', started_frame), car_ok=fresh(sm, 'carState', started_frame),
                            standstill=bool(cs.standstill), v_ego=float(cs.vEgo),
                            ahead_valid=bool(lmd.speedLimitAheadValid), ahead_ms=float(lmd.speedLimitAhead),
                            ahead_dist=float(lmd.speedLimitAheadDistance), nsw_state=int(lmd.nswZone.state),
                            is_metric=is_metric, pending=waiting_limit(sm, started_frame, conv, limit))


NOW_AFTER_S = 0.2   # longer than the planner's question can be behind the screen: 0.12 s with a plan one message late


class NowDelay:
  """The coming limit as drawn: 'now' only once it has lasted NOW_AFTER_S. The screen's own run-down reaches the last 50 m a
  few pictures before the planner's question does, and 'now' is for where nothing is asked. Until then the row stays as it
  was ('50 m'); a limit first seen inside the last 50 m has no row yet, and starts at the box, or as 'now' that much later.
  One per HUD, updated every frame, also under a question: when that goes, 'now' is old enough and shows at once."""
  def __init__(self):
    self._row: Approach | None = None                # the last one that had a distance
    self._since: tuple[int, float] | None = None     # the limit that is 'now', and since when

  def update(self, a: Approach | None, now: float, is_metric: bool) -> Approach | None:
    if a is None or not is_now(a, is_metric):
      self._row, self._since = a, None
      return a
    if self._since is None or self._since[0] != a.limit:
      self._since = (a.limit, now)
    if now - self._since[1] >= NOW_AFTER_S - 1e-6:   # (a frame clock that sums 0.05 s steps lands a hair under)
      return a
    return self._row if self._row is not None and self._row.limit == a.limit else None


# FORK(NSW-CAMERAS): the camera ahead, right of the MAX number's place (hud_renderer._draw_camera; HudCameraAlerts)
CAMERA_SERVICE = 'customReserved12'   # mapd's camera ahead (sunnypilot/mapd/live_map_data/nsw_map_data.py), 1 Hz
CAMERA_STATES = (2, 3)                # a camera ahead: found this tick, or held by mapd through a short gap
CAMERA_EXTRAPOLATE_S = 1.0            # between messages the distance is run down by vEgo, for at most one period ...
CAMERA_STALE_S = 2.5                  # ... and with no new message for this long, nothing is shown
CAMERA_MAX_M = 400.0                  # mapd looks this far along the road (matcher camera_ahead_m)
CAMERA_LABELS = {1: 'camera (map)', 2: 'red-light cam (map)', 3: 'school cam (map)'}


@dataclass(frozen=True)
class CameraAhead:
  kind: int     # 1 speed, 2 red light (incl. red-light speed), 3 school zone (nsw_zones/cameras.py KIND_*)
  dist: float   # m along the road, run down between messages
  label: str    # 'camera (map)': map data, which can be out of date


class CameraState:
  """The camera ahead, frame by frame: what mapd says (customReserved12, drawn only while it is this drive's and still
  arriving), its 1 Hz distance run down by the car's speed between messages, behind HudCameraAlerts. Nothing once the
  run-down reaches the camera, when mapd says none, or after CAMERA_STALE_S without a message. update() is idempotent
  within a frame."""
  def __init__(self):
    self._frame = -1
    self._base: tuple[float, float] | None = None  # (distance mapd said, when it arrived)

  def reset(self) -> None:
    self._frame = -1
    self._base = None

  def update(self, sm, s: HudSettings, *, started_frame: int, now: float) -> CameraAhead | None:
    if not s.camera or not fresh(sm, CAMERA_SERVICE, started_frame):
      self.reset()
      return None
    c = sm[CAMERA_SERVICE]
    kind = int(c.kind)
    if int(c.state) not in CAMERA_STATES or kind not in CAMERA_LABELS:
      self.reset()
      return None
    f = sm.recv_frame[CAMERA_SERVICE]
    if f != self._frame or self._base is None:
      self._frame = f
      self._base = (float(c.distance), now)
    d0, t0 = self._base
    age = now - t0
    if age > CAMERA_STALE_S:
      return None
    v = float(sm['carState'].vEgo) if fresh(sm, 'carState', started_frame) else 0.0
    dist = d0 - max(v, 0.0) * min(max(age, 0.0), CAMERA_EXTRAPOLATE_S)
    if not (0.0 < dist <= CAMERA_MAX_M + 1.0):
      return None
    return CameraAhead(kind, dist, CAMERA_LABELS[kind])


# ------------------------------------------------------------------------------------------- alerts
def event_name(alert) -> str:
  return alert.alert_type.split('/')[0] if alert is not None and alert.alert_type else ''


def _says_unavailable(alert) -> bool:
  """A NoEntryAlert: 'openpilot Unavailable' is its first line, or on the comma 4 its second (events_base swaps them)."""
  return any(str(getattr(alert, t, '') or '').strip().lower() == NO_ENTRY_TEXT for t in ('text1', 'text2'))


def compact_kind(alert, s: HudSettings) -> int:
  """Which compact group draws this alert (COMPACT_*_KIND), or COMPACT_NONE: the stock drawing. Only a listed EVENT NAME
  under its one recorded EVENT TYPE (COMPACT_TYPES) with its group's setting on, and only while the alert is normal, asks
  for no visual and is not an 'openpilot Unavailable': a listed event raised critical, userPrompt, steer-required or as a
  no-entry by some future table is drawn as stock. The two prompts (PROMPT_TYPES) likewise, but userPrompt with their own
  visual."""
  if alert is None or not alert.alert_type:
    return COMPACT_NONE
  name, _, event_type = alert.alert_type.partition('/')
  if name in PROMPT_TYPES:
    if not s.stopped_banner or _enum(alert.status) != AlertStatus.userPrompt or \
       (event_type, _enum(alert.visual_alert)) != PROMPT_TYPES[name] or _says_unavailable(alert):
      return COMPACT_NONE
    return COMPACT_STANDSTILL_KIND if name == STANDSTILL_EVENT else COMPACT_STEER_KIND
  if COMPACT_TYPES.get(name) != event_type or _enum(alert.status) != AlertStatus.normal or \
     _enum(alert.visual_alert) != VisualAlert.none or _says_unavailable(alert):
    return COMPACT_NONE
  if s.compact_limit and name in COMPACT_LIMIT:
    return COMPACT_LIMIT_KIND
  if s.compact_disengage and name in COMPACT_DISENGAGE:
    return COMPACT_DISENGAGE_KIND
  if s.compact_turn and name in COMPACT_TURN:
    return COMPACT_TURN_KIND
  return COMPACT_NONE


def frees_top_icons(alert, s: HudSettings) -> bool:
  """Drawn as nothing at all (the set speed changed, the confirm the side panel's box asks, the standstill prompt, 'turn
  exceeds limit' as the wheel alone): the stock MAX number may show, as with no alert."""
  kind = compact_kind(alert, s)
  return kind == COMPACT_STANDSTILL_KIND or (kind == COMPACT_STEER_KIND and STEER_LIMIT_ALERT == "wheel") or \
    (kind == COMPACT_LIMIT_KIND and (event_name(alert) in COMPACT_QUIET or not alert.text1 or confirm_lower(alert.text1) is not None))


def compact_text(alert) -> tuple[str, str]:
  """(line 1, line 2) of a compact banner: COMPACT_TEXT, or the alert's own words ('Speed Limit Assist: set to 130 km/h to
  engage' - the one confirm drawn as a banner - in two lines)."""
  line1, _, line2 = alert.text1.partition(": ")
  return COMPACT_TEXT.get(event_name(alert), (line1, (line2 or alert.text2).lower()))


def prompt_parts(text: str) -> tuple[str, str] | None:
  """'press - to set 100' as ('press', 'to set 100'): the words either side of the key; None when the text names no key.
  (Not drawn; a test reads now_prompt with it.)"""
  for key in (" - ", " + "):
    if key in text:
      before, after = text.split(key, 1)
      return before, after
  return None


def confirm_lower(text1: str) -> bool | None:
  """The direction the confirm text asks for: True '-', False '+', None neither (the PCM text)."""
  t = text1.lower()
  return True if "press -" in t else False if "press +" in t else None


# ------------------------------------------------------------------------------------------- the curve
CURVE_V_MAX_MS = 70.0   # a curve target above this is not one (smart cruise control's 'unset' is 255 m/s)
CURVE_DIR_MIN = 0.3     # m/s^2: below this predicted lateral accel the model shows no curve to point the arrow at
CURVE_UNDER_MS = 2.0 / 3.6  # the curve appears once its target is this far under the car's speed (it is slowing for it)
CURVE_OVER_MS = 3.0 / 3.6   # ... and goes once the target is this far over it: route 10f t 2050, on the motorway, it
                            # showed '87 km/h' at 83 km/h through a lane change while the car sped up
CURVE_STEP = 5          # the curve's figure in 5 km/h (5 mph) steps, as Australian curve advisory signs are ...
CURVE_HOLD = 1.0        # ... and it changes only once the target is this far past the half step (display units)
CURVE_ON_S = 0.3        # it shows once its condition has held this long ...
CURVE_OFF_S = 0.5       # ... and goes once it has been false this long, so it does not flicker
CURVE_V_TAU_S = 0.25    # the target speed is smoothed a little: the plan is re-solved 20 times a second


@dataclass(frozen=True)
class CurveFrame:
  v: float          # m/s, openpilot's target speed for the curve (smoothed, not stepped)
  left: bool        # the curve turns left
  num: str          # the figures as drawn ('35') ...
  unit: str         # ... and their unit ('km/h', 'mph')


def _enum(v) -> int:
  """A capnp enum field as its number (it compares with ints anyway; this keeps `in` and dict lookups plain)."""
  return int(getattr(v, 'raw', v))


def curve_left(model) -> bool | None:
  """Which way the curve goes: the sign of the model's predicted yaw rate where its predicted lateral acceleration
  (|orientationRate.z| x velocity.x, what smart cruise control slows for) peaks. The model's frame has z DOWN, so a
  positive yaw rate is a RIGHT turn - on route 10f the left curve at t 330 ran orientationRate.z -0.25 with the wheel at
  +58 deg, and the lane change right at t 392 ran +0.005 with the wheel at -10. None when there is no curve to see."""
  rate, vel = list(model.orientationRate.z), list(model.velocity.x)
  if not rate or len(rate) != len(vel):
    return None
  i = max(range(len(rate)), key=lambda k: abs(rate[k] * vel[k]))
  if abs(rate[i] * vel[i]) < CURVE_DIR_MIN:
    return None
  return rate[i] < 0.0


# FORK(BENDS): the bend ease's log (sunnypilot/selfdrive/controls/lib/smart_cruise_control/bend_ease.py), published by
# plannerd on the Elesys Accord only. In live mode the ease takes over the planner's target as sccVision, and SCC-V may
# be idle or asking for more meanwhile: replayed live (fd 6-10, c8 32-36) the curve item showed nothing on all 908 /
# 1260 frames it took over (SCC-V idle, or its own number - a median 12.7 / 14.9 km/h over the ease's - over the car's
# speed); with this, the ease's speed on 811 / 926 (the rest: the accel cap only, or the item's threshold and debounce).
BEND_SERVICE = 'customReserved11'
BEND_LIVE = 2   # CustomReserved11.mode (BendEaseMode): 0 off, 1 shadow, 2 live


def bend_target(sm, started_frame: int) -> float | None:
  """FORK(BENDS): the speed (m/s) the bend ease is slowing the car to, while it is live, in an episode and the target
  that limits the cruise speed: its vGoal, where its target is heading - not vTarget, which stays within 0.6 m/s of the
  car's speed. None otherwise, and always on every other car (nothing is published) and in shadow mode (it changes
  nothing there)."""
  if not fresh(sm, BEND_SERVICE, started_frame):
    return None
  b = sm[BEND_SERVICE]
  if int(b.mode) != BEND_LIVE or not b.limiting or not b.active:
    return None
  v = float(b.vGoal)
  return v if 0.0 < v < CURVE_V_MAX_MS else None


def curve_target(sm, started_frame: int) -> float | None:
  """openpilot's target speed (m/s) for a curve it is slowing for or about to, else None. Smart cruise control, while
  it is the target that limits the cruise speed (longitudinalPlanSP.longitudinalPlanSource): vision entering or turning
  (not leaving - that is speeding up again), or the map turning. FORK(BENDS): or the bend ease, live, which takes over
  as sccVision (bend_target)."""
  if not fresh(sm, 'longitudinalPlanSP', started_frame):
    return None
  p = sm['longitudinalPlanSP']
  scc, src = p.smartCruiseControl, _enum(p.longitudinalPlanSource)
  v = None
  bend = bend_target(sm, started_frame) if src == PlanSourceSP.sccVision else None  # FORK(BENDS)
  if bend is not None:
    v = bend
  elif src == PlanSourceSP.sccVision and scc.vision.active and _enum(scc.vision.state) in (VisionState.entering,
                                                                                           VisionState.turning):
    v = float(scc.vision.vTarget)
  elif src == PlanSourceSP.sccMap and scc.map.active and _enum(scc.map.state) == MapState.turning:
    v = float(scc.map.vTarget)
  return v if v is not None and 0.0 < v < CURVE_V_MAX_MS else None


def driver_has_speed(sm, started_frame: int) -> bool:
  """The driver has taken the speed back: smart cruise control says it is overriding (the gas), or openpilot is not
  driving the speed any more (carControl.longActive off: the brake, a disengagement). Only what fresh messages say."""
  if fresh(sm, 'carControl', started_frame) and not sm['carControl'].longActive:
    return True
  if fresh(sm, 'longitudinalPlanSP', started_frame):
    scc = sm['longitudinalPlanSP'].smartCruiseControl
    return _enum(scc.vision.state) == VisionState.overriding or _enum(scc.map.state) == MapState.overriding
  return False


def curve_figure(v: float, is_metric: bool, prev: int | None) -> int:
  """The curve's target speed as drawn, in display units: CURVE_STEP steps, as curve advisory signs are, and held until
  the target is CURVE_HOLD past the half step - smart cruise control's target is re-solved 20 times a second, and on
  route 10f (t 336) the whole-unit figure changed up to 8.6 times a second, 58-57-58-57."""
  x = v * (CV.MS_TO_KPH if is_metric else CV.MS_TO_MPH)
  if prev is not None and abs(x - prev) <= CURVE_STEP / 2 + CURVE_HOLD:
    return prev
  return max(CURVE_STEP, CURVE_STEP * math.floor(x / CURVE_STEP + 0.5))


def speed_unit(is_metric: bool) -> str:
  return "km/h" if is_metric else "mph"


class Debounce:
  """Follows a condition: True once it has held for on_s, False once it has been false for off_s."""
  def __init__(self, on_s: float, off_s: float):
    self.on_s, self.off_s = on_s, off_s
    self.state = False
    self._since: float | None = None

  def reset(self):
    self.state = False
    self._since = None

  def update(self, raw: bool, now: float) -> bool:
    if raw == self.state:
      self._since = None
    else:
      if self._since is None:
        self._since = now
      if now - self._since >= (self.on_s if raw else self.off_s) - 1e-9:
        self.state, self._since = raw, None
    return self.state


def _smooth(prev: float | None, x: float, dt: float, tau: float) -> float:
  return x if prev is None else prev + (x - prev) * (1.0 - math.exp(-max(dt, 0.0) / tau))


class CurveState:
  """The curve this frame, or None: update() every frame, on a steady clock. It holds the debounce, the smoothing and the
  figure's hold, so there is one per view (hud_bar.HudBar).

  HARD hides, on the frame: the setting off, a standstill, a message missing, and the driver taking the speed back.
  Everything else - smart cruise control leaving its curve states or its target rising over the car's speed - goes through
  the debounce: on after CURVE_ON_S, off after CURVE_OFF_S (drawn with its last value)."""
  def __init__(self):
    self._t: float | None = None
    self._curve_on = Debounce(CURVE_ON_S, CURVE_OFF_S)
    self._curve_v: float | None = None
    self._curve_fig: int | None = None    # the curve's figure (curve_figure), in ...
    self._curve_fig_metric = True         # ... these units
    self._curve_left = False

  def _curve_off(self):
    self._curve_on.reset()
    self._curve_v = self._curve_fig = None

  def _curve(self, sm, started_frame: int, now: float, dt: float, v_ego: float, is_metric: bool) -> float | None:
    if driver_has_speed(sm, started_frame):
      self._curve_off()
      return None
    v = curve_target(sm, started_frame)
    if v is not None and v > v_ego + (CURVE_OVER_MS if self._curve_on.state else -CURVE_UNDER_MS):
      v = None  # not slower than the car: openpilot is not slowing for it
    if v is not None:
      self._curve_v = _smooth(self._curve_v, v, dt, CURVE_V_TAU_S)
      if self._curve_fig_metric != is_metric:
        self._curve_fig = None
      self._curve_fig, self._curve_fig_metric = curve_figure(self._curve_v, is_metric, self._curve_fig), is_metric
      left = curve_left(sm['modelV2']) if fresh(sm, 'modelV2', started_frame) else None
      if left is not None:
        self._curve_left = left
    if self._curve_on.update(v is not None, now):
      return self._curve_v
    if v is None:
      self._curve_v = self._curve_fig = None
    return None

  def update(self, sm, s: HudSettings, *, started_frame: int, now: float, is_metric: bool = True) -> CurveFrame | None:
    dt = 0.0 if self._t is None else now - self._t
    self._t = now
    moving = fresh(sm, 'carState', started_frame) and not sm['carState'].standstill

    curve = None
    if s.curve and moving:
      curve = self._curve(sm, started_frame, now, dt, max(0.0, float(sm['carState'].vEgo)), is_metric)
    else:
      self._curve_off()

    if curve is None:
      return None
    if self._curve_fig is None or self._curve_fig_metric != is_metric:  # the units changed while it was held
      self._curve_fig, self._curve_fig_metric = curve_figure(curve, is_metric, None), is_metric
    return CurveFrame(v=curve, left=self._curve_left, num=str(self._curve_fig), unit=speed_unit(is_metric))


# ------------------------------------------------------------------------------------------- FORK(CLOSE-FOLLOW): the mark
# plannerd's close follow log (close_follow.py), 20 Hz, Elesys Accord only; was customReserved10 before sync1207
CLOSE_FOLLOW_SERVICE = 'customReserved15'
CUE_ON_S = 0.5      # live and tightening this long before the mark shows ...
CUE_OFF_S = 1.0     # ... and, while close follow is still in, not tightening this long before it goes: the tightening
                    # threshold's own flicker must never blink it (close follow OUT hides it on the frame)


class CloseFollowCue:
  """Whether the ball's strip has close follow's mark at its foot (HudCloseFollow): customReserved15 this drive's and still
  arriving, close follow LIVE and TIGHTENING (close_follow.CloseFollow.tightening: it raises the plan this frame - the
  plan with it is at least 0.02 m/s^2 above the plan without it) - debounced CUE_ON_S / CUE_OFF_S. HIDDEN ON THE FRAME
  (release13 review): close follow out - not live, not requested (a disengage), or doing nothing at all (not active:
  the gap out on any trip - a braking lead, a pedal, an FCW, a downhill - with no lift left) - or openpilot not engaged
  (selfdriveState); the off-debounce is only for the tightening threshold flickering while close follow is in. Never in
  shadow (the user's CloseFollow off), never on another car (nothing is published), and never at a standstill: the
  planner never sets tightening there (release13 verification, round 2: behind a lead creeping a few meters ahead it
  did, and nothing moves closer at a stop), and a fresh carState at a standstill hides it on the frame here too, so the
  off-debounce does not hold it into the stop. A stale or missing message, or the setting off, hides it on the frame.
  update() is idempotent within a frame."""
  def __init__(self):
    self._on = Debounce(CUE_ON_S, CUE_OFF_S)

  def reset(self) -> None:
    self._on.reset()

  def update(self, sm, s: HudSettings, *, started_frame: int, now: float) -> bool:
    if not s.close_follow or not fresh(sm, CLOSE_FOLLOW_SERVICE, started_frame):
      self.reset()
      return False
    c = sm[CLOSE_FOLLOW_SERVICE]
    disengaged = fresh(sm, 'selfdriveState', started_frame) and not sm['selfdriveState'].enabled
    standing = fresh(sm, 'carState', started_frame) and sm['carState'].standstill
    if not (c.live and c.requested and c.active) or disengaged or standing:
      self.reset()
      return False
    return self._on.update(bool(c.tightening), now)
