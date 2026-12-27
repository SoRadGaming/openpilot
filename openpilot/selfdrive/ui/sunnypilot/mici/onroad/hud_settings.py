"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4 HUD's settings - one param per piece, set from sunnylink (Visuals > HUD).

READ AT MOST ONCE A SECOND, from the render thread: twelve small param reads a second, never one per frame.

EVERY PIECE OF THE HUD DEFAULTS TO ON (FIELDS; params_keys.h). Every one off and the distance bars on (below) give the
stock comma 4 screen - but for one fix behind no key: the 'changing lanes' arrow takes its side from the model (mici
alert_renderer.py, 2026-10-12). A key that cannot be read at all - a build whose params library predates it - reads as
the stock screen has it, so a half-installed update draws that rather than half a HUD.

One key is not a toggle: HudLimitStyle (2026-10-12, the owner's 'd1 and d3, allow a toggle') picks how the coming limit
and the confirm are drawn in MAX's place - STYLE_SPLIT, the split card (D3, the default), or STYLE_STOCK_PLUS (D1). It
changes the drawing only (hud_draw.split_card / stock_plus_card), never what is shown or when, so it may change while
driving. Unreadable, or a value this build does not know: the split card.

Two toggles default OFF, and so are not in FIELDS:
  HudRadarDots (push13, 2026-10-24) - the radar's tracks as dots on the road view, a diagnostic (radar_dots.py). Off it
  draws nothing and opens no socket.
  HudDistanceBars (2026-12-27) - upstream's own car and distance bars in the black side panel (mici long_indicator.py),
  which the owner's dash shows more clearly. Off hides them, on is upstream's drawing: the one key whose OFF is not
  stock, so it is the one that reads as on when it cannot be read.

Round 5 (2026-10-09, the owner's option A) took the live speed, the speed-limit sign and its zone styling, and the next
lower limit off the screen, with their settings. The coming limit is announced in the stock MAX number's place instead
(HudApproachingLimit, hud_model.ApproachState). 2026-12-27: the stop timer and the planned stop's distance went the same
way: openpilot 1.0 draws where the driving model would stop as a white bar on the road. (The figure also said whether
openpilot was braking for it, white, or not, grey; the bar does not.) No setting is about that bar, nor about our two
corrections to it (mici model_renderer.py): they stay with every setting here off. A value the device still has for a
removed key is read by nothing, and the manager deletes it at its next start (Params::clearAll drops what is not in
params_keys.h).

FORK(NSW-CAMERAS) push13: HudCameraAlerts - 'camera (map)' right of that place, before a fixed speed, red-light or
school-zone camera on the road ahead (hud_model.CameraState). Display only; no chime (a chime needs a selfdrived event,
which this batch may not add to cereal).

FORK(CLOSE-FOLLOW) release13: HudCloseFollow - a small two-car mark at the foot of the ball's strip while close follow is
live and raising the plan, so following closer (hud_model.CloseFollowCue, customReserved15); the curve keeps the
strip's top, and the mark is away while the confidence ball is down there.

2026-12-26: HudStoppedBanner kept its key and changed what it draws - the two take-control prompts small (hud_model.py):
stopped, the orange wheel and nothing over the road; the steering limit, a small orange banner and the wheel.
"""
import math
import time
from collections.abc import Callable
from dataclasses import dataclass

REFRESH_S = 1.0

PARAM_STOPPED_BANNER = "HudStoppedBanner"   # the two take-control prompts small: stopped, only the orange wheel
PARAM_CURVE = "HudCurve"                    # above the confidence ball: slowing for a curve, and openpilot's target speed for it
PARAM_COMPACT_LIMIT = "HudCompactLimitPrompts"  # the speed-limit prompts small: the box in MAX's place, or nothing
PARAM_COMPACT_DISENGAGE = "HudCompactDisengage"  # 'cruise off' / 'lane centering off' as a banner
PARAM_COMPACT_TURN = "HudCompactTurn"       # 'turning left / right' as a banner
PARAM_APPROACHING_LIMIT = "HudApproachingLimit"  # the coming limit (lower or higher) in MAX's place, before it changes
# a refused lane change as a tile on the blinker side, silent until a nudge is refused (hud_lane_block.py); selfdrived
# reads it too, to drop the two block alerts and chime on the refused nudge (lane_block_alert.py)
PARAM_LANE_BLOCK = "HudLaneBlock"
PARAM_LIMIT_STYLE = "HudLimitStyle"         # INT: how the coming limit and the confirm are drawn there (STYLES)
PARAM_RADAR_DOTS = "HudRadarDots"           # every radar track as a dot on the road (radar_dots.py); defaults OFF
PARAM_DISTANCE_BARS = "HudDistanceBars"     # upstream's car and distance bars in the side panel; defaults OFF: hidden
PARAM_CAMERA = "HudCameraAlerts"            # FORK(NSW-CAMERAS): 'camera (map)' before a camera on the road ahead
PARAM_CLOSE_FOLLOW = "HudCloseFollow"       # FORK(CLOSE-FOLLOW): bottom right, under the ball - close follow following closer

STYLE_SPLIT, STYLE_STOCK_PLUS = 0, 1        # D3 'split card' (the default), D1 'stock-plus'
STYLES = (STYLE_SPLIT, STYLE_STOCK_PLUS)

# every piece of the HUD (all BOOL) and the HudSettings field it switches: the one list
FIELDS = {PARAM_STOPPED_BANNER: "stopped_banner", PARAM_CURVE: "curve", PARAM_COMPACT_LIMIT: "compact_limit",
          PARAM_COMPACT_DISENGAGE: "compact_disengage", PARAM_COMPACT_TURN: "compact_turn",
          PARAM_APPROACHING_LIMIT: "approaching_limit", PARAM_LANE_BLOCK: "lane_block",
          PARAM_CAMERA: "camera",  # FORK(NSW-CAMERAS)
          PARAM_CLOSE_FOLLOW: "close_follow"}  # FORK(CLOSE-FOLLOW)
ALL_PARAMS = tuple(FIELDS)   # the toggles that default on
KEYS = ALL_PARAMS + (PARAM_LIMIT_STYLE, PARAM_RADAR_DOTS, PARAM_DISTANCE_BARS)   # every HUD key


@dataclass(frozen=True)
class HudSettings:
  stopped_banner: bool = False
  curve: bool = False
  compact_limit: bool = False
  compact_disengage: bool = False
  compact_turn: bool = False
  approaching_limit: bool = False
  lane_block: bool = False
  camera: bool = False  # FORK(NSW-CAMERAS)
  close_follow: bool = False  # FORK(CLOSE-FOLLOW)
  limit_style: int = STYLE_SPLIT
  radar_dots: bool = False
  distance_bars: bool = True   # stock shows them


ALL_OFF = HudSettings()   # the stock screen
ALL_ON = HudSettings(**dict.fromkeys(FIELDS.values(), True), distance_bars=False)   # as installed


def read_settings(params) -> HudSettings:
  """The settings as the params say now. return_default: a key nobody has written yet is its params_keys.h default
  (on; the radar dots and the distance bars off), as the manager would have written it at start. unreadable: what a key
  this build's params library does not know reads as - the stock screen."""
  def flag(key: str, unreadable: bool = False) -> bool:
    try:
      return bool(params.get(key, return_default=True))
    except Exception:
      return unreadable

  def style() -> int:
    try:
      v = int(params.get(PARAM_LIMIT_STYLE, return_default=True))
    except Exception:
      return STYLE_SPLIT
    return v if v in STYLES else STYLE_SPLIT

  return HudSettings(**{field: flag(key) for key, field in FIELDS.items()}, limit_style=style(),
                     radar_dots=flag(PARAM_RADAR_DOTS), distance_bars=flag(PARAM_DISTANCE_BARS, unreadable=True))


class HudSettingsReader:
  """Re-reads the params at most every REFRESH_S seconds; get() between reads returns the last answer."""
  def __init__(self, params_fn: Callable | None = None, clock: Callable[[], float] = time.monotonic):
    self._params_fn = params_fn
    self._clock = clock
    self._next = -math.inf
    self.settings = ALL_OFF
    self.reads = 0

  def _params(self):
    if self._params_fn is not None:
      return self._params_fn()
    from openpilot.selfdrive.ui.ui_state import ui_state
    return ui_state.params

  def get(self, force: bool = False) -> HudSettings:
    now = self._clock()
    if force or now >= self._next:
      self._next = now + REFRESH_S
      self.settings = read_settings(self._params())
      self.reads += 1
    return self.settings


# one reader for the alert renderer, the HUD renderer and the rest: all read the same answer in a frame
hud_settings = HudSettingsReader()
