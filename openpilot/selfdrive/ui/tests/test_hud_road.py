"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4's HUD with a road under it: test_hud_render.py's harness (the real AugmentedRoadView in a headless
raylib window, in a child process) with what the model and the radar put on the picture - a synthetic modelV2 (lane lines,
road edges, a plan that cruises or brakes to a stop), radarState, radarTracks and calibration, on the comma 4's narrow and
wide camera. test_hud_render.py's own scenes have no calibration, so upstream draws nothing of this there.

  * the path, upstream's bar behind the car ahead, its bar across the lane where openpilot plans to stop (since 2026-12-27 on
    the Elesys Accord too) and the radar's dots are really drawn;
  * with every HUD setting off (and Car and Distance Bars on) the frame is the stock drawing's, pixel for pixel;
  * as installed, the HUD changes nothing of the road: every pixel that differs lies in the HUD's own places and the dots;
  * neither the bars nor the path run under a part of the HUD on any frame, but for the card in MAX's place (known, below),
    and no radar dot is drawn where the HUD is.

Set HUD_RENDER_OUT=<dir> to keep the PNGs.
"""
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.tests.test_hud_render import CHILD, run_child

ROAD_CHILD = CHILD.split("\nout = {}\n", maxsplit=1)[0] + r'''
from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import WIDE_CAM
from openpilot.selfdrive.ui.mici.onroad.cameraview import CameraView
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


def black_camera(self, r, *a):
  self._calc_frame_matrix(r)   # what a camera picture asks for: it gives the model renderer its transform
  rl.draw_rectangle_rec(r, rl.BLACK)


CameraView._render = black_camera


def road(stop_m=None, lead_d=None, v0=8.0):
  """After scene(): a straight lane with its edges, the model's plan - a steady brake from v0 to a stop stop_m ahead, or
  cruising at v0 - the calibration, the comma 4's camera, and the radar's tracks, the car lead_d ahead one of them."""
  a = v0 ** 2 / (2 * stop_m) if stop_m else 0.0
  end = v0 / a if a else float("inf")
  yaw = list(sm["modelV2"].orientationRate.z) or [0.0] * len(T)   # scene()'s curve

  def model(m):
    m.velocity.x, m.acceleration.x = [max(v0 - a * t, 0.0) for t in T], [-a if t < end else 0.0 for t in T]
    m.position.x = [v0 * t - a * t * t / 2 if t < end else stop_m for t in T]
    m.position.y = m.position.z = [0.0] * len(T)
    m.position.t, m.orientationRate.z = T, yaw
    for name, ys in (("laneLines", (-5.4, -1.8, 1.8, 5.4)), ("roadEdges", (-7.0, 7.0))):
      for line, y in zip(m.init(name, len(ys)), ys, strict=True):
        line.x, line.y, line.z, line.t = X, [y] * len(X), [1.22] * len(X), T
    m.laneLineProbs, m.roadEdgeStds = [0.4, 0.95, 0.95, 0.4], [0.6, 0.6]
    m.meta.disengagePredictions.brakeDisengageProbs = m.meta.disengagePredictions.steerOverrideProbs = [0.0] * 6
    m.init("leadsV3", 3)
  put("modelV2", model)

  def calib(c):
    c.rpyCalib, c.height, c.calStatus = [0.0, 0.0, 0.0], [1.22], "calibrated"
  put("extrinsicsCalibration", calib)
  put("longitudinalPlan", lambda p: setattr(p, "longitudinalPlanSource", "cruise"))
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
  by frame - 'over' the HUD's places a bar runs into, 'card' the same for the card in MAX's place (MAX itself is upstream's),
  'dots' the dots drawn where the HUD already was."""
  keep = []

  def setup(view):
    keep.append(view)
    m = view._model_renderer
    m.radar_dots = radar_dots.RadarDots(sock_factory=Tracks, clock=lambda: clock["t"])
    if wide:   # below 5 m/s the road view shows the wide camera
      view._switch_stream_if_needed, view._stream_type = (lambda sm: None), WIDE_CAM
    if without is not None:
      setattr(m, without, lambda *a, **k: None)
    if watch is None:
      return
    watch.update(over=[], card=[], dots=[], frames=0)
    real, before = view.render, [[]]

    def render_and_look(r):
      drawn.clear()
      real(r)
      places = [[round(v, 1) for v in p] for p in hud_draw.occupied._now]
      card = calls["approach"] + calls["box"] + calls["done"] > 0
      for bar in (*m._lead_bars, m._stop_point):
        if bar.fade_filter.x > 0.02 and len(bar.bar):
          p = bar.bar + m._draw_offset()
          b = [round(float(v), 1) for v in (*p.min(axis=0), *p.max(axis=0))]
          for q in places:
            if meets(b, q) and (card or q not in max_place):
              watch["card" if q in max_place else "over"].append([b, q])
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


