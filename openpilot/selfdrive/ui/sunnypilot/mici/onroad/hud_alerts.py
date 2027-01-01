"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): how the comma 4 draws existing alerts. The alerts themselves (text, priority, sound, when they fire) are
untouched: this is drawing only, called from one marked line in mici/onroad/alert_renderer.py and one in
augmented_road_view.py, and with the settings off those lines fall through to the stock drawing.

1. THE TWO TAKE-CONTROL PROMPTS (HudStoppedBanner; the owner, 2026-12-26). On this Honda every stop raises 'TAKE CONTROL /
   Resume Driving Manually' (manualRestart: userPrompt, mid, silent, low priority), drawn over the whole screen for the
   whole stop - 66 s of one 6-minute drive. With the setting on nothing is drawn over the road for it, from its first
   frame to its last, also when the car ahead moves off: upstream's own orange wheel says it (small_prompt: whatever
   openpilot's status, since nothing else does).
   'Take control / turn exceeds limit' (steerSaturated) is a small orange banner top left, with larger words than the
   notices below, and the orange wheel - or the orange wheel alone: hud_model.STEER_LIMIT_ALERT, one word.

2. COMPACT ALERTS (HudCompactLimitPrompts, HudCompactDisengage, HudCompactTurn; which alerts: hud_model.compact_kind).
   'Auto adjusting to speed limit', 'Set speed changed' and 'Auto adjusting to last speed limit' draw nothing over the
   road: the stock MAX number shows the new set speed (augmented_road_view lets it, frees_top_icons). 'Cruise off',
   'lane centering off' and 'turning left / right' are banners in the alert's color. The MAX number goes at once when a
   banner comes (banner_up). Sounds are untouched: soundd plays them from selfdriveState. The confidence ball stays up
   beside an alert that is drawn small or as nothing (covers_road).

   'Press + (or -) to confirm speed limit' draws nothing over the road either (2026-12-27; before, a card in the MAX
   number's place): the black side panel asks, in a box with the number and the key (hud_bar.py). It is still raised, for
   its sound and the logs. On a car whose own cruise control has the speed it asks for a set speed instead of a key
   ('Speed Limit Assist: set to 130 km/h to engage'), which no box shows: a banner. With the setting off it is sunnypilot's
   own full-screen alert.
"""
import math

import raylib_nb as rl

from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_draw as hd
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import (compact_kind, compact_text, COMPACT_NONE,
                                                                     COMPACT_STANDSTILL_KIND, COMPACT_STEER_KIND)
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import frees_top_icons as _frees_top_icons
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_settings import hud_settings
from openpilot.selfdrive.ui.ui_state import ui_state

BANNER_X = 8
BANNER_Y = 6
BANNER_MAX_W = 300     # a banner is never wider than this: well short of the confidence ball's strip


def started_frame() -> int:
  """The SubMaster frame this drive started on, which the HUD's freshness rules take (hud_model.received / fresh).
  sync1207: ui_state keeps it private since commaai #39385 (the public name is gone - reading it raises), for its own
  received_since_started(); the HUD keeps its own rule (received at or after the start), so it reads it here."""
  return ui_state._started_frame


class BallStrip:
  """The confidence ball's strip: what the top left keeps clear of. left: its left edge in screen px, this frame's
  (before_alerts); the road's right edge while navigation has the ball hidden."""
  def __init__(self):
    self.left = math.inf

  def set(self, rect: rl.Rectangle, w: float):
    self.left = rect.x + rect.width - w


ball_strip = BallStrip()


class FrameAlert:
  """This frame's (alert, animating_out), as AlertRenderer.will_render() gives it, looked up ONCE a frame for every
  FORK(HUD) question: the lane-block sign's, the wheel's, the MAX number's and the camera's. They all see the answer as
  it was BEFORE the alert renderer drew this frame (before_alerts; its render clears
  its previous alert once the fade has ended): one decision, never two that disagree on the frame an alert finishes
  fading. A new frame is a new gui_app frame or SubMaster frame, a new selfdriveState message, or
  clear() - which HudRendererSP calls once it has drawn, the last to ask (a sim that advances neither frame counter)."""
  def __init__(self):
    self.clear()

  def clear(self):
    self._key: tuple | None = None
    self._ss = None
    self._value: tuple = (None, False)

  def get(self, ar) -> tuple:
    if ar is None:
      return None, False
    from openpilot.system.ui.lib.application import gui_app
    ss = ui_state.sm['selfdriveState']
    key = (id(ar), gui_app.frame, ui_state.sm.frame)
    if key != self._key or ss is not self._ss:
      self._key, self._ss, self._value = key, ss, ar.will_render()
    return self._value


frame_alert = FrameAlert()


def before_alerts(ar, rect: rl.Rectangle, strip_w: float) -> None:
  """augmented_road_view, just before the alert renderer draws: this frame's alert, looked up while it still is what that
  will draw (FrameAlert), and where the confidence ball's strip is (strip_w wide, 0: none) in the camera rect."""
  frame_alert.get(ar)
  ball_strip.set(rect, strip_w)


def frees_top_icons(alert) -> bool:
  """augmented_road_view: the alert up draws nothing (compact), so the stock MAX number may show the set speed."""
  return alert is not None and _frees_top_icons(alert, hud_settings.get())


def covers_road(alert, settings=None) -> bool:
  """alert, up or still fading out this frame, is drawn in the stock full-screen form (draw_compact returns False): its
  words may be anywhere on the road view. What gives way to it asks here: close follow's mark and the confidence ball
  (augmented_road_view; upstream hides the ball for every alert, and every setting off is that)."""
  settings = hud_settings.get() if settings is None else settings
  return alert is not None and compact_kind(alert, settings) == COMPACT_NONE


def small_prompt(alert, settings=None) -> bool:
  """alert is one of the two take-control prompts, drawn small: the orange wheel is all, or half, of what says it."""
  settings = hud_settings.get() if settings is None else settings
  return alert is not None and compact_kind(alert, settings) in (COMPACT_STANDSTILL_KIND, COMPACT_STEER_KIND)


def banner_up(alert, settings=None) -> bool:
  """alert is drawn as a banner top left this frame (not as nothing)."""
  s = hud_settings.get() if settings is None else settings
  return alert is not None and compact_kind(alert, s) != COMPACT_NONE and not _frees_top_icons(alert, s)


def draw_compact(ar, alert) -> bool:
  """Called by AlertRenderer._render with the alert it is about to draw. Draws it compact and returns True, or returns
  False and the stock full-screen drawing runs."""
  s = hud_settings.get()
  kind = compact_kind(alert, s)
  if kind == COMPACT_NONE:
    return False
  if _frees_top_icons(alert, s):
    return True   # nothing over the road
  from openpilot.selfdrive.ui.mici.onroad.alert_renderer import ALERT_COLORS, AlertStatus
  color = ALERT_COLORS.get(alert.status, ALERT_COLORS[AlertStatus.normal])
  x, y, alpha = ar._rect.x + BANNER_X, ar._rect.y + BANNER_Y, ar._alpha_filter.x
  line1, line2 = compact_text(alert)
  w, h = hd.compact_banner(x, y, line1, line2, color, alpha=alpha, max_w=BANNER_MAX_W, big=kind == COMPACT_STEER_KIND)
  hd.occupied.add(x, y, x + w, y + h)
  return True
