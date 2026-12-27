"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the middle of the black side panel, between the driver's face and the wheel (72 x 108 px, hud_panel.py): a new
speed limit with the key that takes it, and the curve the car is slowing for (the owner's design, 2026-12-27; before, cards
over the road and a curve above the confidence ball). One thing at a time, the first of these that there is:

    ASK    one press takes a new limit: its number in a white box, under it 'press' and the green key, above it, small and
           grey, 'still 80' - the speed the car is really set to. Steady in the last 50 m before the sign; once the limit
           has begun and has not been taken the number flashes, with the dash.
    HELD   the key was pressed before the sign: the number flashing, 'still 80' above it, a green tick and 'at sign' under it.
    CURVE  a curve arrow, left or right, and openpilot's speed for it.
    AHEAD  a limit further on: the plain number, a small arrow (lower or higher) with the distance and a line that runs
           out: red for a lower limit, white for a higher one. For the last 50 m, where no key is asked for, 'now', no line.

No state of its own: ASK and HELD are what the planner says (longitudinalPlanSP.speedLimit.assist), the number flashes while
its flashSpeed is not 0, CURVE and AHEAD are hud_model's CurveState and ApproachState (with NowDelay: '50 m' stays until the
box is there, never a blink of 'now' in between). A thing goes on the frame it is over - ASK and HELD on the frame the set
speed is the number asked for, whatever the planner's last message still says: an empty panel after a question is the
answer, and the stock MAX number shows a speed that has changed.

