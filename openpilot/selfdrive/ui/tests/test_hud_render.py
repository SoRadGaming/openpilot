"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4 onroad view, drawn for real in a headless raylib window, per HUD state. Here: what every state
shares, the alerts, the stops and the rest of the screen; the middle of the black side panel - the new speed limit and the
curve - has its own file on this harness, test_hud_bar.py.

  * with every setting off (every piece off, Car and Distance Bars on), the frame is PIXEL-IDENTICAL to the stock drawing,
    i.e. the same view with the FORK(HUD) call sites neutralised (nothing drawn in the panel's middle nor for close follow,
    the alert hook answering "not mine", the bars and the wheel upstream's); with a road drawn under the HUD too:
    test_hud_road.py, which also has the one exception - what is ours in upstream's stop bar (its place, its hold, its
    strength, over the bottom fade), on in both of these pictures;
  * the black side panel on the left with upstream's face and wheel, pixel for pixel, in every state; between them the car
    and distance bars, upstream's with HudDistanceBars on and nothing as installed (2026-12-27);
  * nothing over the road, moving or stopped (round 5, option A: no speed, no sign, no next limit; 2026-12-27: no stop
    timer, and the coming limit, its question and the curve in the side panel instead);
  * the confidence ball is upstream's, pixel for pixel: nothing moves it;
  * NOTHING OVERLAPS: on every frame drawn here - the fades and hand-overs too - the places the HUD's parts give for
    themselves (hud_draw.occupied: ball, mark, banners, MAX and popup, tile, camera; and the panel's middle) are apart, and
    in the single states what differs from the screen without them lies within those places and their shadows;
  * with only an alert's own setting off, that alert is drawn exactly as stock - the full-screen confirm included;
  * FORK(CLOSE-FOLLOW) release13: close follow's mark at the ball's strip's foot only while customReserved15 says live and
    tightening - the ball pixel for pixel where it is without it; nothing in shadow, nothing with HudCloseFollow off;
  * the two take-control prompts (2026-12-26): stopped, pixel-identical to a stop with no prompt but for upstream's orange
    wheel, from the first frame to the last, also when the car ahead moves off; the steering limit a small orange banner
    and the wheel - or the wheel alone, by hud_model.STEER_LIMIT_ALERT; the wheel orange in either whether openpilot
    steers or not, and with the driver overriding;
  * compact alerts: 'set speed changed' and the limit's question pixel-identical to no alert over the road (and the MAX
    number free to show), the disengage and turn banners top left, nothing below them, a critical alert exactly stock,
    each group's setting off exactly stock.

The real AugmentedRoadView, fed synthetic messages (no camera: the placeholder is black, which keeps the color
sampling honest). The camera view is x 72..536 (upstream's 72 px side panel on the left, commaai #39317), the ball's strip
its last 72 px, x 464..536. The car is the Elesys Accord. Since sync1207 the UI draws on the CPU into the screen
(raylib_nb), which is read back after each frame. It runs in a child process: a raylib that cannot open a headless window
must not take the test runner's worker down with it. No window at all is a skip; anything after the window opened is a real
result.
Set HUD_RENDER_OUT=<dir> to keep the PNGs.
"""
import json
import os
import subprocess
import sys

from openpilot.common.test import OpenpilotTestCase

X0 = 72             # the camera view's left edge (CHILD's X0): the side panel is left of it
STRIP_X = 536 - 72  # the confidence ball's strip (CHILD's STRIP), over the camera view's right edge

CHILD = r'''
import json, os
import numpy as np
import raylib_nb as rl
from openpilot.system.ui.lib.application import gui_app
gui_app.init_window("hud-render-test")
print("INIT_OK", flush=True)

from openpilot.cereal import messaging
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.selfdrive.ui.ui_state import ui_state, UIStatus
from openpilot.selfdrive.ui.sunnypilot.onroad.speed_limit import SpeedLimitAlertRenderer
SpeedLimitAlertRenderer.ARROW_SIZE = 90  # the comma 4's (a PC evaluates it to 200 at import)
from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import AugmentedRoadView
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_alerts, hud_panel
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_renderer as hud_renderer_sp
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_settings as HS
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_model as HM

KPH = 3.6
W, H = 536, 240
OUT = os.environ.get("HUD_RENDER_OUT")
clock = {"t": 100.0}
rl.get_time = lambda: clock["t"]

# as installed: every piece on, upstream's car and distance bars hidden; and the stock screen
ON = {**dict.fromkeys(HS.ALL_PARAMS, True), HS.PARAM_DISTANCE_BARS: False}
OFF = {**dict.fromkeys(HS.ALL_PARAMS, False), HS.PARAM_DISTANCE_BARS: True}
FULL_LIMIT = {**ON, HS.PARAM_COMPACT_LIMIT: False}   # the speed-limit prompts full screen
NO_APPROACH = {**ON, HS.PARAM_APPROACHING_LIMIT: False}

# the banners drawn on a frame, counted through the module attribute hud_alerts calls
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_draw
calls = {}
_banner = hud_draw.compact_banner


def reset_calls():
  calls.update(banner=0, banner_text=None)


def counted_banner(*a, **k):
  calls["banner"] += 1
  calls["banner_text"] = [a[2], a[3]]
  return _banner(*a, **k)


hud_draw.compact_banner = counted_banner
reset_calls()
last = {}  # the last rendered frame, as seen() has it


def seen(view):
  """What the frame just drawn shows: the thing in the side panel's middle (hud_bar.BarItem: kind and the rest, None:
  nothing drawn), its number's strength, its place, whether the HUD renderer counted a top icon, whether the MAX number (or
  the popup in its place) is up, the camera's and close follow's mark's places, and every place given (hud_draw.occupied)."""
  hr, b = view._hud_renderer, view._hud_renderer.bar
  it = b.item if b.rect is not None else None
  r = dict(calls, kind=None, digits=b.digits, bar=None, alpha=round(b._alpha.x, 3), top_icons=bool(hr.drawing_top_icons()),
           max=max(hr._set_speed_alpha_filter.x, hr._personality_alpha_filter.x) > 1e-2,
           camera=[round(v, 1) for v in hr.camera_rect] if hr.camera_rect else None,
           mark=[round(v, 1) for v in view._close_follow_mark.rect_drawn] if view._close_follow_mark.rect_drawn else None,
           places=[[round(v, 1) for v in p] for p in hud_draw.occupied._now])
  if it is not None:
    r.update(kind=it.kind, num=it.num, up=it.up, still=it.still, text=it.text, frac=round(it.frac, 3),
             curve=[it.curve.left, it.curve.num, it.curve.unit] if it.curve else None, bar=[round(v, 1) for v in b.rect])
  return r


class FakeParams:
  def __init__(self):
    self.v = dict(ON)
  def get(self, key, block=False, return_default=False):
    return self.v.get(key)
  def get_bool(self, key, block=False):
    return bool(self.v.get(key))


