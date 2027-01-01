"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): 'no lane change there' as a small sign on the side the driver signals (HudLaneBlock; the owner's choice of
2027-01-01: his options A and C together. From 2026-10-12 to then, an orange box in the top corner over the road).

While the blinker asks for a lane change that DesireHelper refuses - a road edge on that side (RELC) or a car in the
blind spot - selfdrived raises laneChangeRoadEdge / laneChangeBlocked. Upstream the comma 4 draws them as an orange
alert over the road and chimes each time one appears. With the setting on, selfdrived drops both alerts
(sunnypilot/selfdrive/selfdrived/lane_block_alert.py) and this sign shows the refusal instead: a grey arrow that runs
into a white wall, with the word 'edge', or into a small white car, with the word 'car'.

  * LEFT: in the black side panel, in the steering wheel's place. Beside the map there is no panel: on a small black patch
    in that place, in navigation's left column.
  * RIGHT: on a small black tab in the road view's bottom right corner; the wheel stays. The confidence ball makes way only
    where the tab is (ConfidenceBallSP.gives_way), close follow's mark while it is up.
  * A nudge toward the blinker that the block refused (modelDataV2SP.laneChangeNudgeRefused, from DesireHelper) flashes the
    wall, or the car, orange twice, and selfdrived chimes once for it: both on the flag's rising edge, which DesireHelper
    lets come at most once in 2 s. An alert that is up can leave out either (below). Orange only then.
  * The road edge on that side is a white line while the sign says 'edge', and flashes with the wall (hud_road_edge.py).

THE WHEEL COMES FIRST. The sign is gone on the frame any alert comes that draws something, the lane-change ones aside, on
the frame the wheel has a warning to show, whether or not its alert draws anything, and on the frame openpilot stops
steering - in the middle of a flash too. The wheel is then there, and orange from its first frame for a warning
(HudRendererSP.set_wheel_critical_icon). Upstream's wheel is drawn on every frame, and the sign over it, so nothing
about the wheel waits for the sign.

A NUDGE REFUSED WHILE AN ALERT IS UP. If the alert draws something the sign is gone, so nothing flashes; if it draws nothing
over the road the sign is up, and flashes. The chime is Priority.LOWER: it does not play while an alert at LOW or above is up.
So the wall flashes WITHOUT the chime while the speed limit's question is up, whose box is in the side panel (hud_bar.py), and
for the 5 s of 'set speed changed' and its like: all LOW, and drawn as nothing (hud_model.COMPACT_LIMIT, with
HudCompactLimitPrompts on).

