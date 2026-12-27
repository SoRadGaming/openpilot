"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): drawing primitives for the comma 4 HUD (536x240; sizes are device pixels).

Ported from the approved mockups (2026-10-03 to 2026-12-27), which were drawn with these same raylib calls or measured
in pixels. What they need that the stock widgets do not do:
  * text placed by its INK box, not its line box, so a number sits in the middle of its box whatever the font's ascent;
  * condensed digits - each glyph squeezed horizontally to ~0.8 - where a number must fit a width.
Nominal font sizes go through gui_app's FONT_SCALE like every other text in this UI.

sync1207: upstream's UI is drawn on the CPU (raylib_nb). Its Font has no glyph tables, so the ink boxes come from each
glyph drawn once at the font's own size (_measure), and a squeezed run is raylib's own text drawing under a horizontal
scale.
"""
import itertools
import math
from collections.abc import Callable
from functools import lru_cache
from typing import NamedTuple

import numpy as np
import raylib_nb as rl

from openpilot.system.ui.lib.application import gui_app, FontWeight, FONT_SCALE

AU_RED = rl.Color(204, 31, 46, 255)   # the red of an Australian speed sign
WHITE = rl.Color(255, 255, 255, 255)


def a(c: rl.Color, alpha: float) -> rl.Color:
  return rl.Color(c.r, c.g, c.b, int(max(0, min(255, c.a * alpha))))


# ------------------------------------------------------------------------------------------- text by ink box
class Clip:
  """The scissor in force while the HUD draws: augmented_road_view sets it to the camera rect it clips to, and back to
  None when it ends the clip. A glyph measured mid-frame (_measure) is drawn with a scissor of its own, and this one is
  put back after - raylib keeps no stack of them (upstream's mici HudRenderer._text_shadow takes the same rect)."""
  rect: rl.Rectangle | None = None

  def restore(self) -> None:
    if self.rect is None:
      rl.end_scissor_mode()
    else:
      r = self.rect
      rl.begin_scissor_mode(int(r.x), int(r.y), int(r.width), int(r.height))


clip = Clip()


class Occupied:
  """Where the HUD draws, (x0, y0, x1, y1) in screen px: the radar dots, drawn under it, keep off it (radar_dots.py). The
  dots come first in a frame, so they go by the frame before: whoever draws add()s, and the road view turn()s once a
  frame."""
  def __init__(self):
    self._now: list[tuple] = []

  def add(self, x0: float, y0: float, x1: float, y1: float) -> None:
    self._now.append((x0, y0, x1, y1))

  def turn(self) -> list[tuple]:
    """The last frame's places; a new frame starts."""
    last, self._now = self._now, []
    return last


occupied = Occupied()

# (font, character) -> (advance, ink x, ink y, ink width, ink height) at the font's own size (baseSize), from the pen
# position and the top of the line box; ink width 0: no ink (a space)
_glyphs: dict[tuple[FontWeight, str], tuple[float, float, float, float, float]] = {}
_MEASURE_PAD = 25    # px round each glyph as it is measured, at the font's own size: more than any glyph's overhang


def _draw_text(font: rl.Font, txt: str, pos: rl.Vector2, px: float, col: rl.Color):
  """raylib's own DrawTextEx at px: no FONT_SCALE (the callers apply it) and no fallback font - the font the ink boxes
  were measured in."""
  vars(rl).get("_orig_draw_text_ex", rl.draw_text_ex)(font, txt, pos, px, 0, col)


def _measure(w: FontWeight, chars: list[str]) -> None:
  """Each glyph of chars, drawn white at the font's own size in a row of cells along the screen's top edge, which is
  then put back as it was; its ink box is where it lit pixels. raylib's text drawing is linear in the size, so a glyph's
  box at any size is this one scaled (_ink), exactly as the glyph tables placed it."""
  f = gui_app.font(w)
  base, pad = f.baseSize, _MEASURE_PAD
  rl.cpu.target_raylib()
  screen = rl.cpu.screen()
  k = screen.shape[1] / gui_app.width
  rh = min(gui_app.height, base + 2 * pad)
  top = (rh - base) // 2
  todo = list(chars)
  while todo:
    cells: list[tuple[str, int, float]] = []
    x = 0
    while todo:
      adv = float(rl.measure_text_ex(f, todo[0], base, 0).x)  # noqa: TID251  # the font's own advance, unscaled
      cw = min(math.ceil(adv) + 2 * pad, gui_app.width)
      if cells and x + cw > gui_app.width:
        break
      cells.append((todo.pop(0), x, adv))
      x += cw
    region = screen[screen.shape[0] - math.ceil(rh * k):, :math.ceil(x * k)]
    saved = region.copy()
    region[:] = 0
    rl.begin_scissor_mode(0, 0, x, rh)
    for ch, cx, _ in cells:
      _draw_text(f, ch, rl.Vector2(cx + pad, top), base, rl.WHITE)
    rl.cpu.target_raylib()
    lit = region[::-1, :, 0] > 0   # rows from the top
    ends = [c[1] for c in cells[1:]] + [x]
    for (ch, cx, adv), end in zip(cells, ends, strict=True):
      ys, xs = np.nonzero(lit[:, math.floor(cx * k):math.ceil(end * k)])
      if len(xs) == 0:
        _glyphs[(w, ch)] = (adv, 0.0, 0.0, 0.0, 0.0)
        continue
      x0, x1 = (math.floor(cx * k) + int(xs.min())) / k - cx - pad, (math.floor(cx * k) + int(xs.max()) + 1) / k - cx - pad
      y0, y1 = int(ys.min()) / k - top, (int(ys.max()) + 1) / k - top
      _glyphs[(w, ch)] = (adv, x0, y0, x1 - x0, y1 - y0)
    region[:] = saved
    clip.restore()


# ---- a glyph with a soft dark edge, for what is drawn straight on the camera picture (close follow's mark)
STAMP_PAD = 14                 # px round a stamp for its shadow
STAMP_EDGE = (1.5, 1.8, 0.8)   # (sigma px, gain, at most): a tight dark edge, which holds a white stroke on a white sky ...
STAMP_SOFT = (4.0, 1.0, 0.75)  # ... and upstream's text shadow round it (mici confidence_ball: SHADOW_SIGMA, SHADOW_ALPHA)
STAMP_OFFSET = 2               # the soft one is this many px down, as upstream's
STAMPS_MAX = 32              # kept


class Stamp(NamedTuple):
  glyph: np.ndarray    # coverage, 0..255, k device px a px
  shadow: np.ndarray   # the shadow's alpha outside the glyph, 0..255, 1x, STAMP_PAD px larger on every side
  w: int
  h: int


_stamps: dict[tuple, Stamp] = {}


def _blur(m: np.ndarray, sigma: float) -> np.ndarray:
  ys, xs = (np.arange(n) for n in m.shape)
  ky, kx = (np.exp(-np.subtract.outer(n, n) ** 2 / (2 * sigma ** 2)) for n in (ys, xs))
  return ky @ m @ kx / (2 * math.pi * sigma ** 2)


def stamp(key: tuple, w: int, h: int, draw: Callable[[], object]) -> Stamp:
  """What draw() draws in white inside (0, 0, w, h), once per key, as coverage and its shadow. It is drawn at the screen's
  top left and read back, and the screen put back as it was, as upstream's _text_shadow does."""
  if key in _stamps:
    return _stamps[key]
  rl.cpu.target_raylib()
  screen = rl.cpu.screen()
  k = screen.shape[1] // gui_app.width
  region = screen[screen.shape[0] - h * k:, :w * k]
  saved = region.copy()
  region[:] = 0
  rl.begin_scissor_mode(0, 0, w, h)
  draw()
  rl.cpu.target_raylib()
  glyph = np.ascontiguousarray(region[::-1, :, 0]).copy()
  region[:] = saved
  clip.restore()
  m = np.pad(glyph.reshape(h, k, w, k).mean(axis=(1, 3)) / 255, STAMP_PAD)
  edge, soft = (most * np.minimum(1.0, gain * _blur(m, sigma)) for sigma, gain, most in (STAMP_EDGE, STAMP_SOFT))
  soft = np.roll(soft, STAMP_OFFSET, axis=0)
  # nothing under the glyph itself, so a glyph fading in or out is never darkened by its own shadow
  dark = (1.0 - (1.0 - edge) * (1.0 - soft)) * (1.0 - m)
  if len(_stamps) >= STAMPS_MAX:
    _stamps.pop(next(iter(_stamps)))
  _stamps[key] = Stamp(glyph, np.ascontiguousarray(np.rint(255 * dark), dtype=np.uint8), w, h)
  return _stamps[key]


def draw_stamp(s: Stamp, x: float, y: float, col: rl.Color, alpha: float) -> None:
  """The stamp with its top left at (x, y), in col, over its shadow; alpha fades both."""
  alpha = max(0.0, min(1.0, alpha))
  x, y = round(x), round(y)
  gh, gw = s.glyph.shape
  sh, sw = s.shadow.shape
  rl.cpu.target_raylib()
  rl.cpu.blit(s.shadow, sw, sh, sw, True, rl.Rectangle(0, 0, sw, sh),
              rl.Rectangle(x - STAMP_PAD, y - STAMP_PAD, sw, sh), rl.Vector2(0, 0), 0.0,
              rl.Color(0, 0, 0, int(255 * alpha)), True)
  rl.cpu.blit(s.glyph, gw, gh, gw, True, rl.Rectangle(0, 0, gw, gh), rl.Rectangle(x, y, s.w, s.h), rl.Vector2(0, 0), 0.0,
              rl.Color(col.r, col.g, col.b, int(col.a * alpha)), True)


@lru_cache(maxsize=512)
def _ink(txt: str, size: float, w: FontWeight) -> tuple[float, float, float, float]:
  f = gui_app.font(w)
  missing = [c for c in dict.fromkeys(txt) if (w, c) not in _glyphs]
  if missing:
    _measure(w, missing)
  scale = size * FONT_SCALE / f.baseSize
  x0 = y0 = math.inf
  x1 = y1 = -math.inf
  pen = 0.0
  for ch in txt:
    adv, gx, gy, gw, gh = _glyphs[(w, ch)]
    if gw > 0:
      x0, x1 = min(x0, pen + gx * scale), max(x1, pen + (gx + gw) * scale)
      y0, y1 = min(y0, gy * scale), max(y1, (gy + gh) * scale)
    pen += adv * scale
  if x0 == math.inf:
    return 0.0, 0.0, 0.0, 0.0
  return x1 - x0, y1 - y0, x0, y0


def ink(txt: str, size: float, sx: float = 1.0, w: FontWeight = FontWeight.BOLD) -> tuple[float, float, float, float]:
  """(ink width after the squeeze, ink height, ink x offset, ink y offset) of txt at a nominal size."""
  iw, ih, ix0, iy0 = _ink(txt, float(size), w)
  return iw * sx, ih, ix0, iy0


def text_ink(txt: str, size: float, x: float, cy: float, color: rl.Color, sx: float = 1.0, w: FontWeight = FontWeight.BOLD,
             anchor: str = "center", shadow: float = 0.0) -> tuple[float, float]:
  """Draw txt with its ink box centered vertically on cy; anchor = center | right | left on x. sx < 1 squeezes the glyphs
  horizontally (condensed digits). shadow > 0 adds a 1.5 px drop shadow at that fraction of the color's alpha.
  Returns (ink width, ink height)."""
  f = gui_app.font(w)
  iw, ih, ix0, iy0 = ink(txt, size, sx, w)
  if anchor == "center":
    left = x - iw / 2
  elif anchor == "right":
    left = x - iw
  else:
    left = x
  x0 = left - ix0 * sx
  y0 = cy - ih / 2 - iy0

  def draw(dx: float, dy: float, col: rl.Color):
    if sx == 1.0:
      _draw_text(f, txt, rl.Vector2(x0 + dx, y0 + dy), size * FONT_SCALE, col)
      return
    # squeezed: the run scaled horizontally round its line box's left edge - each glyph where the glyph tables put it
    rl.rl_push_matrix()
    rl.rl_translatef(x0 + dx, y0 + dy, 0.0)
    rl.rl_scalef(sx, 1.0, 1.0)
    _draw_text(f, txt, rl.Vector2(0, 0), size * FONT_SCALE, col)
    rl.rl_pop_matrix()

  if shadow > 0:
    draw(1.5, 1.5, rl.Color(0, 0, 0, int(shadow * color.a)))
  draw(0, 0, color)
  return iw, ih


def text_line(txt: str, size: float, x: float, cy: float, color: rl.Color, w: FontWeight = FontWeight.SEMI_BOLD) -> None:
  """txt centered on x and placed by its LINE: the middle of a capital letter on cy, so words with and without
  descenders ('press', '180 m') sit on the same baseline."""
  _, cap, _, cap_y0 = ink("H", size, 1.0, w)
  _, ih, _, iy0 = ink(txt, size, 1.0, w)
  text_ink(txt, size, x, cy - cap / 2 - cap_y0 + iy0 + ih / 2, color, w=w)


@lru_cache(maxsize=256)
def fit_digits(txt: str, cap_px: float, max_w: float, sx: float = 0.8, min_sx: float = 0.68,
               w: FontWeight = FontWeight.BOLD) -> tuple[float, float]:
  """(nominal size, squeeze) so txt is cap_px tall in ink and no wider than max_w."""
  size = cap_px / (0.727 * FONT_SCALE)
  _, ih, _, _ = ink(txt, size, 1.0, w)
  if ih > 0:
    size *= cap_px / ih
  iw, _, _, _ = ink(txt, size, 1.0, w)
  s = sx
  if iw * s > max_w:
    s = max(min_sx, max_w / iw)
  if iw * s > max_w:
    size *= max_w / (iw * s)
  return size, s


# ------------------------------------------------------------------------------------------- alerts
BANNER_H = 66
BANNER_LINE_H = 40   # a one-line compact alert
BANNER_BIG_H = 80    # 'take control / turn exceeds limit': a prompt, read at a glance


def _fit(txt: str, size: float, max_w: float, w: FontWeight = FontWeight.BOLD) -> tuple[float, float]:
  """(nominal size, squeeze) so txt is no wider than max_w: squeezed down to 0.8 first, then smaller."""
  iw = ink(txt, size, 1.0, w)[0]
  if iw <= max_w or iw <= 0:
    return size, 1.0
  sx = max(0.8, max_w / iw)
  return (size if iw * sx <= max_w else size * max_w / (iw * sx)), sx


def compact_banner(x: float, y: float, line1: str, line2: str, color: rl.Color, alpha: float = 1.0,
                   max_w: float | None = None, big: bool = False) -> tuple[float, float]:
  """A compact alert, in a rounded box of the alert's color: line1 in ~16 px caps and, when there is one, line2 under it in
  ~15 px. One line is BANNER_LINE_H tall, two BANNER_H. big (two lines): ~24 and ~18 px, BANNER_BIG_H tall. Wider than
  max_w: the text is squeezed, then shrunk. Returns (w, h)."""
  pad = 14
  size1, size2 = (34, 27) if big else (24, 22)
  s1, sx1 = _fit(line1, size1, (max_w or 1e9) - 2 * pad)
  w1 = ink(line1, s1, sx1)[0]
  w2 = 0.0
  if line2:
    s2, sx2 = _fit(line2, size2, (max_w or 1e9) - 2 * pad, FontWeight.MEDIUM)
    w2 = ink(line2, s2, sx2, FontWeight.MEDIUM)[0]
  w, h = max(w1, w2) + 2 * pad, (BANNER_LINE_H if not line2 else BANNER_BIG_H if big else BANNER_H)
  rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.3, 10, rl.Color(color.r, color.g, color.b, int(238 * alpha)))
  text_ink(line1, s1, x + pad, y + (h / 2 if not line2 else 26 if big else 21), a(WHITE, alpha), sx=sx1, anchor="left")
  if line2:
    text_ink(line2, s2, x + pad, y + (57 if big else 47), rl.Color(255, 255, 255, int(235 * alpha)), sx=sx2, w=FontWeight.MEDIUM,
             anchor="left")
  return w, h