ui_state.params = FakeParams()
from opendbc.car.honda.values import HONDA_ELESYS
from opendbc.car.structs import car as car_structs
ui_state.CP = car_structs.CarParams.new_message(carFingerprint=sorted(HONDA_ELESYS)[0])
ui_state.has_longitudinal_control = True   # openpilot drives this car's speed: the bars, and the leads on the road
ui_state.started = True
ui_state._started_frame = 1   # (private since sync1207, commaai #39385; the HUD reads it via hud_alerts)
ui_state.is_metric = True
ui_state.speed_limit_mode = 1
ui_state.status = UIStatus.ENGAGED
sm = ui_state.sm
SERVICES = ("carState", "selfdriveState", "controlsState", "longitudinalPlanSP", "liveMapDataSP", "radarState")
CURVE_SERVICES = ("modelV2", "carControl",  # the curve's own; a fresh default every scene
                  "customReserved15")  # FORK(CLOSE-FOLLOW): close follow's log, for the mark at the strip's foot
ROAD_SERVICES = ("extrinsicsCalibration", "longitudinalPlan")  # road()'s


FACE_SERVICES = ("driverMonitoringState", "driverStateV2")
FLASH_FIELD = hasattr(messaging.new_message("longitudinalPlanSP").longitudinalPlanSP.speedLimit.assist, "flashSpeed")


def put(svc, fill, frame=5):
  m = messaging.new_message(svc)
  fill(getattr(m, svc))
  sm.data[svc] = getattr(m, svc)
  sm.seen[svc] = sm.alive[svc] = sm.valid[svc] = sm.updated[svc] = True
  sm.recv_frame[svc] = frame


def scene(v=110 / KPH, limit=110, ahead=0, ahead_dist=0.0, ahead_valid=True, nsw_state=2, source="map",
          standstill=False, alert=None, assist="active", set_kph=110, lead=None, lp=True, cs=True, offset=0, curve=None,
          map_frame=5, enabled=True, ask=None, held=None, flash=0, cf=None, face=False):
  """curve = dict(kph, confident, right, over): the curve's messages (modelV2, carControl, smart cruise control; over:
  the driver has the pedals) - none of them otherwise, and no model on the road without road(). No limit ahead unless
  ahead > 0. enabled=False: openpilot not engaged (selfdriveState), the set speed kept as this non-PCM car keeps it. The
  planner's question: ask = (key, target)
  (assist.askKey / askTarget), held = (limit, target), the press it holds (assist.armedLimit / armedTarget / armedSpeed),
  flash: the speed the dash flashes, km/h, 0 steady (assist.flashSpeed). cf = (live, tightening[, active[, requested]]):
  close follow's customReserved15 (active and requested default True: close follow in, engaged). face: driver monitoring
  sees the driver."""
  for svc in SERVICES + CURVE_SERVICES + ROAD_SERVICES + FACE_SERVICES:
    sm.seen[svc] = sm.alive[svc] = sm.updated[svc] = False
    sm.recv_frame[svc] = 0
  for svc in CURVE_SERVICES + ROAD_SERVICES:
    sm.data[svc] = getattr(messaging.new_message(svc), svc)
  curve = curve or {}
  if curve:
    def model(m):
      m.velocity.x = [8.0] * len(ModelConstants.T_IDXS)
      # (the model's frame has z down: a negative yaw rate is a left curve)
      m.orientationRate.z = [(0.1 if curve.get("right") else -0.1) * min(1.0, t) for t in ModelConstants.T_IDXS]
      if curve.get("confident"):
        m.meta.disengagePredictions.brakeDisengageProbs = [0.0] * 6
        m.meta.disengagePredictions.steerOverrideProbs = [0.0] * 6
    put("modelV2", model)
    put("carControl", lambda c: setattr(c, "longActive", not curve.get("over")))
  if cf is not None:
    def close_follow(c):
      c.mode, c.live, c.tightening, c.switchOn = 2 if cf[0] else 1, cf[0], cf[1], cf[0]
      c.active, c.requested = (tuple(cf[2:]) + (True, True))[:2]
    put("customReserved15", close_follow)

  def car(c):
    c.vEgo = c.vEgoCluster = v
    c.standstill = standstill
    c.vCruiseCluster = set_kph
  if cs:
    put("carState", car)

  def ss(s):
    s.enabled = enabled
    s.state = "enabled" if enabled else "disabled"
    if alert is not None:
      kind, t1, t2, size, status = alert[:5]
      s.alertType, s.alertText1, s.alertText2, s.alertSize, s.alertStatus = kind, t1, t2, size, status
      if len(alert) > 5:
        s.alertHudVisual = alert[5]
  put("selfdriveState", ss)
  put("controlsState", lambda c: None)
  if face:
    def monitored(d):
      d.activePolicy, d.visionPolicyState.faceDetected, d.visionPolicyState.awarenessPercent = "vision", True, 100
    put("driverMonitoringState", monitored)
    put("driverStateV2", lambda d: None)

  def plan(p):
    r = p.speedLimit.resolver
    r.speedLimit = r.speedLimitLast = limit / KPH
    r.speedLimitOffset = offset / KPH
    r.speedLimitFinal = r.speedLimitFinalLast = (limit + offset) / KPH
    r.speedLimitValid = r.speedLimitLastValid = True
    r.source = source
    p.speedLimit.assist.state = assist
    a = p.speedLimit.assist
    if ask is not None:
      a.askKey, a.askTarget = ask
    if held is not None:
      a.armedLimit, a.armedTarget = held
      a.armedSpeed, a.armSeq = held[1] / KPH, 1
    if FLASH_FIELD:
      a.flashSpeed = flash / KPH
    elif flash:
      a.armedSpeed = flash / KPH   # what hud_model.flash_speed goes by until the message has flashSpeed
    if curve.get("kph"):
      vis = p.smartCruiseControl.vision
      vis.state, vis.active, vis.vTarget = "entering", True, curve["kph"] / KPH
      p.longitudinalPlanSource = "sccVision"
  if lp:
    put("longitudinalPlanSP", plan)

  def lmd(m):
    m.speedLimitValid = True
    m.speedLimit = limit / KPH
    m.speedLimitAheadValid = ahead_valid and ahead > 0
    m.speedLimitAhead = ahead / KPH
    m.speedLimitAheadDistance = ahead_dist
    z = m.nswZone
    z.mode, z.state, z.speedLimit = 2, nsw_state, limit / KPH
  put("liveMapDataSP", lmd, frame=map_frame)

  def radar(r):
    if lead is not None:
      r.leadOne.present, r.leadOne.vLead, r.leadOne.dRel = True, lead, 4.0
  put("radarState", radar)


STOPPED = ("manualRestart/warning", "TAKE CONTROL", "Resume Driving Manually", "mid", "userPrompt")
CONFIRM = ("speedLimitPreActive/warning", "Press - to confirm speed limit", "", "small", "normal")
CONFIRM_PLUS = ("speedLimitPreActive/warning", "Press + to confirm speed limit", "", "small", "normal")
CONFIRM_EMPTY = ("speedLimitPreActive/warning", "", "", "small", "normal")   # set speed already the limit: no words
SATURATED = ("steerSaturated/warning", "take control", "turn exceeds limit", "mid", "userPrompt", "steerRequired")
FULL_PROMPT = ("steerTempUnavailable/softDisable", "take control", "steering unavailable", "full", "userPrompt",
               "steerRequired")   # an alert no setting draws small
CONFIRM_PCM = ("speedLimitPreActive/warning", "Speed Limit Assist: set to 130 km/h to engage", "", "small", "normal")
CHANGED = ("speedLimitChanged/warning", "Set speed changed", "", "small", "normal")
ACTIVE = ("speedLimitActive/warning", "Auto adjusting to speed limit", "", "small", "normal")
DISENGAGE = ("manualLongitudinalRequired/warning", "Smart/Adaptive Cruise Control: OFF", "Manual Speed Control Required",
             "mid", "normal")
