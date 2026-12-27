"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the black side panel, left of the camera picture (72 px wide): the driver's face at the top, the steering wheel
at the bottom, both upstream's, and between them upstream's LongIndicator - the car ahead and the distance bars under it,
which HudDistanceBars hides (2026-12-27: the owner's dash shows them more clearly), or, on a car whose own cruise control
has the pedals, a speed dial, which stays: no dash argument applies to it.

With the bars hidden the middle of the panel is empty and black (free_area): the new speed limit and the curve go there
(hud_bar.py).
"""
import raylib_nb as rl

from openpilot.selfdrive.ui.mici.onroad import SIDE_PANEL_WIDTH
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import hud_settings
from openpilot.selfdrive.ui.ui_state import ui_state

FACE_BOTTOM = 66    # px from the panel's top: the face (with its awareness ring) ends above this ...
WHEEL_TOP = 174     # ... and the wheel starts below this


def bars_shown() -> bool:
  """mici long_indicator.py: draw the car and its distance bars."""
  return ui_state.has_longitudinal_control and hud_settings.get().distance_bars


def middle(panel: rl.Rectangle) -> rl.Rectangle:
  """The panel's middle, in screen px: between the face and the wheel. panel is the road view's left_rect
  (_render_left_panel); navigation's column, wider than the panel, has it centered."""
  return rl.Rectangle(panel.x + (panel.width - SIDE_PANEL_WIDTH) / 2, panel.y + FACE_BOTTOM, SIDE_PANEL_WIDTH,
                      WHEEL_TOP - FACE_BOTTOM)


def free_area(panel: rl.Rectangle) -> rl.Rectangle | None:
  """middle() while it is empty, or None while upstream's bars or speed dial are in it; draw after _render_left_panel has
  run. While navigation has the panel's place the same column lies over the camera picture: not black, and the caller's to
  decide."""
  return None if not ui_state.has_longitudinal_control or bars_shown() else middle(panel)
