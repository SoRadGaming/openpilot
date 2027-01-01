"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import raylib_nb as rl

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.ui.onroad.augmented_road_view import BORDER_COLORS
from openpilot.selfdrive.ui.ui_state import ui_state, UIStatus

BALL_NEAR, BALL_CLEAR = 4, 24   # FORK(HUD): px between the ball and a tab under it: nearer, it goes; this far, it is back (gives_way)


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

  _made_way = False   # FORK(HUD): gives_way

  def _hud_place(self) -> tuple:
    """FORK(HUD): (x0, y0, x1, y1) of the ball, hidden or not, as mici's ConfidenceBall._render places it (its radius and
    margin are literals there)."""
    r, margin = 16, 10
    x = self._rect.x + self._rect.width - margin - r
    y = self._rect.y + (1 - self._confidence_filter.x) * (self._rect.height - 2 * (r + margin)) + r + margin
    return x - r, y - r, x + r, y + r

  @property
  def hud_box(self) -> tuple | None:
    """FORK(HUD): the ball as last drawn, None while it is hidden: no radar dot goes under it, nor close follow's mark."""
    return None if self._alpha_filter.x < 1e-2 else self._hud_place()

  def gives_way(self, sign) -> bool:
    """FORK(HUD): hidden for the 'no lane change there' sign's tab (hud_lane_block.LaneBlockSign) where the two would meet, low
    in the ball's strip: gone by the time the tab is black, before anything is on it."""
    tab = sign.right_tab   # None: not up
    self._made_way = tab is not None and self._hud_place()[3] > tab[1] - (BALL_CLEAR if self._made_way else BALL_NEAR)
    if self._made_way:
      self._alpha_filter.x = min(self._alpha_filter.x, max(0.0, 1 - 2 * sign.alpha))
    return self._made_way