NO FLICKER. The sign says what the model's message says now, never a guess, but it does not come and go with every message:
once up it stays MIN_S if the request is dropped, and until both flashes are over; a block that lets go for less than GAP_S
leaves it up. When the lane change is allowed it starts to go after GAP_S, when one starts on that frame: openpilot is then
doing what the sign says it will not. It fades in and out in FADE_S: first the black, then what is on it, so it never lies on
the wheel. Only what cuts it (above) leaves out the fade.
"""
from dataclasses import dataclass

import raylib_nb as rl

from openpilot.cereal import log
from openpilot.selfdrive.ui.mici.onroad import SIDE_PANEL_WIDTH
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_alerts, hud_draw as hd
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import event_name
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_panel import WHEEL_TOP

LaneChangeState = log.LaneChangeState
LaneChangeDirection = log.LaneChangeDirection

LEFT, RIGHT = "left", "right"
EDGE, CAR = "edge", "car"   # the reason, as the sign writes it

GREY = (178, 178, 178)      # the arrow
WHITE = (255, 255, 255)
ORANGE = (255, 115, 0)      # the wheel's own warning color (mici hud_renderer.py: WHEEL_ORANGE)
BLACK = (0, 0, 0)

# px, as on the picture the owner chose from
ARROW_W, ARROW_H, HEAD, SHAFT = 31, 28, 15, 11
GAP = 5                     # between the arrow's tip and what it runs into
WALL_W, WALL_H = 5.5, 42
CAR_W, CAR_H = 19, 38
WORD_SIZE = 17
PANEL_ARROW_Y, PANEL_WORD_Y = 42, 13   # LEFT: above the panel's bottom edge
PATCH_R = 10                           # ... its black patch beside the map, as the new speed limit's above it (hud_bar.py)
TAB_W, TAB_H, TAB_R = 66, 92, 16       # RIGHT
TAB_ARROW_Y, TAB_WORD_Y = 35, 71       # below the tab's top edge

FLASH_S = 0.18              # a refused nudge: two flashes, 0.18 s on, 0.18 s off
FLASHES = 2
FADE_S = 0.2                # in and out: the black in the first half, the sign on it in the second
MIN_S = 1.0                 # once up, at least this long while nothing else says otherwise: shorter is a flicker, not a word
GAP_S = 0.2                 # a block that lets go for less than this has not let go
STALE_S = 0.25              # no frame drawn for this long: the sign's state is old, not fading

# the alerts of the lane change itself: they never cut the sign (it goes by the model's state, not by them)
LANE_CHANGE_ALERTS = ("preLaneChangeLeft", "preLaneChangeRight", "laneChange")


@dataclass(frozen=True)
class Block:
  side: str        # LEFT / RIGHT: the blinker's
  word: str        # EDGE / CAR
  refused: bool    # a nudge toward it is being refused (DesireHelper.nudge_refused)


def waiting_side(sm, started_frame: int = 0) -> str | None:
  """The side a lane change waits on (preLaneChange), or None."""
  if sm.recv_frame['modelV2'] < started_frame:
    return None
  meta = sm['modelV2'].meta
  if meta.laneChangeState != LaneChangeState.preLaneChange:
    return None
  return LEFT if meta.laneChangeDirection == LaneChangeDirection.left else \
         RIGHT if meta.laneChangeDirection == LaneChangeDirection.right else None


def lane_block(sm, started_frame: int = 0) -> Block | None:
  """The block selfdrived acts on now (selfdrived.py, 'Handle lane change'), or None."""
  side = waiting_side(sm, started_frame)
  if side is None:
    return None
  cs = sm['carState']
  fresh_sp = sm.recv_frame['modelDataV2SP'] >= started_frame
  md = sm['modelDataV2SP']
  if cs.leftBlindspot if side == LEFT else cs.rightBlindspot:
    word = CAR
  elif fresh_sp and (md.leftLaneChangeEdgeBlock if side == LEFT else md.rightLaneChangeEdgeBlock):
    word = EDGE
  else:
    return None
  return Block(side, word, bool(fresh_sp and md.laneChangeNudgeRefused))


def flash_lit(t: float) -> bool:
  """Orange t s after a refused nudge: FLASHES flashes of FLASH_S, FLASH_S apart."""
  return 0.0 <= t < 2 * FLASH_S * FLASHES and int(t / FLASH_S) % 2 == 0


def cuts_sign(alert) -> bool:
  """An alert on screen that the sign is gone for: any but the lane change's own and those drawn as nothing."""
  return alert is not None and event_name(alert) not in LANE_CHANGE_ALERTS and not hud_alerts.frees_top_icons(alert)