V60 = dict(v=60 / KPH, limit=60, set_kph=60)
CURVE = dict(curve_kph=37, confident=True)
roads = {   # name: (scene, road, wide camera, status)
  "cruise": (V60, dict(v0=16.0), False, "ENGAGED"),
  "lead": (V60, dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
  "lead_wide": (dict(v=3.0, limit=50), dict(lead_d=12.0), True, "ENGAGED"),
  "stop": (dict(v=30 / KPH, limit=50), dict(stop_m=25.0), False, "ENGAGED"),
  "stop_wide": (dict(v=4.0, limit=50), dict(stop_m=15.0), True, "ENGAGED"),
  "stop_curve": (dict(v=45 / KPH, limit=60, rail=CURVE), dict(stop_m=40.0, v0=12.0), False, "ENGAGED"),
  "close_follow": (dict(V60, cf=(True, True)), dict(lead_d=12.0, v0=16.0), False, "ENGAGED"),
  "stopped": (dict(limit=40, v=0.0, standstill=True, alert=STOPPED), dict(lead_d=6.0), True, "ENGAGED"),
  "steer_limit": (dict(limit=50, v=40 / KPH, alert=SATURATED, rail=dict(CURVE, curve_kph=32)), dict(lead_d=20.0), False, "ENGAGED"),
  "disengage": (dict(V60, alert=DISENGAGE), dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
  "disengaged": (dict(V60, enabled=False), dict(lead_d=30.0, v0=16.0), False, "DISENGAGED"),
  "approach": (dict(ahead=100, ahead_dist=300.0), dict(lead_d=30.0, v0=28.0), False, "ENGAGED"),
  "approach_far_lead": (dict(ahead=100, ahead_dist=300.0), dict(lead_d=80.0, v0=28.0), False, "ENGAGED"),
  "confirm": (dict(limit=50, v=27 / KPH, alert=CONFIRM, assist="preActive", set_kph=105), dict(stop_m=20.0), False, "ENGAGED"),
  "critical": (dict(V60, alert=CRITICAL), dict(lead_d=30.0, v0=16.0), False, "ENGAGED"),
}
out = {}
for name, (kw, rd, wide, status) in roads.items():
  scene(**kw)
  road(**rd)
  ui_state.status = UIStatus[status]
  watch = {}
  on, m = road_render(f"road_{name}_on", ON_DOTS, wide, watch=watch)
  on_places, on_dots = list(last["places"]), list(drawn)
  boxes = on_places + [[x - r, y - r, x + r, y + r] for x, y, r in on_dots]
  off, _ = road_render(f"road_{name}_off", OFF, wide)
  stock, sm_ = road_render(f"road_{name}_stock", ON, wide, stock=True)
  r = out[name] = {
    "off_vs_stock": same(off, stock), "stray": stray(on, stock, boxes), "alert": "alert" in kw,
    "lead": bar_box(m, m._lead_bars[0]), "stop": bar_box(m, m._stop_point),
    "stock_lead": bar_box(sm_, sm_._lead_bars[0]), "stock_stop": bar_box(sm_, sm_._stop_point),
    "places": on_places, "dots": [round(v, 1) for d in on_dots for v in d[:2]], "laid_out": len(m.radar_dots.dots),
    "over": watch["over"][:3], "card": watch["card"][:1] + watch["card"][-1:], "dots_under": watch["dots"][:3], "frames": watch["frames"]}
  if name in ("lead", "lead_wide", "stop", "stop_wide", "stop_curve", "close_follow", "disengaged"):
    # what is drawn, by the same frame with that drawing left out
    no_bar = road_render(f"road_{name}_no_bar", ON_DOTS, wide, without="_draw_lead_indicator")[0]
    no_path = road_render(f"road_{name}_no_path", ON_DOTS, wide, without="_draw_path")[0]
    path = np.abs(on - no_path).max(axis=2) > 0
    r.update(bar_px=same(on, no_bar), bar_diff=diff_box(on, no_bar), path_px=int(path.sum()), path_diff=diff_box(on, no_path),
             path_under=sum(int(box(path, *(int(v) for v in p)).sum()) for p in on_places))
ui_state.status = UIStatus.ENGAGED
print("RESULT " + json.dumps({"scenes": out, "overlaps": overlaps}), flush=True)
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
    for name in ("stop", "stop_wide", "stop_curve"):
      s = self.scenes[name]
      assert s["stop"] is not None and s["lead"] is None and s["bar_px"] > 300, f"{name}: the stop bar, on this car too {s}"
      assert all(abs(a - b) <= 3 for a, b in zip(s["stop"], s["bar_diff"], strict=True)), f"{name}: {s}"
    for name in ("lead", "stop", "stop_curve", "close_follow"):
      assert self.scenes[name]["path_px"] > 3000, f"{name}: the path {self.scenes[name]}"
    assert self.scenes["disengaged"]["path_px"] == 0, "upstream fades it out while disengaged"
    assert self.scenes["cruise"]["lead"] is None and self.scenes["cruise"]["stop"] is None

  def test_every_setting_off_is_the_stock_screen_with_the_road_too(self):
    assert len(self.scenes) >= 15
    for name, s in self.scenes.items():
      assert s["off_vs_stock"] == 0, f"{name}: {s['off_vs_stock']} pixels differ from the stock drawing"

  def test_the_hud_changes_nothing_of_the_road(self):
    # as installed, with the radar's dots: what differs from the stock screen lies in the HUD's places and the dots - so the
    # path, the lane lines and both bars are upstream's, pixel for pixel
    n = 0
    for name, s in self.scenes.items():
      assert (s["lead"], s["stop"]) == (s["stock_lead"], s["stock_stop"]), f"{name}: {s}"
      if not s["alert"] or name == "critical":   # (the other alerts are drawn small, over the road stock covers)
        n += 1
        assert s["stray"] == 0, f"{name}: {s['stray']} pixels outside {s['places']} and the dots"
    assert n >= 11, n

  def test_the_bars_and_the_path_run_under_nothing_of_the_hud(self):
    for name, s in self.scenes.items():
      assert s["frames"] == 100 and s["over"] == [], f"{name}: a bar and a part of the HUD: {s['over']}"
      if "path_under" in s:
        assert s["path_under"] == 0, f"{name}: {s['path_under']} pixels of the path in {s['places']}"
    assert self.r["overlaps"] == {}, self.r["overlaps"]

  def test_only_the_card_reaches_a_bar(self):
    # known: MAX's place reaches down to the horizon, so the coming limit's card touches the bar of a car 80 m ahead, and
    # the confirm's card lies over the end of a bar 20 m ahead (as upstream's own MAX number does). Drawn over it, never
    # under. The card is to leave this place (the limit moves into the black panel): then this set is empty
    assert {name for name, s in self.scenes.items() if s["card"]} == {"approach_far_lead", "confirm"}, \
      {name: s["card"] for name, s in self.scenes.items() if s["card"]}

  def test_no_radar_dot_where_the_hud_is(self):
    for name, s in self.scenes.items():
      assert s["dots_under"] == [], f"{name}: {s['dots_under']}"
    for name in ("lead", "stop", "close_follow"):
      assert self.scenes[name]["dots"] and self.scenes[name]["laid_out"] >= 4, f"{name}: the dots are drawn {self.scenes[name]}"
    s = self.scenes["confirm"]
    assert 2 * s["laid_out"] > len(s["dots"]) > 0, f"those under the card are left out, the others not: {s}"