def _solid_rrect(x: float, y: float, w: float, h: float, r: float, thick: float, col: rl.Color):
  rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), min(1.0, 2 * r / min(w, h)), 12, thick, col)


def _rr(x: float, y: float, w: float, h: float, r: float, col: rl.Color):
  """A filled rounded rectangle with a corner RADIUS of r px (raylib's own argument is a fraction of the short side)."""
  if w > 0 and h > 0:
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), min(1.0, 2 * r / min(w, h)), 12, col)


# ------------------------------------------------------------------------------------------- strokes, the curve
# Round-capped strokes are a line plus a disc at each end and joint, so they are drawn opaque: a glyph fades by its color
# (on black), or as a stamp() (on the camera picture).
UNIT_GAP, UNIT_GAP_MIN = 4.0, 1.5   # the figures to their unit: a small gap, less where the width given has no room for it


def _tri(p0: rl.Vector2, p1: rl.Vector2, p2: rl.Vector2, col: rl.Color):
  """A filled triangle in either winding (raylib culls the one it does not want)."""
  if (p1.x - p0.x) * (p2.y - p0.y) - (p1.y - p0.y) * (p2.x - p0.x) > 0:
    p1, p2 = p2, p1
  rl.draw_triangle_fan([p0, p1, p2], 3, col)   # sync1207: raylib_nb has no DrawTriangle; a fan of one is the same


