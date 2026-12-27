"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(CLOSE-FOLLOW) release13: close follow's mark - two cars, one close behind the other - at the foot of the strip the
confidence ball rides in, bottom right on the camera picture, while close follow is live and raising the plan
(hud_model.CloseFollowCue, HudCloseFollow). It starts fading out on the frame close follow drops out or openpilot
disengages, and is away while low confidence has the ball down there. The ball itself is upstream's, untouched.
Drawn straight on the picture, so it has a soft dark edge (hud_draw.stamp).
"""
import math

import raylib_nb as rl

from openpilot.selfdrive.ui.mici.onroad import SIDE_PANEL_WIDTH
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_draw as hd
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_alerts import started_frame
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import CloseFollowCue
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import hud_settings
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.widgets import Widget

MARK_W = 34             # px: the two-car mark's width (0.9 x as tall)
MARK_BOTTOM = 8         # px above the strip's bottom edge
MARK_LEVEL = 0.85       # drawn a little under full strength: a quiet mark, not an alert
BALL_NEAR = 16          # px between the ball's bottom and the mark's top: closer, and the mark fades out ...
BALL_CLEAR = 28         # ... to come back once the ball is this far up again ...
BALL_CUT = 4            # ... and closer than this it is gone on the frame (the ball's place is the last frame's)
FADE_S = 0.15           # in and out


def ease(p: float) -> float:
  """Smoothstep: 0 and 1 at the ends, gentle at both."""
  p = max(0.0, min(1.0, p))
  return p * p * (3.0 - 2.0 * p)


class CloseFollowMark(Widget):
  def __init__(self, confidence_ball=None):
    super().__init__()
    self._ball = confidence_ball
    self._cue = CloseFollowCue()
    self._presence = 0.0
    self._ball_near = False
    self._t: float | None = None
    self._dt = 0.0
    self.on = False
    self.rect_drawn: tuple | None = None   # where the mark was drawn this frame (tests)

  def hide(self) -> None:
    """The road view, on a frame it does not render the mark: gone at once, and it fades in again later."""
    self._t = rl.get_time()
    self._presence = 0.0
    self.rect_drawn = None

  def _update_state(self) -> None:
    now = rl.get_time()
    self._dt = 0.0 if self._t is None else min(max(now - self._t, 0.0), 0.1)  # a stalled frame does not skip the fade
    self._t = now
    self.on = self._cue.update(ui_state.sm, hud_settings.get(), started_frame=started_frame(), now=now)

  def _render(self, rect: rl.Rectangle) -> None:
    cx = rect.x + rect.width - SIDE_PANEL_WIDTH / 2 - 1
    bottom = rect.y + rect.height - MARK_BOTTOM
    h = math.ceil(0.9 * MARK_W)
    ball = self._ball.hud_box if self._ball is not None else None   # as drawn on the frame before; None = not drawn
    gap = math.inf if ball is None else bottom - h - ball[3]
    self._ball_near = gap < (BALL_CLEAR if self._ball_near else BALL_NEAR)
    step = self._dt / FADE_S
    shown = self.on and not self._ball_near
    self._presence = min(1.0, self._presence + step) if shown else max(0.0, self._presence - step)
    if gap < BALL_CUT:
      self._presence = 0.0
    k = ease(self._presence)
    self.rect_drawn = None
    if k <= 0.0:
      return
    mark = hd.stamp(("close follow",), MARK_W, h, lambda: hd.close_follow_glyph(MARK_W / 2, h, MARK_W, hd.WHITE))
    hd.draw_stamp(mark, cx - MARK_W / 2, bottom - h, hd.WHITE, MARK_LEVEL * k)
    self.rect_drawn = (cx - MARK_W / 2, bottom - h, cx + MARK_W / 2, bottom)
    hd.occupied.add(*self.rect_drawn)