HudApproachingLimit shows AHEAD, HudCurve CURVE; ASK and HELD show with HudApproachingLimit or HudCompactLimitPrompts, whose
OFF is the stock screen. A full-screen alert covers the road, not this panel. With upstream's distance bars or speed dial in
the panel, or navigation in its place, it is drawn on a black patch over them while it lasts. Navigation's column is where
the MAX number goes too: a question is drawn instead of it, anything else waits until it has gone.
"""
from dataclasses import dataclass

import raylib_nb as rl

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.ui.mici.onroad.hud_renderer import SET_SPEED_NA
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_draw as hd, hud_panel
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_alerts import started_frame
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import (Approach, ApproachState, CurveFrame, CurveState, KM_TO_MILE,
                                                                     NowDelay, approach_text, arm_flash, flash_speed, fresh,
                                                                     plan_assist)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import HudSettings, hud_settings
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app, FontWeight

ASK, HELD, CURVE, AHEAD = "ask", "held", "curve", "ahead"

# px, x from the panel's left edge, y from its top; text sizes are nominal, words sit on one line by their capitals.
# As large as the panel and the box take: two digits are 32 px high, 2.6 mm on the comma 4's screen (some 13 minutes of arc
# at an arm's length, three digits 9), and keep 2.5 px clear of the box's line. (The picture the owner was shown had 38, 28,
# 15 and 15 here: under the 12 minutes a glance wants.)
CX = 36
STILL_Y, NUM_Y = 79, 114
NUM_SIZE, NUM_SIZE_3 = 44, 32           # the number: two digits, three
STILL_SIZE, DIST_SIZE = 18, 17          # 'still 80'; '180 m', 'now'
WORD_SIZE, SIGN_SIZE = 15, 14           # 'press'; 'at sign'
BOX = (4, 91, 64, 46)                   # x, y, w, h
BOX_R, BOX_LINE = 8, 2.5
KEY = (46, 144, 21, 20)
PRESS_X, PRESS_Y = 24, 154
TICK = ((5, 154), (9.5, 158.5), (17, 148))
TICK_LINE = 3
SIGN_X, SIGN_Y = 45, 153
DIST_Y, ARROW, ARROW_GAP = 147, 4.5, 5  # the row under a coming limit: a small arrow, half this wide, and the distance
LINE = (10, 161, 52, 4)                 # what is left of the way
CURVE_SIZE, CURVE_Y = 50, 80
CURVE_FIG_Y, CURVE_FIG_CAP, CURVE_FIG_W = 149, 17, 62
PATCH_R = 10
FAR_FROM, FAR_STEP = 200, 50             # m: a coming limit's distance goes in these steps from here up

WHITE = (255, 255, 255)
STILL = (178, 178, 178)
TRACK = (75, 75, 75)
GREEN = (40, 230, 90)
RED = (235, 40, 50)


@dataclass(frozen=True)
class BarItem:
  kind: str
  num: str                         # the new limit - ASK, HELD: the set speed it gives - or the curve's speed
  up: bool = False                 # ASK: the key is '+'. AHEAD: a higher limit
  still: str = ""                  # ASK, HELD: the set speed now
  text: str = ""                   # AHEAD: '180 m', or 'now'
  frac: float = 0.0                # AHEAD: what is left of the way, 1..0
  curve: CurveFrame | None = None


def set_speed_text(sm, started: int, is_metric: bool) -> str:
  """The speed the car is set to, as the stock MAX number shows it; '' while openpilot does not hold one."""
  if not (fresh(sm, 'carState', started) and fresh(sm, 'selfdriveState', started) and sm['selfdriveState'].enabled):
    return ""
  kph = float(sm['carState'].vCruiseCluster)
  return str(round(kph if is_metric else kph * KM_TO_MILE)) if 0 < kph < SET_SPEED_NA else ""


def coming_distance(dist: float, is_metric: bool) -> str:
  """'180 m': sunnypilot's own rounding (SpeedLimitRenderer._format_dist), but from 200 m up in steps of 50 m: that one goes
  in steps of 100 there, and says '300 m' at 251 as at 349."""
  from openpilot.selfdrive.ui.sunnypilot.onroad.speed_limit import SpeedLimitRenderer
  if is_metric and FAR_FROM <= dist < 1000:
    return f"{FAR_STEP * int(dist / FAR_STEP + 0.5)} m"
  return SpeedLimitRenderer._format_dist(dist)


def bar_item(sm, s: HudSettings, approach: Approach | None, curve: CurveFrame | None, *, started: int,
             is_metric: bool) -> BarItem | None:
  """The one thing shown this frame (above), or None. Pure."""
  assist = plan_assist(sm, started) if s.approaching_limit or s.compact_limit else None
  still = set_speed_text(sm, started, is_metric)
  if assist is not None and still:
    # (the set speed is carState's, the question the planner's message, and the screen can have the one before the other: once
    # the speed is set there is nothing left to ask or to wait for. Never 'still 60' above a boxed 60)
    if assist.askKey != 0 and assist.askTarget > 0 and str(assist.askTarget) != still:
      return BarItem(ASK, str(assist.askTarget), up=assist.askKey > 0, still=still)
    if assist.armedLimit > 0 and str(assist.armedTarget) != still:
      return BarItem(HELD, str(assist.armedTarget), still=still)
  if curve is not None:
    return BarItem(CURVE, curve.num, curve=curve)
  if approach is None:
    return None
  text = approach_text(coming_distance(approach.dist, is_metric), approach.held)
  return BarItem(AHEAD, str(approach.limit), up=not approach.lower, text=text, frac=0.0 if text == "now" else approach.frac)


class HudBar:
  """One per HUD renderer. The road view calls update() before it draws the HUD, render() after the side panel."""
  def __init__(self):
    self._approach = ApproachState()
    self._now_delay = NowDelay()
    self._curve = CurveState()
    self._alpha = FirstOrderFilter(0.0, 0.1, 1 / gui_app.target_fps)   # into an empty panel, as the MAX number
    self._navigation = False
    self._flash = (0.0, 0.0)   # the speed that flashes (m/s, 0 none) and since when
    self.item: BarItem | None = None
    self.digits = 1.0          # the number's strength: under 1 in a flash's dark part
    self.rect: tuple | None = None   # where the last frame drew (tests)

  def update(self, navigation: bool) -> None:
    sm, s, now, started, metric = ui_state.sm, hud_settings.get(), rl.get_time(), started_frame(), ui_state.is_metric
    self._navigation = navigation
    approach = self._approach.update(sm, s, started_frame=started, now=now, is_metric=metric,
                                     speed_limit_mode_on=ui_state.speed_limit_mode != 0)
    approach = self._now_delay.update(approach, now, metric)
    curve = self._curve.update(sm, s, started_frame=started, now=now, is_metric=metric)
    self.item = bar_item(sm, s, approach, curve, started=started, is_metric=metric)
    speed = flash_speed(plan_assist(sm, started))
    if speed != self._flash[0]:
      self._flash = (speed, now)
    self.digits = arm_flash(now - self._flash[1]) if speed > 0 and self.asks() else 1.0

  def asks(self) -> bool:
    return self.item is not None and self.item.kind in (ASK, HELD)

  def takes_max(self) -> bool:
    """A question in navigation's column, where the stock MAX number would be: 'still 80' says what that would."""
    return self._navigation and self.asks()

  def render(self, panel: rl.Rectangle, top_icons: bool) -> None:
    """panel: the road view's left_rect; top_icons: HudRenderer.drawing_top_icons()."""
    self.rect = None
    if self.item is None or (self._navigation and top_icons):
      self._alpha.x = 0.0
      return
    area = hud_panel.middle(panel)
    if self._navigation or hud_panel.free_area(panel) is None:
      hd._rr(area.x, area.y, area.width, area.height, PATCH_R, rl.BLACK)
    draw_item(self.item, area.x, panel.y, self._alpha.update(1.0), self.digits)
    self.rect = (area.x, area.y, area.x + area.width, area.y + area.height)
    if self._navigation:
      hd.occupied.add(*self.rect)