def _stroke(points: list[rl.Vector2], w: float, col: rl.Color):
  """A polyline w px wide with round caps and round joins."""
  for p0, p1 in itertools.pairwise(points):
    rl.draw_line_ex(p0, p1, w, col)
  for p in points:
    rl.draw_circle_v(p, w / 2, col)


def curve_glyph(cx: float, top: float, size: float, left: bool, col: rl.Color = WHITE):
  """A curve arrow (the AU curve-sign shape) bending left or right, in a size x size box."""
  k = size / 100.0
  m = -1.0 if left else 1.0

  def p(x: float, y: float) -> rl.Vector2:
    return rl.Vector2(cx + m * (x - 50) * k, top + y * k)
  # M 32 95 V 58 Q 32 30 60 30 H 64, 15 wide
  bend = [p((1 - t) ** 2 * 32 + 2 * (1 - t) * t * 32 + t ** 2 * 60, (1 - t) ** 2 * 58 + 2 * (1 - t) * t * 30 + t ** 2 * 30)
          for t in (i / 10 for i in range(11))]
  _stroke([p(32, 95)] + bend + [p(64, 30)], 15 * k, col)
  # the head: a triangle with a 7-wide round-joined outline
  head = [p(59, 9), p(88, 30), p(59, 51)]
  _tri(head[0], head[1], head[2], col)
  _stroke(head + [head[0]], 7 * k, col)


