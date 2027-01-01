"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4's HUD with a road under it: test_hud_render.py's harness (the real AugmentedRoadView in a headless
raylib window, in a child process) with what the model and the radar put on the picture - a synthetic modelV2 (lane lines,
road edges, a plan that cruises or brakes to a stop), radarState, radarTracks and calibration, on the comma 4's narrow and
wide camera. test_hud_render.py's own scenes have no calibration, so upstream draws nothing of this there.

  * the path, upstream's bar behind the car ahead, its bar across the lane where the driving model would stop (since 2026-12-27
    on the Elesys Accord too) and the radar's dots are really drawn;
  * what is ours in that bar, on every car and behind no setting: on a bend it lies across the path, from lane line to lane
    line (upstream draws it straight ahead of the car); a plan that hovers around the speed that counts as stopping does not
    blink it; it is bright only while openpilot brakes for that stop, else faint (upstream's looks the same in both); and it
    lies over the road view's dark bottom edge, so in the last meters too bright looks bright (upstream's sinks into it);
  * with every HUD setting off (and Car and Distance Bars on) the frame is the stock drawing's, pixel for pixel;
  * as installed, the HUD changes nothing of the road: every pixel that differs lies in the HUD's own places and the dots;
  * neither the bars nor the path run under a part of the HUD on any frame - only upstream's own MAX number, for its 2.5 s,
    reaches down to where a bar can be - and no radar dot is drawn where the HUD is.