TURN = ("laneTurnLeft/warning", "Turning Left", "", "small", "normal")
CRITICAL = ("controlsMismatchLateral/immediateDisable", "TAKE CONTROL IMMEDIATELY", "Controls Mismatch: Lateral", "full",
            "critical", "steerRequired")

rect = rl.Rectangle(0, 0, W, H)
X0 = 72       # the camera view's left edge: upstream's side panel is left of it
CONTENT_R = W   # ... and its right edge
STRIP = W - 72  # the confidence ball's strip: x 464..536, over the camera view


def grab():
  # the screen the CPU drew the frame into (raylib_nb), rows bottom-up
  scr = rl.cpu.screen()
  k = scr.shape[1] // W
  arr = scr[::-1, :, :3][::k, ::k].astype(int).copy()
  assert arr.shape[:2] == (H, W), arr.shape
  return arr


def make_stock(view):
  """The view with every FORK(HUD) call site neutralised: what the unchanged upstream drawing would show (with the car and
  distance bars: STOCK_BARS)."""
  saved = (hud_alerts.draw_compact, hud_alerts.frees_top_icons, hud_alerts.covers_road, hud_alerts.small_prompt)
  hud_alerts.draw_compact = lambda ar, alert: False
  hud_alerts.frees_top_icons = lambda alert: False
  hud_alerts.covers_road = lambda alert, *a: alert is not None   # every alert hides the ball, as upstream has it
  hud_alerts.small_prompt = lambda *a: False                     # the wheel as upstream colors it
  view._hud_renderer.bar.render, view._hud_renderer.bar.takes_max = (lambda *a, **k: None), (lambda: False)
  view._close_follow_mark.render = view._close_follow_mark.hide = lambda *a, **k: None
  return saved


def unstock(saved):
  hud_alerts.draw_compact, hud_alerts.frees_top_icons, hud_alerts.covers_road, hud_alerts.small_prompt = saved


STOCK_BARS = {HS.PARAM_DISTANCE_BARS: True}
overlaps = {}   # {where: the two places} of every frame on which two of the HUD's parts would touch
frames_drawn = [0]


def check_overlaps(view, where):
  """The places this frame's parts gave for themselves (hud_draw.occupied, and the side panel's middle), pairwise apart by
  half a pixel or more."""
  places, bar = list(hud_draw.occupied._now), view._hud_renderer.bar.rect
  if bar is not None and bar not in places:
    places.append(bar)
  for i, a in enumerate(places):
    for b in places[i + 1:]:
      if a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5:
        overlaps.setdefault(where, [[round(v, 1) for v in a], [round(v, 1) for v in b]])


def frame_once(view, where=None):
  reset_calls()
  frames_drawn[0] += 1
  # one UI frame, as ui_state.update() steps the SubMaster's: since sync1207 the status colors (the ball, the wheel)
  # fade by it (mici status.StatusFade, commaai #39336) and would stay transparent on a frame that never moves
  sm.frame += 1
  rl.begin_drawing()
  rl.clear_background(rl.BLACK)
  view.render(rect)
  rl.end_drawing()
  if where is not None:
    check_overlaps(view, where)


def render(name, params, stock=False, frames=100, t0=100.0, setup=None):
  """A fresh view, `frames` frames at 20 fps on the sim clock; the last frame is returned. 100 frames = 5 s: past the
  2.5 s the stock MAX number shows after engaging (and its fade). setup(view), when given, runs once the view is built."""
  ui_state.params.v = {**params, **(STOCK_BARS if stock else {})}
  HS.hud_settings.get(force=True)
  view = AugmentedRoadView()
  view.set_rect(rect)
  if setup is not None:
    setup(view)
  saved = make_stock(view) if stock else None
  try:
    for i in range(frames):
      clock["t"] = t0 + i * 0.05
      frame_once(view, None if stock else name)
  finally:
    if saved:
      unstock(saved)
  last.clear()
  last.update(seen(view))
  arr = grab()
  save(arr, name)
  view.close()
  return arr


def save(arr, name):
  if OUT:
    from PIL import Image
    Image.fromarray(arr.astype(np.uint8)).save(os.path.join(OUT, f"{name}.png"))


phase_calls = []  # run(): each phase's last frame, as last


def run(params, steps, stock=False, t0=100.0, setup=None):
  """ONE view through several phases, as a drive goes: steps = [(scene kwargs, frames, name)]. Returns the last frame
  of each phase (saved as name when HUD_RENDER_OUT is set). setup(view), when given, runs once the view is built."""
  ui_state.params.v = {**params, **(STOCK_BARS if stock else {})}
  HS.hud_settings.get(force=True)
  view = AugmentedRoadView()
  view.set_rect(rect)
  if setup is not None:
    setup(view)
  saved = make_stock(view) if stock else None
  grabs, t = [], t0
  phase_calls.clear()
  try:
    for kw, frames, name in steps:
      kw = dict(kw)
      t += kw.pop("_gap", 0.0)   # the road view not drawn for this long before the phase (swiped away)
      if "_params" in kw:        # the settings changed from this phase on (read at once, as the next second's read would)
        ui_state.params.v = dict(kw.pop("_params"))
        HS.hud_settings.get(force=True)
      scene(**kw)
      for _ in range(frames):
        clock["t"] = t
        t += 0.05
        frame_once(view, None if stock else name)
      grabs.append(grab())
      phase_calls.append(seen(view))
      save(grabs[-1], name.replace("_on", "_stock") if stock else name)
  finally:
    if saved:
      unstock(saved)
  view.close()
  return grabs


def box(arr, x0, y0, x1, y1):
  return arr[y0:y1, x0:x1]


def count(arr, b, kind):
  p = box(arr, *b)
  r, g, bl = p[..., 0], p[..., 1], p[..., 2]
  if kind == "red":
    m = (r > 150) & (g < 90) & (bl < 90)
  elif kind == "white":
    m = (r > 200) & (g > 200) & (bl > 200)
  elif kind == "orange":
    m = (r > 80) & (g < r * 0.6) & (g > r * 0.2) & (bl < 40)
  elif kind == "green":
    m = (g > 200) & (r < 120) & (bl < 160)
  elif kind == "grey":
    m = (abs(r - g) < 12) & (abs(g - bl) < 12) & (r > 50) & (r < 180)
  else:
    raise KeyError(kind)
  return int(m.sum())


def same(a, b):
  return int((np.abs(a - b).max(axis=2) > 0).sum())


def road_same(a, b):
  """same(), over the road only: right of the black side panel."""
  return same(a[:, X0:], b[:, X0:])


def diff_box(a, b, x0=0):
  ys, xs = np.nonzero(np.abs(a - b)[:, x0:].max(axis=2) > 0)
  return [int(xs.min()) + x0, int(ys.min()), int(xs.max()) + x0, int(ys.max())] if len(xs) else None


def lit_px(arr, b, over=60):
  return int((box(arr, *b).max(axis=2) > over).sum())


def lit_box(arr, b, over=60):
  """Where the box b has lit pixels, in screen px, or None."""
  ys, xs = np.nonzero(box(arr, *b).max(axis=2) > over)
  return [b[0] + int(xs.min()), b[1] + int(ys.min()), b[0] + int(xs.max()) + 1, b[1] + int(ys.max()) + 1] if len(xs) else None