def speed_figure_size(num: str, unit: str, cap: float, max_w: float) -> tuple[float, float, float, float, float, float, float]:
  """(the figures' size and squeeze, the unit's size and squeeze, the figures' width, the gap, the total width) of speed_figure."""
  size, sx = fit_digits(num, round(cap, 2), round(max_w, 2), sx=0.9, min_sx=0.72)
  nw = ink(num, size, sx)[0]
  usize, usx = size * 0.66, 0.95
  uw = ink(unit, usize, usx, FontWeight.SEMI_BOLD)[0]
  unit_baseline(usize, FontWeight.SEMI_BOLD)   # (so every glyph speed_figure needs has been measured)
  gap = min(UNIT_GAP, max(UNIT_GAP_MIN, max_w - nw - uw))
  total = nw + gap + uw
  if total > max_w:
    f = max_w / total
    sx, usx, nw, total = sx * f, usx * f, nw * f, max_w
  return size, sx, usize, usx, nw, gap, total


def speed_figure(num: str, unit: str, cx: float, cy: float, cap: float, max_w: float, col: rl.Color) -> float:
  """Condensed bold figures (cap px tall in ink) centered on cx, and their unit ('km/h', 'mph') smaller after them, a
  small gap between ('45 km/h'), on the same baseline. No wider than max_w: the gap goes first, then both are squeezed
  together - the figures never lose height for their unit. Returns the total width."""
  size, sx, usize, usx, nw, gap, total = speed_figure_size(num, unit, cap, max_w)
  nh = ink(num, size, sx)[1]
  _, uh, _, uy0 = ink(unit, usize, usx, FontWeight.SEMI_BOLD)
  x0 = cx - total / 2
  text_ink(num, size, x0, cy, col, sx=sx, anchor="left")
  # the unit's BASELINE on the figures' (their ink bottom: digits have no descenders) - not its ink bottom, which for
  # 'mph' is the p's descender and lifted the whole unit above the digits
  base = cy + nh / 2
  ucy = base - unit_baseline(usize, FontWeight.SEMI_BOLD) + uy0 + uh / 2
  text_ink(unit, usize, x0 + nw + gap, ucy, col, sx=usx, w=FontWeight.SEMI_BOLD, anchor="left")
  return total