Set HUD_RENDER_OUT=<dir> to keep the PNGs.
"""
from itertools import pairwise

from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.tests.test_hud_render import CHILD, run_child

ROAD_CHILD = CHILD.split("\nout = {}\n", maxsplit=1)[0] + r'''
from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import WIDE_CAM
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA
from openpilot.selfdrive.ui.mici.onroad import model_renderer as MR
from openpilot.selfdrive.ui.mici.onroad.cameraview import CameraView
from openpilot.selfdrive.ui.mici.onroad.torque_bar import TorqueBar
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import radar_dots

ON_DOTS = {**ON, HS.PARAM_RADAR_DOTS: True}
T, X = list(ModelConstants.T_IDXS), list(ModelConstants.X_IDXS)
tracks = []   # the radar's tracks this scene, (id, m ahead, m left)


class Tracks:
  """radar_dots.TracksSocket with our own radarTracks on it."""
  def __init__(self):
    m = messaging.new_message("radarTracks").radarTracks
    m.points = [dict(trackId=i, dRel=d, yRel=y) for i, d, y in tracks]
    self.tracks, self.valid, self.recv_t = m, True, 0.0

  def update(self, now):
    self.recv_t = now


ground = [rl.BLACK]   # the road's color


def black_camera(self, r, *a):
  self._calc_frame_matrix(r)   # what a camera picture asks for: it gives the model renderer its transform
  rl.draw_rectangle_rec(r, ground[0])


CameraView._render = black_camera


def road(stop_m=None, lead_d=None, v0=8.0, bend=0.0, lines=0.95, slowest=0.0, pedals=None, plan=None, asks=None):
  """After scene(): a lane with its edges, the model's plan - a steady brake from v0 to a stop stop_m ahead, or cruising
  at v0 - the calibration, the comma 4's camera, and the radar's tracks, the car lead_d ahead one of them. bend: the lane
  and the path bend * x^2 m to the right, x m ahead. lines: how sure the model is of the lane's two lines. slowest: the
  plan brakes to this speed, m/s, and keeps it. Openpilot follows the model to a stop, unless given: pedals, whether it has
  them (carControl.longActive); plan, its planner's (source, m/s2); asks, the model's own demand, m/s2."""
  a = v0 ** 2 / (2 * stop_m) if stop_m else 0.0
  slowest = min(slowest, v0)
  end = (v0 - slowest) / a if a else float("inf")
  yaw = list(sm["modelV2"].orientationRate.z) or [0.0] * len(T)   # scene()'s curve

  def model(m):
    xs = [v0 * u - a * u * u / 2 + slowest * (t - u) for t in T for u in [min(t, end)]]
    m.velocity.x, m.acceleration.x = [v0 - a * t if t < end else slowest for t in T], [-a if t < end else 0.0 for t in T]
    m.position.x, m.position.y, m.position.z = xs, [bend * x * x for x in xs], [0.0] * len(T)
    m.position.t, m.orientationRate.z = T, yaw
    for name, ys in (("laneLines", (-5.4, -1.8, 1.8, 5.4)), ("roadEdges", (-7.0, 7.0))):
      for line, y in zip(m.init(name, len(ys)), ys, strict=True):
        line.x, line.y, line.z, line.t = X, [y + bend * x * x for x in X], [1.22] * len(X), T
    m.laneLineProbs, m.roadEdgeStds = [0.4, lines, lines, 0.4], [0.6, 0.6]
    m.meta.disengagePredictions.brakeDisengageProbs = m.meta.disengagePredictions.steerOverrideProbs = [0.0] * 6
    for lead in m.init("leadsV3", 3):   # none, as the model says it: a place, and a probability of 0
      lead.x, lead.y = [50.0], [0.0]
    m.action.desiredAcceleration = -a if asks is None else asks
  put("modelV2", model)
  if stop_m is not None or pedals is not None:
    put("carControl", lambda c: setattr(c, "longActive", pedals is not False))
  source, target = plan or (("e2e", -a) if stop_m else ("cruise", 0.0))

  def calib(c):
    c.rpyCalib, c.height, c.calStatus = [0.0, 0.0, 0.0], [1.22], "calibrated"
  put("extrinsicsCalibration", calib)
  put("longitudinalPlan", lambda p: (setattr(p, "longitudinalPlanSource", source), setattr(p, "aTarget", target)))
  put("deviceState", lambda d: setattr(d, "deviceType", "mici"))
  put("narrowRoadCameraState", lambda c: setattr(c, "sensor", "os04c10"))
  tracks[:] = [(4, 22.0, -2.6), (5, 45.0, 6.0), (6, 60.0, 10.0), (7, 70.0, -14.0)]

  def radar(r):
    if lead_d is not None:
      r.leadOne.present, r.leadOne.dRel, r.leadOne.radarTrackId = True, lead_d, 3
      tracks.append((3, lead_d, 0.0))
  put("radarState", radar)
  sm["selfdriveState"].engageable = True


drawn = []   # the dots drawn this frame: (x, y, radius with its rim)
_draw_dot = radar_dots.draw_dot
radar_dots.draw_dot = lambda c, r, mark: (drawn.append((c.x, c.y, r + radar_dots.RIM)), _draw_dot(c, r, mark))


def meets(a, b):
  return a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5


def road_render(name, params, wide=False, stock=False, without=None, watch=None):
  """render(), with the road. without: a drawing method of the model renderer that does nothing. watch: a dict filled frame
  by frame - 'over' the HUD's places a bar runs into (upstream's MAX number apart), 'dots' the dots drawn where the HUD
  already was."""
  keep = []

  def setup(view):
    keep.append(view)
    m = view._model_renderer
    m.radar_dots = radar_dots.RadarDots(sock_factory=Tracks, clock=lambda: clock["t"])
    if wide:   # below 5 m/s the road view shows the wide camera
      view._switch_stream_if_needed, view._stream_type = (lambda sm: None), WIDE_CAM
    if without is not None:
      setattr(m, without, lambda *a, **k: None)
    if params[HS.PARAM_LANE_BLOCK]:   # upstream's road edges on these roads: what that setting makes of them, test_hud_lane_block.py
      m.road_edge_lines.color = lambda renderer, i, stock: stock
    if watch is None:
      return
    watch.update(over=[], dots=[], frames=0)
    real, before, max_place = view.render, [[]], []
    occupy = view._hud_renderer._occupy_max

    def occupy_max(r):
      n = len(hud_draw.occupied._now)
      occupy(r)
      max_place[:] = [[round(v, 1) for v in p] for p in hud_draw.occupied._now[n:]]
    view._hud_renderer._occupy_max = occupy_max

    def render_and_look(r):
      drawn.clear()
      max_place.clear()
      real(r)
      places = [[round(v, 1) for v in p] for p in hud_draw.occupied._now]
      for bar in (*m._lead_bars, m._stop_point):
        if bar.fade_filter.x > 0.02 and len(bar.bar):
          p = bar.bar + m._draw_offset()
          b = [round(float(v), 1) for v in (*p.min(axis=0), *p.max(axis=0))]
          watch["over"] += [[b, q] for q in places if meets(b, q) and q not in max_place]
      for x, y, r in drawn:
        watch["dots"] += [[x, y, q] for q in before[0] if q in places and radar_dots.touches(x, y, r, [q])]
      before[0] = places
      watch["frames"] += 1
    view.render = render_and_look
  img = render(name, params, stock=stock, setup=setup)
  return img, keep[0]._model_renderer


def bar_box(m, bar):
  if bar.fade_filter.x < 0.02 or not len(bar.bar):
    return None
  p = bar.bar + m._draw_offset()
  return [round(float(v), 1) for v in (*p.min(axis=0), *p.max(axis=0))]


def across(m, offset=0.0):
  """The stop bar's far edge, left and right, and the path and the lane's two lines there, x in screen px: from the model's
  message and the view's own transform. offset: the camera offset, m."""
  d, q = m._stop_point.d + RADAR_TO_CAMERA, sm["modelV2"]

  def at(line, lift):
    x, y, z = (np.interp(d, line.x, v) for v in (line.x, line.y, line.z))
    p = m._car_space_transform @ np.array([d, y + offset, z + lift])
    return round(float(p[0] / p[2] + m._draw_offset()[0]), 1)
  bar = m._stop_point.bar + m._draw_offset()
  return dict(bar=[round(float(bar[0, 0]), 1), round(float(bar[3, 0]), 1)], path=at(q.position, m._path_offset_z),
              lines=[at(q.laneLines[1], 0.0), at(q.laneLines[2], 0.0)])


