"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import dataclasses

import raylib_nb as rl

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.ui.mici.onroad import hud_renderer as stock_hud  # FORK(HUD)
from openpilot.selfdrive.ui.mici.onroad.hud_renderer import HudRenderer, CRUISE_DISABLED_CHAR, KM_TO_MILE
from openpilot.selfdrive.ui.sunnypilot.onroad.blind_spot_indicators import BlindSpotIndicators
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_alerts, hud_draw  # FORK(HUD)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_bar import HudBar  # FORK(HUD)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import CameraState  # FORK(NSW-CAMERAS)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import hud_settings  # FORK(HUD)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import LaneBlockTile  # FORK(HUD)
from openpilot.selfdrive.ui.ui_state import ui_state, UIStatus
from openpilot.system.ui.lib.application import gui_app, FontWeight

# FORK(CLOSE-FOLLOW): the personality popup's 'close follow', smaller than upstream's words (FONT_SIZES.personality, 72):
# at 72 it is 399 px wide and would reach the confidence ball
CLOSE_FOLLOW_SIZE = 64
# FORK(NSW-CAMERAS): 'camera (map)' (_draw_camera, _camera_place), px from the road view's top left: always right of the
# MAX number's place, so neither ever moves for the other
CAMERA_X, CAMERA_Y = 228, 12
CAMERA_INTO_STRIP = 5   # px of the ball's strip it may use: the ball starts 30 px in
CAMERA_MARGIN = 8       # from the picture's right edge, where there is no strip (navigation)
CAMERA_GONE_S = 0.25    # the road view not drawn for this long: its fade is old, not running


class PromptStatus:
  """FORK(HUD): the status upstream's wheel is drawn with under a small take-control prompt (_draw_steering_wheel). Upstream
  colors its warning only as strongly as openpilot is steering (ENGAGED, LAT_ONLY): with lane centering off or the driver
  overriding the wheel stays white, which is no loss there - the prompt covers the screen. Drawn small, the wheel is what
  says it, so whatever is up but steering counts too, as far as the warning has faded in (amount)."""
  def __init__(self, status, amount: float):
    self._status, self._amount = status, amount

  def weight(self, status: UIStatus) -> float:
    w = self._status.weight(status)
    if status == UIStatus.ENGAGED:
      w += self._amount * (self._status.weight(UIStatus.LONG_ONLY) + self._status.weight(UIStatus.OVERRIDE))
    return w

  def color(self, colors: dict) -> rl.Color:
    return self._status.color(colors)