class LaneBlockSign:
  """One per HUD renderer, which update()s it once a frame, before anything asks."""
  def __init__(self):
    self.clear()
    self._refused = False            # the last message's flag
    self._t = -1e9

  def clear(self) -> None:
    """Gone, this frame."""
    self._shown: Block | None = None   # what is up, or fading out
    self._alpha = 0.0
    self._since = self._seen = 0.0     # when it came up, and when its block was last there
    self._flash_t0 = -1e9
    self.tab: tuple | None = None      # where this frame drew the right sign's tab (x0, y0, x1, y1)

  def update(self, sm, on: bool, now: float, started_frame: int = 0, alert=None, warned: bool = False, steering: bool = True) -> None:
    """alert: this frame's, or the one fading out (AlertRenderer.will_render()). warned: the wheel has a warning to show.
    steering: openpilot has the wheel, or shares it with the driver."""
    dt, self._t = now - self._t, now
    self.tab = None
    b = lane_block(sm, started_frame) if on else None
    nudged = b is not None and b.refused and not self._refused
    self._refused = b is not None and b.refused
    cut, stale = not on or warned or not steering or cuts_sign(alert), dt > STALE_S
    if cut or stale:
      self.clear()
    if cut:
      return
    if b is not None:
      if self._shown is None or self._shown.side != b.side:
        self.clear()   # the other blinker: another sign, not a slide
        self._since = now
      self._shown, self._seen = b, now
      if nudged:
        self._flash_t0, self._alpha = now, 1.0   # never a flash half faded
    step = 0.0 if stale else max(0.0, dt) / FADE_S
    if b is not None or self._stays(sm, started_frame):
      self._alpha = min(1.0, self._alpha + step)
    else:
      self._alpha = max(0.0, self._alpha - step)
      if self._alpha <= 0.0:
        self.clear()

  def _stays(self, sm, started_frame: int) -> bool:
    """Up without a block this frame (module docstring, NO FLICKER)."""
    if self._shown is None:
      return False
    if sm['modelV2'].meta.laneChangeState in (LaneChangeState.laneChangeStarting, LaneChangeState.laneChangeFinishing):
      return False
    side = waiting_side(sm, started_frame)
    if side is not None:   # allowed on this side, or the driver asks for the other one
      return side == self._shown.side and self._t - self._seen < GAP_S
    return self._t - self._since < MIN_S or self._t - self._flash_t0 < 2 * FLASH_S * FLASHES

  @property
  def alpha(self) -> float:
    return self._alpha

  @property
  def lit(self) -> bool:
    return flash_lit(self._t - self._flash_t0)

  def side(self) -> str | None:
    """The side the sign is up on this frame, also while it fades, or None."""
    return self._shown.side if self._shown is not None and self._alpha > 0.0 else None

  def edge(self, i: int) -> float:
    """How far the sign says 'edge' about road edge i (0 left, 1 right): 0..1."""
    return self._alpha if self._shown is not None and self._shown.word == EDGE and self._shown.side == (LEFT, RIGHT)[i] else 0.0

  def draw_in_panel(self, rect: rl.Rectangle, joined: bool = False) -> None:
    """LEFT: over upstream's wheel, just drawn at the bottom of rect (the road view's left_rect). joined: beside the map, the
    new speed limit's patch stands on this one (hud_bar.py), and the two are one."""
    if self.side() != LEFT:
      return
    black = rl.Color(0, 0, 0, round(255 * min(1.0, 2 * self._alpha)))
    bottom = rect.y + rect.height
    if rect.width > SIDE_PANEL_WIDTH:
      x, y = rect.x + (rect.width - SIDE_PANEL_WIDTH) / 2, rect.y + WHEEL_TOP
      up = 2 * PATCH_R if joined else 0
      hd._rr(x, y - up, SIDE_PANEL_WIDTH, bottom - y + up + PATCH_R, PATCH_R, black)
      if self._alpha >= 0.5:   # (black now: until then what was there shows through, and the ball is on its way out)
        hd.occupied.add(x, y, x + SIDE_PANEL_WIDTH, bottom)
    else:
      rl.draw_rectangle_rec(rl.Rectangle(rect.x, rect.y + WHEEL_TOP, rect.width, rect.height - WHEEL_TOP), black)
    self._draw(rect.x + rect.width / 2, bottom - PANEL_ARROW_Y, bottom - PANEL_WORD_Y)

  def draw_tab(self, rect: rl.Rectangle) -> None:
    """RIGHT: in the bottom right corner of rect, the road view's picture."""
    if self.side() != RIGHT:
      return
    x, y = rect.x + rect.width - TAB_W, rect.y + rect.height - TAB_H
    # (past the picture's edges, which clip it: only the corner toward the road is round)
    hd._rr(x, y, TAB_W + TAB_R, TAB_H + TAB_R, TAB_R, rl.Color(0, 0, 0, round(255 * min(1.0, 2 * self._alpha))))
    self._draw(x + TAB_W / 2 - 1, y + TAB_ARROW_Y, y + TAB_WORD_Y)
    self.tab = (x, y, x + TAB_W, y + TAB_H)
    if self._alpha >= 0.5:   # (as in draw_in_panel)
      hd.occupied.add(*self.tab)

  def _draw(self, cx: float, arrow_y: float, word_y: float) -> None:
    b, k = self._shown, 2 * self._alpha - 1
    if b is not None and k > 0.0:
      draw_sign(cx, arrow_y, word_y, b.side, b.word, k, self.lit)


def draw_sign(cx: float, arrow_y: float, word_y: float, side: str, word: str, k: float = 1.0, lit: bool = False) -> None:
  """The arrow and what it runs into, their middle at (cx, arrow_y), and the word, on black. k, 0..1, fades all of it: on
  black a darker color is the fade, and overlaps never show."""
  def col(c: tuple) -> rl.Color:
    return rl.Color(*(round(v * k) for v in c), 255)

  m = -1 if side == LEFT else 1
  w, h = (WALL_W, WALL_H) if word == EDGE else (CAR_W, CAR_H)
  tail = cx - m * (ARROW_W + GAP + w) / 2
  tip, base = tail + m * ARROW_W, tail + m * (ARROW_W - HEAD)
  arrow = col(WHITE if lit else GREY)
  x0, x1 = sorted((tail, base + m * 2))   # into the head by 2 px: no seam
  hd._rr(x0, arrow_y - SHAFT / 2, x1 - x0, SHAFT, 3, arrow)
  hd._tri(rl.Vector2(tip, arrow_y), rl.Vector2(base, arrow_y - ARROW_H / 2), rl.Vector2(base, arrow_y + ARROW_H / 2), arrow)

  thing = col(ORANGE if lit else WHITE)
  x, y = tip + m * (GAP + w / 2) - w / 2, arrow_y - h / 2
  hd._rr(x, y, w, h, w / 2 if word == EDGE else 6, thing)
  if word == CAR:   # from above: its windscreen and rear window
    hd._rr(x + 3, y + 9, w - 6, 7, 2, col(BLACK))
    hd._rr(x + 3, y + h - 10, w - 6, 5, 2, col(BLACK))
  hd.text_line(word, WORD_SIZE, cx, word_y, col(WHITE))