GAP = (0, hud_panel.FACE_BOTTOM, X0, hud_panel.WHEEL_TOP)   # the side panel's middle: hud_bar's, the bars or the speed dial
BANNER = (X0 + 8, 6, X0 + 200, 72)
LOWER = (X0 + 100, 110, X0 + 400, 150)
MAX_BOX = (X0, 0, X0 + 170, 140)


def stray(a, b, places, pad=14, left=X0):
  """Pixels of the camera view that differ between a and b and lie further than pad px (a shadow, a glow) from every place
  the HUD gave for itself."""
  d = np.abs(a - b).max(axis=2) > 0
  d[:, :left] = False
  for x0, y0, x1, y1 in places:
    d[max(0, int(y0) - pad):int(y1) + pad + 1, max(0, int(x0) - pad):int(x1) + pad + 1] = False
  return int(d.sum())


def single(name, kw, params=None):
  """One state three times, five seconds each: as installed (or params), with every setting off, and the stock screen.
  Returns what the tests of every state want, the first image and the last."""
  scene(**kw)
  on = render(f"{name}_on", params or ON)
  on_seen = dict(last)
  off = render(f"{name}_off", OFF)
  stock = render(f"{name}_stock", ON, stock=True)
  return {"off_vs_stock": same(off, stock), "road_vs_stock": road_same(on, stock), "road_box": diff_box(on, stock, X0),
          "seen": on_seen, "alert": "alert" in kw,
          "panel_vs_stock": same(on[:GAP[1], :X0], stock[:GAP[1], :X0]) + same(on[GAP[3]:, :X0], stock[GAP[3]:, :X0]),
          "panel_lit": lit_px(on, (0, 0, X0, GAP[1])) + lit_px(on, (0, GAP[3], X0, H)),
          "gap_lit": lit_px(on, GAP, 0), "gap_box": lit_box(on, GAP), "stock_gap_lit": lit_px(stock, GAP),
          "stray": stray(on, stock, on_seen["places"]) if "alert" not in kw else None}, on, stock


out = {}
CURVE = dict(kph=37, confident=True)     # a left curve; the model sure of itself: the ball at the very top of its strip
ASK50 = dict(limit=50, v=27 / KPH, assist="preActive")
states = {
  "cruise": dict(),
  "cruise_slow": dict(limit=50, v=40 / KPH),
  "cruise_face": dict(face=True),                                              # driver monitoring's face, in the panel
  "cruise_confident": dict(v=45 / KPH, limit=60, curve=dict(confident=True)),  # no curve
  "stopped": dict(limit=40, v=0.0, standstill=True, alert=STOPPED, lead=0.1),
  "stopped_lead_departs": dict(limit=40, v=0.0, standstill=True, alert=STOPPED, lead=2.0),
  "stopped_no_alert": dict(limit=40, v=0.0, standstill=True),
  "stopped_disengaged": dict(limit=40, v=0.0, standstill=True, enabled=False),
  "creep": dict(limit=40, v=1.0, alert=STOPPED),   # still up as the car moves off
  "missing_plan": dict(lp=False),
  "missing_carstate": dict(cs=False),
  # the confirm, full screen (its compact setting off) and small: the side panel asks in both
  "confirm": dict(ASK50, alert=CONFIRM, set_kph=105, ask=(-1, 50)),
  "confirm_offset": dict(ASK50, offset=5, alert=CONFIRM, set_kph=105, ask=(-1, 55)),
  "confirm_compact": dict(ASK50, alert=CONFIRM, set_kph=105, ask=(-1, 50)),
  "confirm_compact_plus": dict(ASK50, alert=CONFIRM_PLUS, set_kph=40, ask=(1, 50)),
  "confirm_compact_empty": dict(ASK50, alert=CONFIRM_EMPTY, set_kph=50),
  "confirm_compact_pcm": dict(ASK50, alert=CONFIRM_PCM, set_kph=105),   # a car whose own cruise control has the speed
  "changed": dict(limit=80, v=60 / KPH, alert=CHANGED, set_kph=80),
  "disengage": dict(alert=DISENGAGE),
  "turn": dict(limit=50, v=20 / KPH, alert=TURN),
  "steer_limit": dict(limit=50, v=40 / KPH, alert=SATURATED),
  "steer_limit_curve": dict(limit=50, v=40 / KPH, alert=SATURATED, curve=dict(CURVE, kph=32)),
  "steer_limit_stopped": dict(limit=50, v=0.0, standstill=True, alert=SATURATED),
  "critical": dict(alert=CRITICAL),
  "critical_curve": dict(limit=50, v=30 / KPH, alert=CRITICAL, curve=dict(CURVE, kph=20)),
  "critical_ask": dict(ASK50, alert=CRITICAL, set_kph=105, ask=(-1, 50)),
}
PARAMS = {"confirm": FULL_LIMIT, "confirm_offset": FULL_LIMIT}
KINDS = ("red", "white", "orange", "green", "grey")

images, stocks = {}, {}
for name, kw in states.items():
  r, on, stock = single(name, kw, PARAMS.get(name))
  for b, bn in ((BANNER, "banner"), (LOWER, "lower")):
    for kind in KINDS:
      r[f"{bn}_{kind}"] = count(on, b, kind)
      r[f"stock_{bn}_{kind}"] = count(stock, b, kind)
  out[name] = r
  images[name], stocks[name] = on, stock

# compact alerts: each against the same scene with no alert at all - what the alert adds, and where
# the wheel, bottom of the side panel: upstream colors it for the alert itself (orange on a steerRequired / non-normal
# alert while engaged, commaai #39441) - not the compact alert's doing, so each alert image keeps the no-alert wheel for
# the comparisons below, and its color is counted on its own
WHEEL = (0, GAP[3], X0, 240)
ALERT = (X0, 0, STRIP, 160)   # where a small alert may draw: left of the ball's strip


def unwheel(arr, ref):
  x0, y0, x1, y1 = WHEEL
  out = arr.copy()
  out[y0:y1, x0:x1] = ref[y0:y1, x0:x1]
  return out


compact = {}
for name in ("confirm_compact", "confirm_compact_plus", "confirm_compact_empty", "confirm_compact_pcm", "changed", "disengage",
             "turn", "stopped", "stopped_lead_departs", "creep", "steer_limit", "steer_limit_curve", "steer_limit_stopped"):
  scene(**{k: v for k, v in states[name].items() if k != "alert"})
  base = render(f"{name}_noalert_on", ON)
  img = unwheel(images[name], base)
  compact[name] = {"px": same(img, base), "box": diff_box(img, base), "strip_px": same(img[:, STRIP:], base[:, STRIP:]),
                   "stray": stray(img, base, out[name]["seen"]["places"]),
                   "banner_white": count(img, ALERT, "white"), "seen": out[name]["seen"],
                   "banner_orange": count(img, ALERT, "orange"),
                   "wheel_orange": count(images[name], WHEEL, "orange"), "base_wheel_orange": count(base, WHEEL, "orange")}
out["compact"] = compact