def unit_baseline(size: float, w: FontWeight) -> float:
  """Where the baseline is, below the top of the text's line box, at a nominal size: the ink bottom of 'm', which sits
  on it (ink() measures from the line box's top)."""
  _, h, _, y0 = ink("m", size, 1.0, w)
  return y0 + h


# ------------------------------------------------------------------------------------------- FORK(NSW-CAMERAS): camera
CAM_PAD_X = 9.0
CAM_PAD_Y = 8.0
CAM_RADIUS = 12.0
CAM_GLYPH_W, CAM_GLYPH_H = 29.0, 22.0
CAM_GLYPH_GAP = 8.0
CAM_DIST = 28            # '300 m', ~20 px caps
CAM_LABEL = 16           # 'camera (map)', ~12 px caps
CAM_ROW_GAP = 7.0
CAM_FILL = 205           # a black card the road shows through a little; small words need it dark
CAM_AMBER = rl.Color(255, 190, 0, 255)


def camera_glyph(x: float, y: float, w: float, h: float, col: rl.Color, lamp=None):
  """A camera, top left at (x, y): the body, the viewfinder on top, the lens a ring through to the card. lamp: a small
  lamp top right on the body (red: a red-light camera, amber: a school zone)."""
  top = h * 0.24
  rl.draw_rectangle_rounded(rl.Rectangle(x + w * 0.14, y, w * 0.32, top + 4), 0.45, 6, col)
  rl.draw_rectangle_rounded(rl.Rectangle(x, y + top, w, h - top), 0.32, 8, col)
  cx, cy = x + w * 0.5, y + top + (h - top) * 0.5
  r = (h - top) * 0.36
  rl.draw_circle_v(rl.Vector2(cx, cy), r, rl.Color(0, 0, 0, col.a))
  rl.draw_circle_v(rl.Vector2(cx, cy), r * 0.58, col)
  if lamp is not None:
    rl.draw_circle_v(rl.Vector2(x + w * 0.85, y + top + (h - top) * 0.25), 3.4, lamp)


