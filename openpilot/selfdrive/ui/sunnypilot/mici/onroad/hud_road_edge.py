"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): which road edges the comma 4 draws, and how (the owner, 2027-01-01; HudLaneBlock, whose OFF is upstream's
drawing). mici model_renderer.py asks for each edge's color on every frame it draws them.

Upstream draws both edges all the time, white, and green where the lane line on that side is hardly seen and the edge
stands in for it. On four drives (19 minutes of steering, older driving models) a white one was up 77 % of the time and
told the driver nothing. With the setting on:
  * no white edge in normal driving;
  * the green one stays. It comes up as the lane line next to it fades (probability 0.5 to 0.25; upstream switches at 0.25)
    and both its ways are soft, for the model's numbers jump: on those drives it comes up 2 times a minute instead of 7,
    and never in one step;
  * while the sign on the left panel or in the right corner says 'edge' (hud_lane_block.py), the edge on that side is white,
    and orange in step with the sign's two flashes. It fades with the sign. This goes by the sign of the frame before, as
    the road is drawn first.
"""
import math

import numpy as np
import raylib_nb as rl

from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import LaneBlockSign, ORANGE, WHITE
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import hud_settings
from openpilot.sunnypilot.selfdrive.controls.lib.relc import EDGE_PROB
from openpilot.system.ui.lib.application import gui_app

LINE_GONE, LINE_FADES = 0.25, 0.5   # the lane line's probability: the edge at full strength, and where it starts to come up
IN_S, OUT_S = 0.2, 0.5              # first-order
REFUSED = 0.78                      # the white line's strength


class RoadEdgeLines:
  def __init__(self):
    self.sign: LaneBlockSign | None = None   # the road view sets it
    self._green = [0.0, 0.0]                 # strength, left and right

  def color(self, renderer, i: int, stock: rl.Color) -> rl.Color:
    """Road edge i's color this frame (0 left, 1 right); stock: upstream's. renderer: mici's ModelRenderer."""
    if not hud_settings.get().lane_block:
      return stock
    seen = float(np.clip(1.0 - renderer._road_edge_stds[i], 0.0, 1.0))
    line = float(renderer._lane_line_probs[i + 1])
    # NaN, a number the model could not give: upstream's 'line < 0.25' is false for it, so the edge stands in for no line; an
    # edge without one is not seen. It must not get into _green either: that is a filter, and it would stay there for good
    line = 1.0 if math.isnan(line) else line
    seen = 0.0 if math.isnan(seen) else seen
    target = min(seen, 0.7) * float(np.clip((LINE_FADES - line) / (LINE_FADES - LINE_GONE), 0.0, 1.0))
    dt, rc = 1 / gui_app.target_fps, IN_S if target > self._green[i] else OUT_S
    self._green[i] += dt / (rc + dt) * (target - self._green[i])

    said = self.sign.edge(i) if self.sign is not None else 0.0
    green = renderer._get_ll_color(1.0, True, i == 0)   # (orange while the car steers hard, as the lane line it stands for)
    g = self._green[i] * renderer._visible * (1.0 - said)
    # full where RELC saw the edge; less once it does not any more, while the sign is on its way out
    w = said * REFUSED * renderer._visible * min(1.0, seen / EDGE_PROB)
    if g + w < 1 / 255:
      return rl.BLANK
    refused = ORANGE if said > 0.0 and self.sign is not None and self.sign.lit else WHITE
    rgb = (round((g * a + w * b) / (g + w)) for a, b in zip((green.r, green.g, green.b), refused, strict=True))
    return rl.Color(*rgb, round(255 * (g + w)))