# the steering limit, the owner's other choice (hud_model.STEER_LIMIT_ALERT = "wheel"): the orange wheel alone
HM.STEER_LIMIT_ALERT, chosen = "wheel", HM.STEER_LIMIT_ALERT
scene(**states["steer_limit_curve"])
wheel_only = render("steer_limit_curve_wheel_only_on", ON)
HM.STEER_LIMIT_ALERT = chosen
scene(**{k: v for k, v in states["steer_limit_curve"].items() if k != "alert"})
base = render("steer_limit_curve_wheel_only_ref", ON)
out["steer_wheel_only"] = {"px": same(unwheel(wheel_only, base), base), "wheel_orange": count(wheel_only, WHEEL, "orange"),
                           "chosen": chosen}

# the full-screen versions: each group's own setting off draws its alert exactly as stock
for name, key in (("changed", HS.PARAM_COMPACT_LIMIT), ("disengage", HS.PARAM_COMPACT_DISENGAGE),
                  ("steer_limit_curve", HS.PARAM_STOPPED_BANNER),
                  ("turn", HS.PARAM_COMPACT_TURN), ("confirm_compact", HS.PARAM_COMPACT_LIMIT)):
  scene(**states[name])
  full = render(f"{name}_full_on", {**ON, key: False})
  out[f"{name}_full_vs_stock"] = road_same(full, stocks[name])

# 'set speed changed', compact: nothing over the road, so the stock MAX number shows the new set speed (the first 2.5 s
# after a change - here, after engaging)
scene(**states["changed"])
early = {k: render(f"changed_max_{k}", p, frames=20, stock=(k == "stock")) for k, p in
         (("on", ON), ("full", FULL_LIMIT), ("stock", ON))}
out["changed_max"] = {k: {"max_white": count(v, MAX_BOX, "white"), "mid_white": count(v, (X0 + 180, 0, X0 + 390, 130), "white")}
                      for k, v in early.items()}
scene(**{k: v for k, v in states["changed"].items() if k != "alert"})
out["changed_max"]["noalert_vs_on"] = same(render("changed_max_noalert_on", ON, frames=20), early["on"])

# FORK(CLOSE-FOLLOW): close follow's mark at the strip's foot - with a curve in the side panel, cruising behind a car, in
# shadow (nothing), with its setting off (nothing), and its fade in and out
CF_FOOT, CF_TOP = (STRIP, 180, 536, 240), (STRIP, 0, 536, 180)
CF_BASE = dict(v=45 / KPH, limit=60, curve=CURVE)
CONFIDENT = states["cruise_confident"]
cf_r = {}
for name, base, cf, prm in (("curve", CF_BASE, (True, True), ON), ("cruise", CONFIDENT, (True, True), ON),
                            ("shadow", CF_BASE, (False, False), ON), ("live_not_tightening", CF_BASE, (True, False), ON),
                            ("setting_off", CF_BASE, (True, True), {**ON, HS.PARAM_CLOSE_FOLLOW: False})):
  scene(**base)
  ref = render(f"cf_{name}_ref", prm)
  scene(**base, cf=cf)
  img = render(f"cf_{name}_on", prm)
  cf_r[name] = {"vs_ref": same(img, ref), "box": diff_box(img, ref), "mark": last["mark"],
                "foot_lit": lit_px(img, CF_FOOT, 120), "above_vs_ref": same(box(img, *CF_TOP), box(ref, *CF_TOP))}
# the debounce and the fade (after 5 s for the ball to settle): 0.4 s in nothing yet; drawn by 1 s; still there 0.8 s
# after it stops; gone 1.5 s after
CF_ON = dict(CF_BASE, cf=(True, True))
CF_OFF = dict(CF_BASE, cf=(True, False))
seq = run(ON, [(CF_OFF, 100, "cf_seq_1"), (CF_ON, 8, "cf_seq_2_debounce"), (CF_ON, 12, "cf_seq_3_shown"),
               (CF_OFF, 16, "cf_seq_4_held"), (CF_OFF, 14, "cf_seq_5_gone")])
cf_r["seq_lit"] = [lit_px(g, CF_FOOT, 120) for g in seq]
# release13 review: close follow OUT (a trip: not active) or the planner's disengage (not requested) starts the fade on
# that frame - gone 0.2 s later, and nothing comes back while it stays out (no 1 s hold, no mark alone after a disengage)
CF_OUT = dict(CF_BASE, cf=(True, False, False))
CF_STALE = dict(CF_BASE, cf=(True, True, False))   # a stale tightening flag with close follow out
CF_UNREQ = dict(CF_BASE, cf=(True, False, False, False))
seq = run(ON, [(CF_OFF, 100, "cf_out_1"), (CF_ON, 20, "cf_out_2_shown"), (CF_OUT, 4, "cf_out_3_out"),
               (CF_STALE, 24, "cf_out_4_stays_out"), (CF_ON, 20, "cf_out_5_shown"), (CF_UNREQ, 4, "cf_out_6_disengaged"),
               (CF_UNREQ, 24, "cf_out_7_stays_out")])
cf_r["out_lit"] = [lit_px(g, CF_FOOT, 120) for g in seq]
# the ball comes down to the strip's foot (no confidence) and goes up again: the mark is away meanwhile (and on no frame
# do the two touch: overlaps)
BALL_UP = dict(CONFIDENT, cf=(True, True))
BALL_DOWN = dict(BALL_UP, curve=dict(confident=False))
marks = [(kw, 60, f"cf_ball_{i}") for i, kw in enumerate((BALL_UP, BALL_DOWN, BALL_UP))]
seq = run(ON, marks)
refs = run(ON, [({k: v for k, v in kw.items() if k != "cf"}, n, f"{nm}_ref") for kw, n, nm in marks])
cf_r["ball"] = [same(g, r) for g, r in zip(seq, refs, strict=True)]
out["close_follow"] = cf_r

# the confidence ball, upstream's: over its whole way, the place hud_box gives is where its pixels are
ui_state.params.v = dict(ON)
HS.hud_settings.get(force=True)
view = AugmentedRoadView()
view.set_rect(rect)
ball, t = [], 100.0
for confident in (True, False, True):
  scene(v=45 / KPH, limit=60, curve=dict(confident=confident))
  for i in range(60):
    clock["t"] = t = t + 0.05
    frame_once(view, "ball_way")
    if i % 6 == 5:
      lit = lit_box(grab(), (STRIP, 0, 536, 240))
      ball.append([[round(v, 1) for v in view._confidence_ball.hud_box], lit])
view.close()
out["ball"] = ball

# an alert's own setting off, the rest on: that alert is drawn exactly as stock
for name, key in (("stopped", HS.PARAM_STOPPED_BANNER), ("steer_limit_stopped", HS.PARAM_STOPPED_BANNER)):
  scene(**states[name])
  alone = render(f"{name}_only_its_setting_off", {**ON, key: False})
  out[f"{name}_only_its_setting_off_vs_stock"] = road_same(alone, stocks[name]) + \
    same(box(alone, *WHEEL), box(stocks[name], *WHEEL))

# the two prompts whatever openpilot's status: stopped with cruise on and lane centering off (LONG_ONLY), or the driver
# overriding, upstream's wheel stays white - its alert covers the screen there - and drawn small the prompt said nothing
wheels = {}
for name in ("stopped", "steer_limit"):
  scene(**states[name])
  for status in ("ENGAGED", "LAT_ONLY", "LONG_ONLY", "OVERRIDE", "DISENGAGED"):
    ui_state.status = UIStatus[status]
    a = render(f"{name}_{status}_on", ON)
    full, st = render(f"{name}_{status}_full", {**ON, HS.PARAM_STOPPED_BANNER: False}), render(f"{name}_{status}_stock", ON, stock=True)
    wheels[f"{name}_{status}"] = {"orange": count(a, WHEEL, "orange"), "stock_orange": count(st, WHEEL, "orange"),
                                  "full_vs_stock": same(box(full, *WHEEL), box(st, *WHEEL)) + road_same(full, st)}