V60 = dict(v=60 / KPH, limit=60, set_kph=60)
CURVE = dict(kph=37, confident=True)
roads = {   # name: (scene, road, wide camera, status)
  "cruise": (V60, dict(v0=16.0), False, "ENGAGED"),
  "lead": (V60, dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
  "lead_wide": (dict(v=3.0, limit=50), dict(lead_d=12.0), True, "ENGAGED"),
  "stop": (dict(v=30 / KPH, limit=50), dict(stop_m=25.0), False, "ENGAGED"),
  "stop_wide": (dict(v=4.0, limit=50), dict(stop_m=15.0), True, "ENGAGED"),
  "stop_right": (dict(v=30 / KPH, limit=50), dict(stop_m=25.0, bend=0.0024), False, "ENGAGED"),
  "stop_left": (dict(v=30 / KPH, limit=50), dict(stop_m=25.0, bend=-0.0032), False, "ENGAGED"),
  "stop_left_no_lines": (dict(v=30 / KPH, limit=50), dict(stop_m=25.0, bend=-0.0032, lines=0.2), False, "ENGAGED"),
  "stop_right_wide": (dict(v=4.0, limit=50), dict(stop_m=15.0, bend=0.008), True, "ENGAGED"),
  "stop_curve": (dict(v=45 / KPH, limit=60, curve=CURVE), dict(stop_m=40.0, v0=12.0), False, "ENGAGED"),
  "close_follow": (dict(V60, cf=(True, True)), dict(lead_d=12.0, v0=16.0), False, "ENGAGED"),
  "stopped": (dict(limit=40, v=0.0, standstill=True, alert=STOPPED), dict(lead_d=6.0), True, "ENGAGED"),
  "steer_limit": (dict(limit=50, v=40 / KPH, alert=SATURATED, curve=dict(CURVE, kph=32)), dict(lead_d=20.0), False, "ENGAGED"),
  "disengage": (dict(V60, alert=DISENGAGE), dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
  "disengaged": (dict(V60, enabled=False), dict(lead_d=30.0, v0=16.0), False, "DISENGAGED"),
  "approach": (dict(ahead=100, ahead_dist=300.0), dict(lead_d=30.0, v0=28.0), False, "ENGAGED"),
  "approach_far_lead": (dict(ahead=100, ahead_dist=300.0), dict(lead_d=80.0, v0=28.0), False, "ENGAGED"),
  "confirm": (dict(limit=50, v=27 / KPH, alert=CONFIRM, assist="preActive", set_kph=105, ask=(-1, 50)), dict(stop_m=20.0), False, "ENGAGED"),
  "critical": (dict(V60, alert=CRITICAL), dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
}
out = {}
for name, (kw, rd, wide, status) in roads.items():
  scene(**kw)
  road(**rd)
  ui_state.status = UIStatus[status]
  watch = {}
  on, m = road_render(f"road_{name}_on", ON_DOTS, wide, watch=watch)
  on_places, on_dots, on_kind = list(last["places"]), list(drawn), last["kind"]
  boxes = on_places + [[x - r, y - r, x + r, y + r] for x, y, r in on_dots]
  off, _ = road_render(f"road_{name}_off", OFF, wide)
  stock, sm_ = road_render(f"road_{name}_stock", ON, wide, stock=True)
  r = out[name] = {
    "off_vs_stock": same(off, stock), "stray": stray(on, stock, boxes), "alert": "alert" in kw,
    "lead": bar_box(m, m._lead_bars[0]), "stop": bar_box(m, m._stop_point),
    "stock_lead": bar_box(sm_, sm_._lead_bars[0]), "stock_stop": bar_box(sm_, sm_._stop_point),
    "places": on_places, "dots": [round(v, 1) for d in on_dots for v in d[:2]], "laid_out": len(m.radar_dots.dots),
    "stop_strength": round(m._stop_point.fade_filter.x, 2), "across": across(m) if len(m._stop_point.bar) else None,
    "over": watch["over"][:3], "kind": on_kind, "dots_under": watch["dots"][:3], "frames": watch["frames"]}
  if name in ("lead", "lead_wide", "close_follow", "disengaged") or name.startswith("stop_") or name == "stop":
    # what is drawn, by the same frame with that drawing left out
    no_bar = road_render(f"road_{name}_no_bar", ON_DOTS, wide, without="_draw_lead_indicator")[0]
    no_path = road_render(f"road_{name}_no_path", ON_DOTS, wide, without="_draw_path")[0]
    path = np.abs(on - no_path).max(axis=2) > 0
    r.update(bar_px=same(on, no_bar), bar_diff=diff_box(on, no_bar), path_px=int(path.sum()), path_diff=diff_box(on, no_path),
             path_under=sum(int(box(path, *(int(v) for v in p)).sum()) for p in on_places))
ui_state.status = UIStatus.ENGAGED

# the same stop, on a bend with a camera offset (Models > Adjust Camera Offset): in the path and the lines already
scene(v=30 / KPH, limit=50)
road(stop_m=25.0, bend=0.0024)
ui_state.active_bundle = {"runner": "test"}
_, m = road_render("road_stop_offset", {**ON_DOTS, "CameraOffset": -0.3})
offset = dict(across(m, -0.3), offset=m._camera_offset)
ui_state.active_bundle = None

# the same stop, who brakes for it: (status, road()'s arguments, the service that is not there). A steady 1.28 m/s2 stops the car
# there. The strength and the place of the bar after 5 s
BRAKES = {
  "openpilot": ("ENGAGED", {}, None),
  "openpilot, no lane centering": ("LONG_ONLY", {}, None),
  "openpilot, too weakly to stop there": ("ENGAGED", dict(plan=("e2e", -0.5), asks=-0.5), None),
  "a car ahead asks for a little more": ("ENGAGED", dict(plan=("lead0", -1.5)), None),
  "the set speed asks for a little more": ("ENGAGED", dict(plan=("cruise", -1.4)), None),
  "lane centering only": ("LAT_ONLY", dict(pedals=False), None),
  "gas": ("OVERRIDE", dict(pedals=False), None),
  "disengaged": ("DISENGAGED", dict(pedals=False), None),
  "a car ahead, the model hardly": ("ENGAGED", dict(plan=("lead0", -1.28), asks=-0.4), None),
  "the set speed, the model not": ("ENGAGED", dict(plan=("cruise", -1.0), asks=0.1), None),
  "the model speeds up": ("ENGAGED", dict(plan=("e2e", 0.4), asks=0.4), None),
  "no plan": ("ENGAGED", {}, "longitudinalPlan"),
  "no carControl": ("ENGAGED", {}, "carControl"),
}


def brakes(status, rd, missing, how):
  scene(v=30 / KPH, limit=50, enabled=status != "DISENGAGED")
  road(stop_m=25.0, **rd)
  ui_state.status = UIStatus[status]
  if missing is not None:
    if how == "last drive":
      sm.recv_frame[missing] = 0
    else:
      sm.alive[missing] = False   # it has stopped arriving; what it said last is that openpilot brakes


strength = {}
for name, args in BRAKES.items():
  # on: every setting on. off: every setting off. last drive: the message is there, but from before this drive started
  for how in ("on", *(["last drive"] if args[2] else []), *(["off"] if name in ("openpilot", "lane centering only") else [])):
    brakes(*args, how)
    _, m = road_render("road_stop_" + name.replace(" ", "_").replace(",", ""), OFF if how == "off" else ON)
    strength[f"{name}/{how}"] = [round(m._stop_point.fade_filter.x, 2), bar_box(m, m._stop_point)]
ui_state.status = UIStatus.ENGAGED


# what the driver sees of that strength, near and far: on a grey road, without upstream's steering arc, which lies over a near bar
def brightness(img, m):
  """The middle line of the stop bar in the picture, 0 to 255."""
  p = m._stop_point.bar + m._draw_offset()
  x0, x1 = (int(max(p[:, 0].min(), X0)), int(min(p[:, 0].max(), W)))
  return int(np.median(img[int(p[:, 1].mean()), x0 + (x1 - x0) // 8:x1 - (x1 - x0) // 8]))


in_picture = {}
appear, MR.STOP_APPEAR_DISTANCE = MR.STOP_APPEAR_DISTANCE, (0.0, 50.0)   # it came up further out
ground[0] = rl.Color(90, 90, 90, 255)
TorqueBar.render = lambda *a: None
for wide, stop_m in ((False, 20.0), (False, 9.0), (True, 4.0), (True, 3.0)):
  for braking in (True, False):
    scene(v=0.0 if wide else 20 / KPH, limit=50)
    road(stop_m=stop_m, pedals=braking)
    img, m = road_render(f"road_seen_{'wide' if wide else 'narrow'}_{stop_m:.0f}_{'braking' if braking else 'faint'}", ON, wide)
    in_picture[f"{'wide' if wide else 'narrow'} {stop_m:.0f} m {'braking' if braking else 'not'}"] = brightness(img, m)
del TorqueBar.render   # (Widget's)
ground[0], MR.STOP_APPEAR_DISTANCE = rl.BLACK, appear

# the stop bar's rule over time, at the screen's rate with a new plan 20 times a second
FPS = gui_app.target_fps


def approach(plan, v0=12.0, stop_m=45.0, brake=True, seconds=6.0, view=None):
  """The car on its way to a stop stop_m ahead, braking steadily for it or (brake=False) not. plan(t, m left): road()'s
  plan. Per frame: is the bar up, its distance, its place on the road, the plan's slowest speed. view: through the real view,
  the bar's strength."""
  sp, s, rows = MR.StopPoint(), 0.0, []
  for k in range(int(seconds * FPS)):
    t = k / FPS
    v = v0 - v0 ** 2 / (2 * stop_m) * t if brake else v0
    s += v / FPS
    if k % (FPS // 20) == 0 or view is not None:
      scene(v=v, limit=50)
      road(v0=v, **plan(t, stop_m - s))
    sm.updated["modelV2"] = k % (FPS // 20) == 0
    if view is not None:
      clock["t"] = 100.0 + t
      frame_once(view, "road_hover")
      sp = view._model_renderer._stop_point
      up = sp.fade_filter.x
    else:
      up = sp.update(sm["modelV2"], sm.updated["modelV2"], v, [])
    rows.append((up, sp.d, sp.d + s, min(sm["modelV2"].velocity.x)))
  return rows


def showings(rows):
  up = [False] + [bool(r[0]) for r in rows]
  return sum(b and not a for a, b in zip(up, up[1:]))


def after(rows, k):
  """s from frame k until the bar is down"""
  return next((i for i, r in enumerate(rows[k:]) if not r[0]), len(rows)) / FPS


def hover(t, left):   # half a second under the speed that counts as stopping, half a second over it, again and again
  return dict(stop_m=left, slowest=0.7 if int(t / 0.5) % 2 == 0 else 1.4)


stop_bar = {}
rows = approach(hover)
up = [r for r in rows if r[0]]
stop_bar["hover"] = dict(showings=showings(rows), at_the_end=bool(rows[-1][0]), near=round(up[-1][1], 1),
                         slid=round(max(r[2] for r in up) - min(r[2] for r in up), 2))
hold, MR.STOP_HOLD_SPEED = MR.STOP_HOLD_SPEED, MR.STOP_SPEED   # upstream's rule
stop_bar["hover_upstream"] = showings(approach(hover))
MR.STOP_HOLD_SPEED = hold
# under it for a tenth of a second, then over it: not enough for the bar to come up, and the hold is no reason to
stop_bar["hold_only"] = showings(approach(lambda t, left: dict(stop_m=left, slowest=0.7 if 1.0 <= t < 1.1 else 1.4)))
rows = approach(lambda t, left: dict(stop_m=left) if t < 2.0 else {})   # the light goes green
stop_bar["called_off"] = [showings(rows), after(rows, 2 * FPS)]
# the car rolls over the place at 3 m/s with a plan that keeps slowing to 1.4: nothing to hold any more
rows = approach(lambda t, left: dict(stop_m=max(left, 3.0), slowest=0.7 if left > 6.0 else 1.4), v0=3.0, stop_m=12.0, brake=False)
stop_bar["rolled_over"] = [showings(rows), after(rows, 4 * FPS)]

ui_state.params.v = dict(ON)
HS.hud_settings.get(force=True)
view = AugmentedRoadView()
view.set_rect(rect)
rows = approach(hover, view=view)
first = next((k for k, r in enumerate(rows) if r[0] > 0.9), 0)
stop_bar["hover_drawn"] = [round(first / FPS, 2), round(min(r[0] for r in rows[first:]), 2)]


# on the way to a light at 10 m/s, 1.25 m/s2, through the real view: the bar's strength per frame, from 1.5 s on. The change comes there
def change(before, then, back_after=None):
  def plan(t, left):
    changed = t >= 1.5 and (back_after is None or t < 1.5 + back_after)
    return dict(stop_m=left, **(then if changed else before))
  return [round(r[0], 3) for r in approach(plan, v0=10.0, stop_m=40.0, seconds=3.5, view=view)][int(1.5 * FPS):]


CAR_AHEAD = dict(plan=("lead0", -1.5), asks=-0.3)   # it decides, and the model hardly brakes
change_of = {
  "hop": change({}, CAR_AHEAD, back_after=0.25), "for good": change({}, CAR_AHEAD),
  "pedals taken": change({}, dict(pedals=False)), "pedals taken in a hop": change({}, dict(CAR_AHEAD, pedals=False)),
  "pedals given": change(dict(pedals=False), {}), "blink": change(dict(pedals=False), {}, back_after=0.05)}

# a frame that lays no bar out: the calibration is not this drive's. The bar itself is still what it was
approach(lambda t, left: dict(stop_m=left), v0=10.0, stop_m=40.0, seconds=1.5, view=view)
laid_out = brightness(grab(), view._model_renderer)
sm.recv_frame["extrinsicsCalibration"] = 0
frame_once(view, "road_no_calibration")
left_early = [laid_out, brightness(grab(), view._model_renderer), round(view._model_renderer._stop_point.fade_filter.x, 2)]
view.close()
print("RESULT " + json.dumps({"scenes": out, "overlaps": overlaps, "offset": offset, "strength": strength, "stop_bar": stop_bar,
                             "change": change_of, "fps": FPS, "seen": in_picture, "left_early": left_early}), flush=True)
'''


class TestHudOnTheRoad(OpenpilotTestCase):
  r: dict = {}
  stdout = stderr = ""
  returncode = -1

  @classmethod
  def setup_class(cls):
    cls.r, cls.stdout, cls.stderr, cls.returncode = run_child(ROAD_CHILD)

  def setUp(self):
    super().setUp()
    if "INIT_OK" not in self.stdout:
      self.skipTest(f"no headless raylib window here: {self.stderr[-300:]}")
    assert self.returncode == 0 and self.r, self.stderr[-3000:]
    self.scenes = self.r["scenes"]

  def test_the_path_and_the_bars_are_drawn(self):
    for name in ("lead", "lead_wide", "close_follow", "disengaged"):
      s = self.scenes[name]
      assert s["lead"] is not None and s["stop"] is None and s["bar_px"] > 100, f"{name}: the car ahead's bar {s}"
      assert all(abs(a - b) <= 3 for a, b in zip(s["lead"], s["bar_diff"], strict=True)), f"{name}: where it is laid out {s}"
    for name in ("stop", "stop_wide", "stop_curve", "stop_right", "stop_left", "stop_left_no_lines", "stop_right_wide"):
      s = self.scenes[name]
      assert s["stop"] is not None and s["lead"] is None and s["bar_px"] > 300, f"{name}: the stop bar, on this car too {s}"
      assert all(abs(a - b) <= 4 for a, b in zip(s["stop"], s["bar_diff"], strict=True)), f"{name}: {s}"
    for name in ("lead", "stop", "stop_curve", "stop_right", "stop_left", "close_follow"):
      assert self.scenes[name]["path_px"] > 3000, f"{name}: the path {self.scenes[name]}"
    assert self.scenes["disengaged"]["path_px"] == 0, "upstream fades it out while disengaged"
    assert self.scenes["cruise"]["lead"] is None and self.scenes["cruise"]["stop"] is None

  def test_the_stop_bar_lies_across_the_path_on_a_bend(self):
    # upstream measures the bar's ends from the path and then draws them straight ahead of the car: on these bends 50 to 75
    # px beside the path, over the next lane. FORK(HUD), mici model_renderer.py
    bends = [name for name in self.scenes if name.startswith(("stop_right", "stop_left"))]
    assert len(bends) == 4
    for name in ("stop", "stop_wide", "stop_curve", *bends):
      q = self.scenes[name]["across"]
      middle = sum(q["bar"]) / 2
      if name == "stop_left_no_lines":   # an ordinary lane's width, around the path
        assert abs(middle - q["path"]) <= 2, f"{name}: {q}"
      else:   # (the path ends where the camera would stop and the bar lies at the car's nose, 1.5 m on, where the lane has bent on)
        assert all(abs(a - b) <= 2 for a, b in zip(q["bar"], q["lines"], strict=True)), f"{name}: from lane line to lane line {q}"
        assert abs(middle - q["path"]) <= 10, f"{name}: its middle on the path {q}"
      if name in bends:
        assert abs(q["path"] - self.scenes["stop"]["across"]["path"]) > 40, f"{name}: a bend that shows it {q}"
    q = self.r["offset"]   # it is in the path and the lines already: once, not twice
    assert q["offset"] == -0.3 and all(abs(a - b) <= 2 for a, b in zip(q["bar"], q["lines"], strict=True)), q

  def test_a_hovering_plan_does_not_blink_the_stop_bar(self):
    # upstream counts a stop only while the plan drops under 1 m/s: a plan that hovers there on the way to a red light took
    # the bar away and brought it back, and from 8 m on took it away for good. FORK(HUD): STOP_HOLD_SPEED
    q = self.r["stop_bar"]
    assert q["hover_upstream"] >= 3, f"the case is a real one: {q}"
    assert q["hover"]["showings"] == 1 and q["hover"]["at_the_end"] and q["hover"]["near"] < 4, q
    assert q["hover"]["slid"] < 0.5, f"it stays where it is on the road {q}"
    shown_after, weakest = q["hover_drawn"]
    assert shown_after < 1.0 and weakest >= 0.9, f"and on the real view {q}"

  def test_the_hold_neither_shows_nor_keeps_a_stop_the_model_does_not_plan(self):
    q = self.r["stop_bar"]
    assert q["hold_only"] == 0, f"it comes up by upstream's rule only {q}"
    for name in ("called_off", "rolled_over"):   # the light goes green; the car is past the place
      n, gone_after = q[name]
      assert n == 1 and gone_after <= 0.6, f"{name}: gone as fast as upstream's {q}"

  BRIGHT, FAINT = 1.0, 0.45

  def test_the_stop_bar_is_bright_only_while_openpilot_brakes_for_it(self):
    # the owner, 2026-12-27: 'make the bar fainter when its not braking'. The names are those of BRAKES above. The same with
    # every setting off, and in the same place in every state
    q = self.r["strength"]
    # (bright: it brakes now. Not that this will do: "too weakly" would stop the car 40 m past it, and the owner's text says so)
    bright = {"openpilot", "openpilot, no lane centering", "openpilot, too weakly to stop there",
              "a car ahead asks for a little more", "the set speed asks for a little more"}
    assert len(q) == 17 and bright < {name.split("/")[0] for name in q}, q
    for name, (strength, place) in q.items():
      assert strength == (self.BRIGHT if name.split("/")[0] in bright else self.FAINT), f"{name}: {strength}, {q}"
      assert place == q["openpilot/on"][1], f"{name}: {q}"

  def test_a_bright_stop_bar_looks_bright_in_the_last_meters_too(self):
    # under the road view's bottom fade, as upstream draws it, a braking bar 10 m ahead was darker than a faint one 20 m ahead, and
    # 9 m ahead hardly there: 'openpilot has stopped braking', while it had not
    q = self.r["seen"]
    braking, faint = ([v for name, v in q.items() if name.endswith(end)] for end in ("braking", "not"))
    assert len(braking) == len(faint) == 4, q
    assert min(braking) >= 250 and max(faint) <= 180, f"every braking bar is brighter than any other {q}"
    assert min(faint) >= 110, f"and a faint one is there to the end {q}"

  def test_no_stop_bar_on_a_frame_that_lays_none_out(self):
    # the model renderer lays it out, the road view draws it: with no calibration upstream draws none, so not the last one either
    there, gone, strength = self.r["left_early"]
    assert there >= 250 and gone == 0 and strength > 0.9, self.r["left_early"]

  def seconds_until(self, name, level):
    rows, fps = self.r["change"][name], self.r["fps"]
    return next((k + 1 for k, x in enumerate(rows) if abs(x - level) < 0.05), 10 ** 6) / fps

  def test_the_driver_taking_the_pedals_shows_within_a_third_of_a_second(self):
    for name in ("pedals taken", "pedals taken in a hop"):
      assert self.r["change"][name][-1] == self.FAINT and self.seconds_until(name, self.FAINT) <= 0.3, f"{name}: {self.r['change'][name]}"
    assert self.r["change"]["pedals given"][0] < 0.55 and self.seconds_until("pedals given", self.BRIGHT) <= 0.3, self.r["change"]

  def test_a_short_hop_of_the_plan_does_not_flicker_the_stop_bar(self):
    # the plan's source and target hopped to a car well past the stop for 0.12 s on the way to a recorded red light
    q = self.r["change"]
    assert min(q["hop"]) >= 0.99, f"a quarter of a second of it: {q['hop']}"
    assert q["for good"][-1] == self.FAINT and 0.3 < self.seconds_until("for good", self.FAINT) <= 0.7, q["for good"]

  def test_the_stop_bars_strength_changes_softly(self):
    for name, rows in self.r["change"].items():
      assert max(abs(b - a) for a, b in pairwise(rows)) <= 0.55 * 1.05 / (0.1 * self.r["fps"] + 1), f"{name}: {rows}"
    for name, down in (("pedals taken", True), ("for good", True), ("pedals given", False)):   # one change, one way
      rows = self.r["change"][name]
      assert rows == sorted(rows, reverse=down), f"{name}: {rows}"
    assert max(self.r["change"]["blink"]) < 0.8 and self.r["change"]["blink"][-1] == self.FAINT, self.r["change"]["blink"]

  def test_every_setting_off_is_the_stock_screen_with_the_road_too(self):
    assert len(self.scenes) >= 19
    for name, s in self.scenes.items():
      assert s["off_vs_stock"] == 0, f"{name}: {s['off_vs_stock']} pixels differ from the stock drawing"

  def test_the_hud_changes_nothing_of_the_road(self):
    # as installed, with the radar's dots: what differs from the stock screen lies in the HUD's places and the dots - so the
    # path, the lane lines and both bars are the stock screen's, pixel for pixel (upstream's, but for the stop bar's place on a
    # bend, its hold, its strength and that it lies over the bottom fade, which no setting changes: the tests above)
    n = 0
    for name, s in self.scenes.items():
      assert (s["lead"], s["stop"]) == (s["stock_lead"], s["stock_stop"]), f"{name}: {s}"
      if not s["alert"] or name == "critical":   # (the other alerts are drawn small, over the road stock covers)
        n += 1
        assert s["stray"] == 0, f"{name}: {s['stray']} pixels outside {s['places']} and the dots"
    assert n >= 15, n

  def test_the_bars_and_the_path_run_under_nothing_of_the_hud(self):
    for name, s in self.scenes.items():
      assert s["frames"] == 100 and s["over"] == [], f"{name}: a bar and a part of the HUD: {s['over']}"
      if "path_under" in s:
        assert s["path_under"] == 0, f"{name}: {s['path_under']} pixels of the path in {s['places']}"
    assert self.r["overlaps"] == {}, self.r["overlaps"]

  def test_the_limit_and_the_curve_leave_the_road_alone(self):
    # until 2026-12-27 the coming limit's card touched the bar of a car 80 m ahead, and the confirm's card lay over the end of
    # a bar 20 m ahead. They are in the side panel now (test_hud_bar.py): in these scenes nothing of them is over the road
    for name, kind in (("approach", "ahead"), ("approach_far_lead", "ahead"), ("confirm", "ask"), ("stop_curve", "curve"),
                       ("steer_limit", "curve"), ("cruise", None)):
      assert self.scenes[name]["kind"] == kind, f"{name}: {self.scenes[name]['kind']}"
    for name in ("approach", "approach_far_lead", "confirm"):
      s = self.scenes[name]
      assert len(s["places"]) == 1 and s["places"][0][0] > 464, f"{name}: only the ball {s['places']}"

  def test_no_radar_dot_where_the_hud_is(self):
    for name, s in self.scenes.items():
      assert s["dots_under"] == [], f"{name}: {s['dots_under']}"
    for name in ("lead", "stop", "close_follow"):
      assert self.scenes[name]["dots"] and self.scenes[name]["laid_out"] >= 4, f"{name}: the dots are drawn {self.scenes[name]}"