def draw_item(it: BarItem, x: float, y: float, k: float = 1.0, digits: float = 1.0) -> None:
  """it on black, the panel's top left at (x, y). k, 0..1, fades all of it, digits the number."""
  def col(c: tuple, k: float = k) -> rl.Color:
    return rl.Color(*(round(v * k) for v in c), 255)   # on black a darker color is the fade, and overlaps never show

  def number() -> None:
    size, sx = hd._fit(it.num, NUM_SIZE if len(it.num) < 3 else NUM_SIZE_3, BOX[2] - 8)
    hd.text_ink(it.num, size, x + CX, y + NUM_Y, col(WHITE, k * digits), sx=sx)

  def words(txt: str, cx: float, cy: float, size: float, c: tuple = WHITE) -> None:
    hd.text_line(txt, size, x + cx, y + cy, col(c))

  if it.kind == CURVE and it.curve is not None:
    m = -1 if it.curve.left else 1
    hd.curve_glyph(x + CX - 4 * m, y + CURVE_Y, CURVE_SIZE, it.curve.left, col(WHITE))   # (its head is off its box's middle)
    hd.speed_figure(it.curve.num, it.curve.unit, x + CX, y + CURVE_FIG_Y, CURVE_FIG_CAP, CURVE_FIG_W, col(WHITE))
    return

  number()
  if it.kind == AHEAD:
    w = hd.ink(it.text, DIST_SIZE, w=FontWeight.SEMI_BOLD)[0]
    left = CX - (2 * ARROW + ARROW_GAP + w) / 2
    ax, ay, m = x + left + ARROW, y + DIST_Y, -1 if it.up else 1
    hd._tri(rl.Vector2(ax - ARROW, ay - m * ARROW * .6), rl.Vector2(ax + ARROW, ay - m * ARROW * .6),
            rl.Vector2(ax, ay + m * ARROW * .7), col(WHITE))
    words(it.text, left + 2 * ARROW + ARROW_GAP + w / 2, DIST_Y, DIST_SIZE)
    if it.text == "now":
      return   # nothing is left of the way: no empty line under it
    lx, ly, lw, lh = LINE
    hd._rr(x + lx, y + ly, lw, lh, lh / 2, col(TRACK))
    hd._rr(x + lx, y + ly, lw * min(1.0, it.frac), lh, lh / 2, col(WHITE if it.up else RED))
    return

  words(f"still {it.still}", CX, STILL_Y, STILL_SIZE, STILL)
  if it.kind == ASK:
    bx, by, bw, bh = BOX
    # (raylib draws the line outside the rectangle it is given)
    hd._solid_rrect(x + bx + BOX_LINE / 2, y + by + BOX_LINE / 2, bw - BOX_LINE, bh - BOX_LINE, BOX_R, BOX_LINE, col(WHITE))
    words("press", PRESS_X, PRESS_Y, WORD_SIZE)
    draw_key(x + KEY[0], y + KEY[1], it.up, col(GREEN))
  else:
    hd._stroke([rl.Vector2(x + tx, y + ty) for tx, ty in TICK], TICK_LINE, col(GREEN))
    words("at sign", SIGN_X, SIGN_Y, SIGN_SIZE)


def draw_key(x: float, y: float, plus: bool, col: rl.Color) -> None:
  """The '-' or '+' key, its top left at (x, y)."""
  _, _, w, h = KEY
  hd._rr(x, y, w, h, 5, col)
  arm, thick = 5.5, 1.5
  hd._rr(x + w / 2 - arm, y + h / 2 - thick, 2 * arm, 2 * thick, 1, rl.BLACK)
  if plus:
    hd._rr(x + w / 2 - thick, y + h / 2 - arm, 2 * thick, 2 * arm, 1, rl.BLACK)
