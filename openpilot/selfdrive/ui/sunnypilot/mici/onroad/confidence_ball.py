"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import raylib_nb as rl

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.ui.onroad.augmented_road_view import BORDER_COLORS
from openpilot.selfdrive.ui.ui_state import ui_state, UIStatus


class ConfidenceBallSP:
  _rect: rl.Rectangle                   # FORK(HUD): these three are mici's ConfidenceBall's own (hud_box reads them)
  _alpha_filter: FirstOrderFilter
  _confidence_filter: FirstOrderFilter

  MADS_DOT_COLORS = {s: BORDER_COLORS[s] for s in (UIStatus.LAT_ONLY, UIStatus.LONG_ONLY)}

  @staticmethod
  def get_animate_status_probs():
    if ui_state.status == UIStatus.LAT_ONLY:
      return ui_state.sm['modelV2'].meta.disengagePredictions.steerOverrideProbs

    # UIStatus.LONG_ONLY
    return ui_state.sm['modelV2'].meta.disengagePredictions.brakeDisengageProbs

  @property
  def hud_box(self) -> tuple | None:
    """FORK(HUD): (x0, y0, x1, y1) of the ball as last drawn, None while it is hidden: no radar dot goes under it, nor
    close follow's mark. As mici's ConfidenceBall._render places it (its radius and margin are literals there)."""
    if self._alpha_filter.x < 1e-2:
      return None
    r, margin = 16, 10
    x = self._rect.x + self._rect.width - margin - r
    y = self._rect.y + (1 - self._confidence_filter.x) * (self._rect.height - 2 * (r + margin)) + r + margin
    return x - r, y - r, x + r, y + r