# ... from the prompt's first frames to its last, in LONG_ONLY: it colors and fades as it does while engaged
STILL, STOP = dict(limit=40, v=0.0, standstill=True), dict(limit=40, v=0.0, standstill=True, alert=STOPPED)
steps = [(STILL, 60, "wheel_0")] + [(STOP, 3, f"wheel_{i + 1}") for i in range(6)] + [(STILL, 3, f"wheel_{i + 7}") for i in range(12)]
for status in ("ENGAGED", "LONG_ONLY"):
  ui_state.status = UIStatus[status]
  wheels[f"seq_{status}"] = [count(g, WHEEL, "orange") for g in run(ON, steps)]
ui_state.status = UIStatus.ENGAGED
out["wheels"] = wheels

# two stops in one drive, the car ahead moving off in the first: nothing over the road on any frame of either
steps = [(dict(STOP, lead=0.1), 40, "two_stops_1_stopped_on"),
         (dict(STOP, lead=2.0), 20, "two_stops_2_lead_departs_on"),
         (dict(limit=40, v=10.0, lead=8.0), 100, "two_stops_3_driving_on"),
         (dict(STOP, lead=0.1), 40, "two_stops_4_stopped_again_on")]
two = run(ON, steps)
two_ref = run(ON, [({k: v for k, v in kw.items() if k != "alert"}, n, nm) for kw, n, nm in steps])
out["two_stops"] = [{"road_vs_no_prompt": same(g[:, X0:], ref[:, X0:]), "wheel_orange": count(g, WHEEL, "orange")}
                    for g, ref in zip(two, two_ref, strict=True)]
# the prompt's first frames in a stop and its last: never a frame of the full-screen one
steps = [(STILL, 60, "prompt_0_on")] + [(STOP, 1, f"prompt_{i + 1}_on") for i in range(6)] + \
        [(STILL, 1, f"prompt_{i + 7}_on") for i in range(6)]
g, ref = run(ON, steps), run(ON, [(STILL, n, nm) for _, n, nm in steps])
out["prompt_frames"] = [same(a[:, X0:], b[:, X0:]) for a, b in zip(g, ref, strict=True)]

# the gateway tile's icon: icon B, and the old icon if B ever fails to load (an LFS pointer in place of the PNG)
from openpilot.selfdrive.ui.sunnypilot.mici.layouts import settings as mici_settings
icon_b = mici_settings.gateway_icon()
pointer = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"hud_gateway_pointer_{os.getpid()}.png")
with open(pointer, "wb") as fh:
  fh.write(b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"0" * 64 + b"\nsize 1734\n")
real_load = gui_app._load_image_from_path
for key in [k for k in gui_app._textures if "icons_mici/gateway.png" in k]:
  del gui_app._textures[key]  # load it again, through the loader
gui_app._load_image_from_path = lambda path, *a, **k: real_load(pointer if path.endswith("icons_mici/gateway.png") else path, *a, **k)
try:
  icon_fallback = mici_settings.gateway_icon()
finally:
  gui_app._load_image_from_path = real_load
  os.unlink(pointer)
software = gui_app.texture("../../sunnypilot/selfdrive/assets/offroad/icon_software.png", 70, 70)
out["gateway_icon"] = {"b": [icon_b.id, icon_b.width, icon_b.height], "fallback_id": icon_fallback.id,
                       "software_id": software.id}

# the black side panel's middle: the bars as he set them, live; the speed dial where openpilot does not drive the speed
out["gap"] = {}
scene(**states["cruise"], lead=20.0)
on, bars = render("panel_on", ON), render("panel_bars_on", {**ON, HS.PARAM_DISTANCE_BARS: True})
stock = render("panel_stock", ON, stock=True)
out["gap"]["bars"] = {"lit": lit_px(on, GAP, 0), "bars_vs_stock": same(bars, stock), "stock_lit": lit_px(stock, GAP),
                      "rest": same(np.delete(on, np.s_[GAP[1]:GAP[3]], 0), np.delete(stock, np.s_[GAP[1]:GAP[3]], 0)),
                      "box": diff_box(on, stock)}
g = run(ON, [(states["cruise"], 60, "panel_seq_1"), (dict(states["cruise"], _params={**ON, HS.PARAM_DISTANCE_BARS: True}), 30, "panel_seq_2"),
             (dict(states["cruise"], _params=ON), 30, "panel_seq_3")])
out["gap"]["live"] = [lit_px(x, GAP, 0) for x in g]
ui_state.has_longitudinal_control = False
scene(**states["cruise"])
on, stock = render("panel_dial_on", ON), render("panel_dial_stock", ON, stock=True)
panel = rl.Rectangle(0, 0, X0, H)
out["gap"]["dial"] = {"vs_stock": same(on, stock), "lit": lit_px(on, GAP), "free": hud_panel.free_area(panel) is not None}
ui_state.has_longitudinal_control = True
ui_state.params.v = dict(ON)
HS.hud_settings.get(force=True)
a = hud_panel.free_area(panel)
out["gap"]["free"] = [a.x, a.y, a.x + a.width, a.y + a.height]
ui_state.params.v = dict(OFF)
HS.hud_settings.get(force=True)
out["gap"]["free_with_bars"] = hud_panel.free_area(panel) is not None

# sync1207 D10: upstream's driving-personality popup, by the words it draws: the 2 -> 1 bar step (aggressive kept, close
# follow's 1-bar mode on) opens it as "close follow", and leaving the mode as the personality itself
from openpilot.selfdrive.ui.mici.onroad import hud_renderer as stock_hud
texts, stock_text = [], stock_hud._draw_text
stock_hud._draw_text = lambda font, text, *a: (texts.append(text), stock_text(font, text, *a))
ui_state.params.v = dict(ON)
HS.hud_settings.get(force=True)
view = AugmentedRoadView()
view.set_rect(rect)
popup, t = {}, 100.0
for name, one_bar, personality, frames in (("two_bars", False, "aggressive", 100), ("one_bar", True, "aggressive", 10),
                                           ("one_bar_later", True, "aggressive", 100), ("four_bars", False, "relaxed", 10)):
  scene()
  sm["selfdriveState"].personality = personality
  put("selfdriveStateSP", lambda s, on=one_bar: setattr(s, "closeFollowOneBar", on))
  for _ in range(frames):
    clock["t"] = t = t + 0.05
    texts.clear()
    frame_once(view, f"popup_{name}")
  popup[name] = list(texts)
  popup[f"{name}_right"] = max([p[2] for p in hud_draw.occupied._now if p[0] < X0 + 40], default=0)
view.close()
stock_hud._draw_text = stock_text
sm.seen["selfdriveStateSP"], sm.recv_frame["selfdriveStateSP"] = False, 0
out["popup"] = popup