def camera_badge_size(dist_text: str, label: str) -> tuple[float, float]:
  """(w, h) of camera_badge with these words."""
  dw, dh, _, _ = ink(dist_text, CAM_DIST)
  lw, lh, _, _ = ink(label, CAM_LABEL, w=FontWeight.MEDIUM)
  row1 = max(CAM_GLYPH_H, dh)
  return max(CAM_GLYPH_W + CAM_GLYPH_GAP + dw, lw) + 2 * CAM_PAD_X, CAM_PAD_Y + row1 + CAM_ROW_GAP + lh + CAM_PAD_Y


def camera_badge(x: float, y: float, dist_text: str, label: str, kind: int, alpha: float = 1.0) -> tuple[float, float, float, float]:
  """'camera (map)': a camera and how far on the first row, what kind under it, on a see-through black card with its top
  left at (x, y). kind 2 (red light) gives the camera a red lamp, 3 (school zone) an amber one. Returns (x0, y0, x1, y1)."""
  w, h = camera_badge_size(dist_text, label)
  dh = ink(dist_text, CAM_DIST)[1]
  row1 = max(CAM_GLYPH_H, dh)
  lh = ink(label, CAM_LABEL, w=FontWeight.MEDIUM)[1]
  rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 2 * CAM_RADIUS / min(w, h), 10, rl.Color(0, 0, 0, int(CAM_FILL * alpha)))
  gx, gy = x + CAM_PAD_X, y + CAM_PAD_Y + (row1 - CAM_GLYPH_H) / 2
  lamp = AU_RED if kind == 2 else (CAM_AMBER if kind == 3 else None)
  camera_glyph(gx, gy, CAM_GLYPH_W, CAM_GLYPH_H, a(WHITE, alpha), a(lamp, alpha) if lamp is not None else None)
  text_ink(dist_text, CAM_DIST, gx + CAM_GLYPH_W + CAM_GLYPH_GAP, y + CAM_PAD_Y + row1 / 2, a(WHITE, alpha), anchor="left")
  text_ink(label, CAM_LABEL, x + CAM_PAD_X, y + CAM_PAD_Y + row1 + CAM_ROW_GAP + lh / 2, rl.Color(255, 255, 255, int(210 * alpha)),
           w=FontWeight.MEDIUM, anchor="left")
  return x, y, x + w, y + h


