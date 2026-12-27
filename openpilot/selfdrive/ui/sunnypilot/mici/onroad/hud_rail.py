"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4's right rail - top right on the camera picture, in the 72 px strip the confidence ball rides in.
One item:

    CURVE          a curve arrow (left or right) and openpilot's target speed for it ('35 km/h'), while smart cruise
                   control is slowing for a curve or about to.

The rules are hud_model.RailState; this file draws. (Until 2026-12-27 the planned stop's distance was the other item:
upstream's own white bar on the road, mici model_renderer.py, shows where the driving model would stop.)

FORK(CLOSE-FOLLOW) release13: the strip's FOOT has close follow's mark - two cars, one close behind the other - while close
follow is live and raising the plan (hud_model.CloseFollowCue, HudCloseFollow); it starts fading out on the frame close
follow drops out or openpilot disengages. It fades like the curve and never moves it or the ball; when low confidence
brings the ball that far down the mark is away until the ball has gone up again.

The approved style-B rail (2026-10-03 mockups): a 48 px glyph from y 6, ~18 px figures under it. While the item shows,
the stock confidence ball - same size, math and colors - rides only the strip below it: its center is held at or
below BALL_FLOOR, so it moves down only when it would otherwise reach the item. The ball eases down out of the way first,
over FADE_S (a 90 px jump in one frame read like a sudden drop in confidence), and the item fades in after it; the item
fades out first and the ball eases back after it. So the two never lie on each other (2026-12-26; before, both at once).
With both settings (HudCurve, HudCloseFollow) off nothing is drawn and the ball is not touched: the stock screen.

Drawn straight on the picture since 2026-12-26 (upstream's black side panel is on the left again), so every glyph and
figure has a soft dark edge, upstream's text shadow with a tighter one under it (hud_draw.stamp): white on a white sky
reads. The road view does not draw the rail under an alert that covers the road, nor beside a lane-change tile in this
corner: hide().
"""
import math

import raylib_nb as rl

from openpilot.selfdrive.ui.mici.onroad import SIDE_PANEL_WIDTH
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_draw as hd
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_alerts import started_frame
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import CloseFollowCue, RailFrame, RailState, RAIL_NONE
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import HudSettings, hud_settings
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.widgets import Widget

# layout, device pixels from the strip's top-left corner (the right SIDE_PANEL_WIDTH = 72 px of the road view)
GLYPH = 48
TOP = 6
FIG_CAP = 18            # the figures' ink height
FIG_GAP = 4
FIG_MAX_W = 56
ITEM_W = 58             # the item's box: the figures at their widest, a pixel to spare each side ...
ITEM_H = GLYPH + FIG_GAP + FIG_CAP + 6   # ... and room under them for a 'p' (mph)
ITEM_BOTTOM = TOP + GLYPH + FIG_GAP + FIG_CAP   # 76
BALL_R = 16             # the stock ball's radius (mici/onroad/confidence_ball.py: status_dot_radius, since sync1207)
BALL_GAP = 14           # clear space between the item and the ball's top; > 5 px, so the ball's drop shadow (its widest
                        # disc 6 px larger and 2 px lower) never reaches the item either
BALL_FLOOR = ITEM_BOTTOM + BALL_GAP + BALL_R    # 106: the ball's center is never above this while an item shows
FADE_S = 0.15           # the ball eases down over this, then the item fades in over it; the reverse going (the UI's clock)
# FORK(CLOSE-FOLLOW): the mark at the strip's foot
CUE_W = 34              # px: the two-car mark's width (0.9 x as tall)
CUE_BOTTOM = 8          # px above the strip's bottom edge
CUE_LEVEL = 0.85        # drawn a little under full strength: a quiet mark, not an alert
CUE_BALL_NEAR = 16      # px between the ball's bottom and the mark's top: closer, and the mark fades out ...
CUE_BALL_CLEAR = 28     # ... to come back once the ball is this far up again ...
CUE_BALL_CUT = 4        # ... and closer than this it is gone on the frame (the ball's place is the last frame's)


def ease(p: float) -> float:
  """Smoothstep: 0 and 1 at the ends, gentle at both."""
  p = max(0.0, min(1.0, p))
  return p * p * (3.0 - 2.0 * p)


class HudRail(Widget):
  def __init__(self, confidence_ball=None):
    super().__init__()
    self._ball = confidence_ball
    self._state = RailState()
    self._presence = 0.0          # 0 = nothing (the stock strip) .. 0.5 = the ball down .. 1 = the item drawn in full
    self._last = RailFrame()      # the item last shown: what a fade-out draws
    self._t: float | None = None
    self._dt = 0.0
    self.settings: HudSettings = hud_settings.settings
    self.frame = RailFrame()
    self._cue = CloseFollowCue()  # FORK(CLOSE-FOLLOW)
    self._cue_presence = 0.0
    self._cue_ball_near = False
    self.cue_on = False
    self.cue_rect: tuple | None = None   # where the mark was drawn this frame (tests)

  def hide(self, ball_hidden: bool):
    """The road view, on a frame it does not render the rail. What was shown is gone at once and fades in again later. The
    ball goes back to where upstream has it - once it is hidden too, or it would jump while it fades out with the item's
    place still empty: until then it stays."""
    self._t = rl.get_time()
    self._presence = self._cue_presence = 0.0
    self.cue_rect = None
    if self._ball is not None and not ball_hidden:
      self._ball.hud_floor_y = -math.inf

  def _update_state(self):
    now = rl.get_time()
    self._dt = 0.0 if self._t is None else min(max(now - self._t, 0.0), 0.1)  # a stalled frame does not skip the fade
    self._t = now
    self.settings = hud_settings.get()
    self.frame = self._state.update(ui_state.sm, self.settings, started_frame=started_frame(), now=now,
                                    is_metric=ui_state.is_metric)
    # FORK(CLOSE-FOLLOW)
    self.cue_on = self._cue.update(ui_state.sm, self.settings, started_frame=started_frame(), now=now)

  def _step_presence(self, shown: bool) -> tuple[float, float]:
    """One frame of the fade; returns how far down the ball is held and the item's strength, eased, 0..1 each. The first
    half is the ball's, the second the item's: the item is drawn only while the ball is all the way down."""
    step = self._dt / (2 * FADE_S)
    self._presence = min(1.0, self._presence + step) if shown else max(0.0, self._presence - step)
    return ease(2 * self._presence), ease(2 * self._presence - 1)

  def _ball_floor(self, rect: rl.Rectangle, k: float):
    """Hold the ball under the item: its floor eases from the strip's top down to BALL_FLOOR before the item fades in, and
    back after it has faded out. At 0 the floor is the strip's top, which the ball (center >= its radius) never goes
    above: the stock position, exactly."""
    if self._ball is not None:
      self._ball.hud_floor_y = rect.y + BALL_FLOOR * k

  def _render_cue(self, rect: rl.Rectangle):
    """FORK(CLOSE-FOLLOW): close follow's mark at the strip's foot, faded in and out over FADE_S; away while the ball is
    down there."""
    cx = rect.x + rect.width - SIDE_PANEL_WIDTH / 2 - 1
    bottom = rect.y + rect.height - CUE_BOTTOM
    h = math.ceil(0.9 * CUE_W)
    ball = self._ball.hud_box if self._ball is not None else None   # as drawn on the frame before; None = not drawn
    gap = math.inf if ball is None else bottom - h - ball[3]
    self._cue_ball_near = gap < (CUE_BALL_CLEAR if self._cue_ball_near else CUE_BALL_NEAR)
    step = self._dt / FADE_S
    shown = self.cue_on and not self._cue_ball_near
    self._cue_presence = min(1.0, self._cue_presence + step) if shown else max(0.0, self._cue_presence - step)
    if gap < CUE_BALL_CUT:
      self._cue_presence = 0.0
    k = ease(self._cue_presence)
    self.cue_rect = None
    if k <= 0.0:
      return
    mark = hd.stamp(("close follow",), CUE_W, h, lambda: hd.close_follow_glyph(CUE_W / 2, h, CUE_W, hd.WHITE))
    hd.draw_stamp(mark, cx - CUE_W / 2, bottom - h, hd.WHITE, CUE_LEVEL * k)
    self.cue_rect = (cx - CUE_W / 2, bottom - h, cx + CUE_W / 2, bottom)
    hd.occupied.add(*self.cue_rect)

  def _render(self, rect: rl.Rectangle):
    self._render_cue(rect)  # FORK(CLOSE-FOLLOW): the strip's foot
    f = self.frame
    if f.kind != RAIL_NONE:
      self._last = f
    ball_k, k = self._step_presence(f.kind != RAIL_NONE)
    self._ball_floor(rect, ball_k)
    f = self._last
    if k <= 0.0 or f.kind == RAIL_NONE:
      return
    x, y = rect.x + rect.width - SIDE_PANEL_WIDTH / 2 - 1 - ITEM_W / 2, rect.y + TOP
    hd.draw_stamp(item_stamp(f), x, y, hd.WHITE, k)
    hd.occupied.add(x, y, x + ITEM_W, y + ITEM_H)


def item_stamp(f: RailFrame) -> hd.Stamp:
  """The item f - its glyph and its figures under it - as one stamp, ITEM_W x ITEM_H."""
  def draw():
    hd.curve_glyph(ITEM_W / 2, 0, GLYPH, f.curve_left)
    hd.rail_figure(f.num, f.unit, ITEM_W / 2, GLYPH + FIG_GAP + FIG_CAP / 2, FIG_CAP, FIG_MAX_W, hd.WHITE)
  # (measured here, not inside stamp(): a glyph's first measure uses the same corner of the screen)
  hd.rail_figure_size(f.num, f.unit, FIG_CAP, FIG_MAX_W)
  return hd.stamp((f.kind, f.curve_left, f.num, f.unit), ITEM_W, ITEM_H, draw)