out["overlaps"], out["frames"] = overlaps, frames_drawn[0]
print("RESULT " + json.dumps(out), flush=True)
'''

def run_child(code: str) -> tuple[dict, str, str, int]:
  """The child's RESULT, what it wrote, and how it ended."""
  env = {**os.environ, "RAYLIB_BACKEND": "headless", "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
  p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=900)
  lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
  return json.loads(lines[-1][len("RESULT "):]) if lines else {}, p.stdout, p.stderr, p.returncode


class TestHudRender(OpenpilotTestCase):
  r: dict = {}
  stdout = stderr = ""
  returncode = -1

  @classmethod
  def setup_class(cls):
    cls.r, cls.stdout, cls.stderr, cls.returncode = run_child(CHILD)

  def setUp(self):
    super().setUp()
    if "INIT_OK" not in self.stdout:
      self.skipTest(f"no headless raylib window here: {self.stderr[-300:]}")
    assert self.returncode == 0 and self.r, self.stderr[-3000:]
    self.states = {name: r for name, r in self.r.items() if isinstance(r, dict) and "off_vs_stock" in r}
    assert len(self.states) >= 26, len(self.states)

  def test_every_setting_off_is_the_stock_screen_pixel_for_pixel(self):
    for name, r in self.states.items():
      assert r["off_vs_stock"] == 0, f"{name}: {r['off_vs_stock']} pixels differ from the stock drawing"

  def test_the_side_panel_keeps_the_face_and_the_wheel(self):
    # the black panel on the left with upstream's face and wheel in it, pixel for pixel whatever is up; between them
    # upstream's car and distance bars, which HudDistanceBars hides as installed (2026-12-27): nothing there unless a new
    # limit or a curve is (hud_bar.py)
    for name, r in self.states.items():
      assert r["panel_lit"] > 0
      assert r["panel_vs_stock"] == 0, f"{name}: {r['panel_vs_stock']} pixels of the face or the wheel differ from stock"
      assert (r["gap_lit"] > 0) == (r["seen"]["kind"] is not None) and r["stock_gap_lit"] > 0, f"{name}: {r}"
    assert {n for n, r in self.states.items() if r["seen"]["kind"] == "ask"} == \
      {"confirm", "confirm_offset", "confirm_compact", "confirm_compact_plus", "critical_ask"}
    assert {n for n, r in self.states.items() if r["seen"]["kind"] == "curve"} == {"steer_limit_curve", "critical_curve"}
    assert self.r["cruise_face"]["panel_lit"] > self.r["cruise"]["panel_lit"] + 200, "with the driver's face"

  def test_the_distance_bars_come_back(self):
    b = self.r["gap"]["bars"]
    assert b["bars_vs_stock"] == 0 and b["stock_lit"] > 200, f"on: upstream's panel and screen, pixel for pixel {b}"
    assert b["lit"] == 0 and b["rest"] == 0, f"off: they alone are gone {b}"
    x0, y0, x1, y1 = b["box"]
    fx0, fy0, fx1, fy1 = self.r["gap"]["free"]
    assert fx0 <= x0 and fy0 <= y0 and x1 <= fx1 and y1 <= fy1, f"all of them inside the panel's free area: {self.r['gap']}"
    off, on, off_again = self.r["gap"]["live"]
    assert off == 0 < on and off_again == 0, f"switched while driving: {self.r['gap']['live']}"

  def test_the_speed_dial_stays(self):
    # the car's own cruise control driving the speed: upstream shows a dial there, and the toggle is not about it
    d = self.r["gap"]["dial"]
    assert d["vs_stock"] == 0 and d["lit"] > 200, d
    assert not d["free"] and not self.r["gap"]["free_with_bars"], "the middle is not free then, nor with the bars on"

  def test_nothing_overlaps_on_any_frame(self):
    assert self.r["frames"] > 4500, self.r["frames"]
    assert self.r["overlaps"] == {}, f"places of two parts that would touch, by scene: {self.r['overlaps']}"

  def test_the_places_are_where_it_is_drawn(self):
    # ... and those places are the truth: nothing the settings add is drawn away from them (but for a soft shadow)
    n = 0
    for name, r in self.states.items():
      if r["stray"] is not None:
        n += 1
        assert r["stray"] == 0, f"{name}: {r['stray']} pixels outside {r['seen']['places']}"
    for name, c in self.r["compact"].items():
      n += 1
      assert c["stray"] == 0, f"{name}: {c['stray']} pixels outside {c['seen']['places']}"
    assert n >= 20, n

  def test_nothing_over_the_road(self):
    # moving or stopped, no speed, no sign, no stop timer; the full-screen alert of a question is sunnypilot's own
    for name, r in self.states.items():
      if not r["alert"] or name in ("confirm", "confirm_offset", "critical", "critical_curve", "critical_ask"):
        assert r["road_vs_stock"] == 0, f"{name}: the stock road view, ball and all {r['road_box']}"

  def test_the_ball_is_upstreams(self):
    # test_nothing_over_the_road has it pixel for pixel; and what keeps off it goes by where it really is
    ball = self.r["ball"]
    ys = [b[1] for b, _ in ball]
    assert len(ball) == 30 and 10 <= min(ys) < 40 and 170 < max(ys) <= 198, f"most of its way, down and up again: {ys}"
    for b, lit in ball:
      assert lit is not None and all(abs(p - q) <= 2 for p, q in zip(b, lit, strict=True)), f"{b} {lit}"

  def test_an_alerts_own_setting_off_draws_it_as_stock(self):
    assert self.r["stopped_only_its_setting_off_vs_stock"] == 0
    assert self.r["steer_limit_stopped_only_its_setting_off_vs_stock"] == 0
    for name in ("changed", "disengage", "turn", "confirm_compact", "steer_limit_curve"):
      assert self.r[f"{name}_full_vs_stock"] == 0, f"{name}: its compact setting off - the stock full-screen alert"

  # ----------------------------------------------------------------------------------------- compact alerts
  def assert_banner(self, c, bottom):
    x0, y0, x1, y1 = c["box"]
    assert x0 >= X0 + 8 and y0 >= 6 and y1 <= bottom, f"top left, and nothing below it: the road stays clear {c}"
    assert x1 < STRIP_X - 10 and c["strip_px"] == 0, f"short of the ball's strip, the ball as it was: {c}"
    assert c["seen"]["banner"] == 1, c

  def test_the_question_is_the_side_panels_alone(self):
    for name in ("confirm_compact", "confirm_compact_plus", "confirm_compact_empty"):
      c = self.r["compact"][name]
      assert c["px"] == 0 and c["seen"]["banner"] == 0, f"{name}: pixel for pixel the screen without the alert {c}"
    assert self.r["compact"]["confirm_compact"]["seen"]["kind"] == "ask"

  def test_the_question_the_side_panel_cannot_ask_is_a_banner(self):
    # a car whose own cruise control has the speed: no key takes the limit, so no box asks for one
    c = self.r["compact"]["confirm_compact_pcm"]
    self.assert_banner(c, 6 + 66)
    assert c["seen"]["kind"] is None and c["seen"]["banner_text"] == ["Speed Limit Assist", "set to 130 km/h to engage"], c
    assert c["banner_white"] > 500, c

  def test_set_speed_changed_draws_nothing_and_frees_the_max_number(self):
    assert self.r["compact"]["changed"]["px"] == 0, "pixel for pixel the screen without the alert"
    m = self.r["changed_max"]
    assert m["noalert_vs_on"] == 0
    assert m["on"]["max_white"] > 2000 and m["on"]["mid_white"] == 0, f"the MAX number shows the new set speed: {m}"
    assert m["full"]["mid_white"] > 500, f"full screen: the alert's words {m}"

  def test_disengage_and_turn_notices_are_banners(self):
    for name, bottom in (("disengage", 6 + 66), ("turn", 6 + 40)):
      c = self.r["compact"][name]
      self.assert_banner(c, bottom)
      assert c["banner_white"] > 500, name

  def test_a_critical_alert_is_still_the_stock_full_screen(self):
    r = self.r["critical"]
    assert r["road_vs_stock"] == 0, "drawn exactly as stock"
    assert r["stock_banner_white"] > 300, "the full red alert and its text"

  # ----------------------------------------------------------------------------------------- the stop
  def test_the_stop_prompt_is_the_orange_wheel_and_nothing_else(self):
    # 2026-12-26, the owner: 66 s of 'take control' in 6 minutes, all of it standing still - "just make wheel orange"
    for name in ("stopped", "stopped_lead_departs", "creep"):
      c = self.r["compact"][name]
      assert c["px"] == 0, f"{name}: but for the wheel, pixel for pixel the screen with no prompt: {c}"
      assert c["wheel_orange"] > 300 and c["base_wheel_orange"] == 0, f"{name}: the wheel is orange: {c}"
      assert self.r[name]["stock_lower_orange"] > 1000 and self.r[name]["lower_orange"] == 0, f"{name}: stock covers the road"

  def test_the_wheel_says_it_whatever_openpilots_status(self):
    # stopped with cruise on and lane centering off (LONG_ONLY), or with the driver overriding, upstream's wheel stays
    # white: with the prompt drawn small nothing on the screen said 'take control'
    w = self.r["wheels"]
    for name in ("stopped", "steer_limit"):
      for status in ("ENGAGED", "LAT_ONLY", "LONG_ONLY", "OVERRIDE"):
        r = w[f"{name}_{status}"]
        assert r["orange"] > 300, f"{name} {status}: {r}"
        assert (r["stock_orange"] > 300) == (status in ("ENGAGED", "LAT_ONLY")), f"upstream's own rule has changed: {name} {status} {r}"
        assert r["full_vs_stock"] == 0, f"{name} {status}: the setting off - upstream's alert and upstream's wheel: {r}"
      assert w[f"{name}_DISENGAGED"]["orange"] == 0, f"{name}: openpilot off, as upstream"
    seq, engaged = w["seq_LONG_ONLY"], w["seq_ENGAGED"]
    assert seq[0] == 0 and seq[6] > 300 and seq[-1] == 0, f"it comes and goes with the prompt: {seq}"
    assert [n > 0 for n in seq] == [n > 0 for n in engaged], f"on the frames it does while engaged: {seq} {engaged}"

  def test_two_stops_in_a_drive_never_cover_the_road(self):
    stop1, departs, driving, stop2 = self.r["two_stops"]
    for s in (stop1, departs, driving, stop2):
      assert s["road_vs_no_prompt"] == 0, f"nothing over the road, also when the car ahead moves off: {self.r['two_stops']}"
    for s in (stop1, departs, stop2):
      assert s["wheel_orange"] > 300, s
    assert driving["wheel_orange"] == 0, driving
    assert self.r["prompt_frames"] == [0] * 13, f"nor for a frame as it comes and goes: {self.r['prompt_frames']}"

  def test_the_steering_limit_is_a_small_orange_banner(self):
    for name in ("steer_limit", "steer_limit_curve", "steer_limit_stopped"):
      c, r = self.r["compact"][name], self.r[name]
      self.assert_banner(c, 6 + 80)
      assert c["banner_orange"] > 6000 and c["banner_white"] > 800, f"{name}: the alert's orange, and its words: {c}"
      assert c["wheel_orange"] > 300, f"{name}: and upstream's orange wheel: {c}"
      assert r["lower_orange"] == 0 < r["stock_lower_orange"], f"{name}: the road below it is not covered"
      x0, _, x1, _ = c["box"]
      assert x1 - x0 < 300, f"{name}: well under the road's width: {c}"
    assert self.r["steer_limit_curve"]["seen"]["kind"] == "curve", "and the curve that caused it stays in the side panel"

  def test_the_steering_limit_as_the_wheel_alone(self):
    w = self.r["steer_wheel_only"]
    assert w["chosen"] == "banner", "the default, until the owner chooses"
    assert w["px"] == 0 and w["wheel_orange"] > 300, f"STEER_LIMIT_ALERT = 'wheel': the orange wheel, nothing else: {w}"

  def test_the_gateway_icon_falls_back_instead_of_crashing(self):
    g = self.r["gateway_icon"]
    assert g["b"][0] != 0 and g["b"][1] > 0, "icon B loads"
    assert g["fallback_id"] == g["software_id"] != 0, "a pointer in its place: the old icon, and the UI keeps going"

  # ----------------------------------------------------------------------------------------- the popup, close follow
  def test_the_personality_popup_names_the_one_bar_mode(self):
    p = self.r["popup"]
    assert p["two_bars"] == [], "nothing changed: no popup, and MAX has gone"
    assert p["one_bar"] == ["close follow", "driving personality"], p
    assert p["one_bar_later"] == [], "2.5 s, as upstream's"
    assert p["four_bars"] == ["relaxed", "driving personality"], p
    assert X0 + 200 < p["one_bar_right"] < STRIP_X, f"the longest of its names stops short of the ball's strip: {p}"

  def test_close_follows_mark_at_the_strips_foot(self):
    c = self.r["close_follow"]
    for name in ("curve", "cruise"):
      r = c[name]
      assert r["foot_lit"] > 60, f"{name}: the two-car mark drawn at the strip's foot {r}"
      x0, y0, x1, _ = r["box"]
      mx0, my0, mx1, my1 = r["mark"]
      assert x0 >= STRIP_X and y0 >= 180 and r["above_vs_ref"] == 0, f"{name}: only at the strip's foot, the ball where it was {r}"
      assert mx0 >= STRIP_X and mx1 <= 536 and my1 <= 240 - 8 and x0 <= mx0 and x1 >= mx1 - 2 and y0 <= my0 + 2, f"{name}: {r}"
    for name in ("shadow", "live_not_tightening", "setting_off"):
      assert c[name]["vs_ref"] == 0, f"{name}: nothing drawn {c[name]}"
    lit = c["seq_lit"]
    assert lit[0] == 0 and lit[1] == 0, f"not tightening, then its first 0.4 s: nothing {lit}"
    assert lit[2] > 60 and lit[3] > 60, f"shown, and held 0.8 s after it stops tightening {lit}"
    assert lit[4] == 0, f"then gone {lit}"
    # release13 review: close follow out, or a disengage, and the mark is gone 0.2 s later - not 1.15 s - and stays gone
    out = c["out_lit"]
    assert out[1] > 60 and out[4] > 60, f"shown before each {out}"
    assert out[2] == 0 and out[3] == 0, f"close follow out: gone within 0.2 s and nothing back while it stays out {out}"
    assert out[5] == 0 and out[6] == 0, f"disengaged: gone within 0.2 s, never back alone {out}"
    ball = c["ball"]
    assert ball[0] > 60 and ball[1] == 0 and ball[2] > 60, f"away while the ball is down there, back after it {ball}"