# ------------------------------------------------------------------------------------------- FORK(CLOSE-FOLLOW): the mark
def close_follow_glyph(cx: float, bottom: float, w: float, col: rl.Color):
  """Close follow holding the closer gap: two cars seen from behind, the far one smaller, one close behind the other -
  a queue - in a w x 0.9w box whose bottom edge is at `bottom`, centered on cx. Opaque, for a stamp(); the rear
  windows are cut out."""
  k = w / 100.0
  top = bottom - 90 * k

  def car(x0: float, y0: float, cw: float, ch: float):
    """A car from behind in a cw x ch box: the roof and rear window, the body, two wheels under it."""
    roof_w, roof_h = cw * 0.62, ch * 0.36
    rl.draw_rectangle_rounded(rl.Rectangle(cx + x0 + (cw - roof_w) / 2, y0, roof_w, roof_h + ch * 0.1), 0.45, 6, col)
    win_w, win_h = roof_w * 0.66, roof_h * 0.48
    rl.draw_rectangle_rounded(rl.Rectangle(cx + x0 + (cw - win_w) / 2, y0 + roof_h * 0.3, win_w, win_h), 0.4, 6,
                              rl.Color(0, 0, 0, 255))
    body_y, body_h = y0 + roof_h, ch * 0.46
    rl.draw_rectangle_rounded(rl.Rectangle(cx + x0, body_y, cw, body_h), 0.42, 8, col)
    wheel_w, wheel_h = cw * 0.17, ch * 0.18
    for wx in (cw * 0.08, cw - cw * 0.08 - wheel_w):
      rl.draw_rectangle_rounded(rl.Rectangle(cx + x0 + wx, body_y + body_h - 1, wheel_w, wheel_h), 0.3, 4, col)
  # the car ahead, smaller and higher; ours, close behind it
  car(-29 * k, top, 58 * k, 40 * k)
  car(-46 * k, top + 42 * k, 92 * k, 48 * k)