class HudRendererSP(HudRenderer):
  def __init__(self):
    super().__init__()
    self.blind_spot_indicators = BlindSpotIndicators()
    self.alert_renderer = None  # set by the road view: this frame's alert, for drawing_top_icons
    self._wheel_prompt = False  # the wheel's warning is a take-control prompt drawn small (PromptStatus)
    # FORK(HUD): the middle of the black side panel: a new speed limit, the curve (the road view updates and renders it)
    self.bar = HudBar()
    # FORK(HUD): a refused lane change as a tile on the blinker side (hud_lane_block.py)
    self._lane_block = LaneBlockTile()
    # FORK(NSW-CAMERAS): the camera ahead (hud_model.CameraState), right of the MAX number's place
    self._camera = CameraState()
    self._camera_alpha = FirstOrderFilter(0.0, 0.1, 1 / gui_app.target_fps)
    self._camera_t = -1e9
    self._camera_shown = None  # the last camera drawn: what fades out once it has gone
    self.camera_rect: tuple | None = None  # where the camera was drawn this frame (tests)
    self._sp_engaged: bool = False
    # FORK(CLOSE-FOLLOW): sync1207 D10 - selfdriveStateSP.closeFollowOneBar as last seen this drive (None: not yet)
    self._one_bar_seen: bool | None = None
    self._drawn_top_icons: bool | None = None  # FORK(HUD): this frame's drawing_top_icons() once it is drawn (None: not yet)

  def _update_state(self) -> None:
    self._drawn_top_icons = None  # FORK(HUD): a new frame
    super()._update_state()
    self._update_one_bar()  # FORK(CLOSE-FOLLOW)
    self.blind_spot_indicators.update()
    self._lane_block_now()  # FORK(HUD): this frame's tile, before the face and the MAX number's gate ask

    sp_engaged = ui_state.engaged
    if sp_engaged != self._sp_engaged:
      self._chestnut_fade_time = rl.get_time() if sp_engaged else 0
    self._sp_engaged = sp_engaged

  def _render(self, rect: rl.Rectangle) -> None:
    super()._render(rect)
    self._draw_camera(rect)  # FORK(NSW-CAMERAS)
    self._drawn_top_icons = self.drawing_top_icons()  # FORK(HUD): the frame's answer, before the tile's render ends it
    self._lane_block.render(rect)  # FORK(HUD): over the top-left items, which make way for it
    self.blind_spot_indicators.render(rect)
    hud_alerts.frame_alert.clear()  # FORK(HUD): the last to ask this frame

  # FORK(HUD): a left lane-block tile counts as a top icon, as the stock MAX number does
  def drawing_top_icons(self) -> bool:
    # Asked again once the frame is drawn - since sync1207 by the road view, for the left column navigation uses - it is
    # the frame's answer: a second ask would step the lane-block tile again, and the next frame would start from that.
    if self._drawn_top_icons is not None:
      return self._drawn_top_icons
    return super().drawing_top_icons() or self._lane_block_left()

  def _update_one_bar(self) -> None:
    """FORK(CLOSE-FOLLOW): sync1207 D10. Upstream's driving-personality popup opens when the personality changes; the
    Elesys Accord's 2 -> 1 bar step keeps aggressive and turns close follow's 1-bar mode on instead, so a change of
    selfdriveStateSP.closeFollowOneBar (the mode in effect, distance_bars.py) opens it too. Not on the drive's first
    message, as upstream's popup is not."""
    if not ui_state.received_since_started("selfdriveStateSP"):
      self._one_bar_seen = None
      return
    one_bar = bool(ui_state.sm['selfdriveStateSP'].closeFollowOneBar)
    if self._one_bar_seen is not None and one_bar != self._one_bar_seen:
      self._set_speed_changed_time = rl.get_time()
      self._show_personality = True
    self._one_bar_seen = one_bar

  def set_wheel_critical_icon(self, critical: bool) -> None:  # FORK(HUD)
    super().set_wheel_critical_icon(critical)
    if critical:   # (kept while it fades out)
      self._wheel_prompt = hud_alerts.small_prompt(self._frame_alert()[0])

  def _draw_steering_wheel(self, rect: rl.Rectangle) -> None:  # FORK(HUD)
    """Upstream's wheel - orange for a small take-control prompt in LONG_ONLY and OVERRIDE too (PromptStatus)."""
    status = self._status
    if self._wheel_prompt:
      self._status = PromptStatus(status, self._wheel_critical_filter.x)
    try:
      super()._draw_steering_wheel(rect)
    finally:
      self._status = status

  def _draw_set_speed(self, rect: rl.Rectangle) -> None:  # FORK(HUD)
    """Upstream's MAX number, or its driving-personality popup, but gone at once - no fade - under what takes the place: a
    banner, a question in navigation's column (hud_bar.py) and, for the popup alone, whose words are wider than the MAX
    number, a right-hand lane-block tile."""
    popup_cut = self._show_personality and self._lane_block.covers_right()
    if popup_cut or self.bar.takes_max() or hud_alerts.banner_up(self._frame_alert()[0]):
      self._set_speed_alpha_filter.x = self._personality_alpha_filter.x = 0.0
    # FORK(CLOSE-FOLLOW): sync1207 D10 - the popup names bar 1 "close follow" while its 1-bar mode is in effect
    # (the mode implies aggressive); upstream's drawing, only its label - and the size that fits it - swapped for
    # this call
    can_draw, personality, sizes = self._can_draw_top_icons, self._personality, stock_hud.FONT_SIZES
    self._can_draw_top_icons = can_draw and not popup_cut
    if self._one_bar_seen:
      self._personality = "close follow"
      stock_hud.FONT_SIZES = dataclasses.replace(sizes, personality=CLOSE_FOLLOW_SIZE)
    try:
      super()._draw_set_speed(rect)
      self._occupy_max(rect)
    finally:
      self._can_draw_top_icons, self._personality, stock_hud.FONT_SIZES = can_draw, personality, sizes

  def _popup_due(self) -> bool:  # FORK(HUD)
    """Upstream's personality popup is up, or upstream's _draw_set_speed would bring it up now."""
    if not self.is_cruise_set:
      return False
    return self._personality_alpha_filter.x > 1e-2 or \
      (self._show_personality and self._can_draw_top_icons and
       0 < rl.get_time() - self._set_speed_changed_time < stock_hud.SET_SPEED_PERSISTENCE)

  def lane_block_right(self) -> bool:  # FORK(HUD)
    """A lane-block tile has the top right on the frame just drawn: the confidence ball, close follow's mark and the
    camera make way (augmented_road_view asks after render(), so this does not step the tile)."""
    return self._lane_block.covers_right()

  def _occupy_max(self, rect: rl.Rectangle) -> None:  # FORK(HUD)
    """Where the stock MAX number, or the popup in its place, was drawn: no radar dot there."""
    if self._personality_alpha_filter.x > 1e-2:
      sizes = stock_hud.FONT_SIZES
      w = max(hud_draw.ink(self._personality, sizes.personality)[0],
              hud_draw.ink("driving personality", sizes.max_speed, w=FontWeight.SEMI_BOLD)[0])
      hud_draw.occupied.add(rect.x + 17, rect.y + 6, rect.x + 20 + w, rect.y + 88 + sizes.max_speed)
    elif self._set_speed_alpha_filter.x > 1e-2:
      # the number as upstream's _draw_set_speed writes it, its line's top left at (17, -4), 'MAX' under it
      text = CRUISE_DISABLED_CHAR if not self.is_cruise_set else str(round(self.set_speed * (1 if ui_state.is_metric else KM_TO_MILE)))
      w, _, x0, y0 = hud_draw.ink(text, stock_hud.FONT_SIZES.set_speed, w=FontWeight.DISPLAY)
      hud_draw.occupied.add(rect.x + 17 + x0, rect.y - 4 + y0, rect.x + 17 + x0 + w, rect.y + 112 - 3 + stock_hud.FONT_SIZES.max_speed)

  # FORK(HUD): the lane-block tile (hud_lane_block.py)
  def _lane_block_now(self) -> LaneBlockTile:
    """This frame's tile, decided once a frame - by whoever asks first: the face, the MAX number's gate or the render."""
    alert, out = self._frame_alert() if self.alert_renderer is not None else (None, False)
    self._lane_block.update(ui_state.sm, hud_settings.get().lane_block, alert, rl.get_time(), hud_alerts.started_frame(), out)
    return self._lane_block

  def _lane_block_left(self) -> bool:  # FORK(HUD)
    """A left tile has the top left: the stock MAX number makes way, and in navigation's column all else that is there."""
    return self._lane_block_now().covers_left()

  def set_can_draw_top_icons(self, can_draw_top_icons: bool):  # FORK(HUD)
    self._drawn_top_icons = None  # the road view sets this before the HUD draws: a new frame
    super().set_can_draw_top_icons(can_draw_top_icons and not self._lane_block_left() and not self.bar.takes_max())

  def _frame_alert(self) -> tuple:  # FORK(HUD)
    """This frame's (alert, animating_out), looked up once a frame (hud_alerts.FrameAlert)."""
    return hud_alerts.frame_alert.get(self.alert_renderer)

  def _draw_camera(self, rect: rl.Rectangle) -> None:  # FORK(NSW-CAMERAS)
    """'camera (map)' before a camera on the road ahead (hud_model.CameraState), where there is room for it
    (_camera_place). Fades in and out (0.1 s); goes at once while an alert has the screen - any alert but those that draw
    nothing - and is never drawn over one, nor over the personality popup or a lane-block tile in the top right. Not a top
    icon: the driver-monitoring face is never in its way."""
    self.camera_rect = None
    cam = self._camera.update(ui_state.sm, hud_settings.get(), started_frame=hud_alerts.started_frame(), now=rl.get_time())
    now = rl.get_time()
    alert = self._frame_alert()[0] if self.alert_renderer is not None else None
    blocked = (alert is not None and not hud_alerts.frees_top_icons(alert)) or self._popup_due() or self._lane_block.covers_right()
    from openpilot.selfdrive.ui.sunnypilot.onroad.speed_limit import SpeedLimitRenderer
    ahead = cam if cam is not None else self._camera_shown
    text, place = "", None
    if ahead is not None and not blocked:
      text = SpeedLimitRenderer._format_dist(ahead.dist)
      place = self._camera_place(rect, *hud_draw.camera_badge_size(text, ahead.label))
      blocked = place is None
    if blocked or now - self._camera_t > CAMERA_GONE_S:
      self._camera_alpha.x = 0.0   # (or the road view was not drawn for a while: no tail)
    self._camera_t = now
    self._camera_alpha.update(1.0 if cam is not None and not blocked else 0.0)
    if cam is not None:
      self._camera_shown = cam
    shown, alpha = self._camera_shown, self._camera_alpha.x
    if shown is None or place is None or alpha < 1e-2:
      if alpha < 1e-2:
        self._camera_shown = None
      return
    self.camera_rect = hud_draw.camera_badge(*place, text, shown.label, shown.kind, alpha)
    hud_draw.occupied.add(*self.camera_rect)

  def _camera_place(self, rect: rl.Rectangle, w: float, h: float) -> tuple[float, float] | None:  # FORK(NSW-CAMERAS)
    """The top left for a w x h camera: at the top, right of the MAX number's place and short of the ball's strip. Under
    navigation the picture is too narrow for both: it goes against the right edge, and waits while the MAX number, or a
    lane-block tile, is up."""
    x = min(rect.x + CAMERA_X, hud_alerts.ball_strip.left + CAMERA_INTO_STRIP - w, rect.x + rect.width - CAMERA_MARGIN - w)
    if x < rect.x + CAMERA_X and self.drawing_top_icons():
      return None
    return x, rect.y + CAMERA_Y
