"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): drawing primitives for the comma 4 HUD (536x240; sizes are device pixels).

Ported from the approved mockups (2026-10-03, round 5 2026-10-09, the MAX card styles D1 and D3 2026-10-12), which
were drawn with these same raylib calls over the real onroad view. What they need that the stock widgets do not do:
  * text placed by its INK box, not its line box: the digits of a 60 px sign sit in its center, and a 35 px number lines
    up with the sign beside it whatever the font's ascent;
  * condensed digits - each glyph squeezed horizontally to ~0.8 - so "110" reaches ~24 px tall inside a 60 px sign, as
    on an Australian sign.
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

from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_model import CARD_APPROACH, CARD_PENDING, CARD_DONE, MaxCard, prompt_parts,   confirm_lower
from openpilot.system.ui.lib.application import gui_app, FontWeight, FONT_SCALE
from openpilot.system.ui.lib.multilang import tr

# Australian R4-1 speed sign: white face, red annulus, black legend
AU_RED = rl.Color(204, 31, 46, 255)
AU_WHITE = rl.Color(255, 255, 255, 255)
AU_BLACK = rl.Color(12, 12, 12, 255)
# the green of sunnypilot's own img_minus_arrow_down.png / img_plus_arrow_up.png (median of the opaque pixels)
KEY_GREEN = rl.Color(42, 255, 96, 255)
WHITE = rl.Color(255, 255, 255, 255)
# sunnypilot's speed-limit offset badge (speed_limit.py _render_vienna): black disc, its DARK_GREY rim, white digits
OFFSET_FACE = rl.Color(0, 0, 0, 255)
OFFSET_RIM = rl.Color(77, 77, 77, 255)


def a(c: rl.Color, alpha: float) -> rl.Color:
  return rl.Color(c.r, c.g, c.b, int(max(0, min(255, c.a * alpha))))


def fmt_mmss(seconds: float) -> str:
  s = max(0, int(seconds))
  if s >= 3600:
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"
  return f"{s // 60}:{s % 60:02d}"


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


# ---- a glyph with a soft dark edge, for the things drawn straight on the camera picture (the right rail, the stop timer)
STAMP_PAD = 14                 # px round a stamp for its shadow
STAMP_EDGE = (1.5, 1.8, 0.8)   # (sigma px, gain, at most): a tight dark edge, which holds a white stroke on a white sky ...
STAMP_SOFT = (4.0, 1.0, 0.75)  # ... and upstream's text shadow round it (mici confidence_ball: SHADOW_SIGMA, SHADOW_ALPHA)
STAMP_OFFSET = 2               # the soft one is this many px down, as upstream's
STAMPS_MAX = 128             # kept: a stop's distance alone runs through ~60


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


# ------------------------------------------------------------------------------------------- shading
def soft_disc(cx: float, cy: float, r: float, alpha: float = 0.45):
  rl.draw_circle_gradient(rl.Vector2(cx, cy), r, rl.Color(0, 0, 0, int(255 * max(0.0, min(1.0, alpha)))), rl.BLANK)


# ------------------------------------------------------------------------------------------- signs
def sign(cx: float, cy: float, d: float, value: int, alpha: float = 1.0, dashed: bool = False, shadow: bool = True,
         ring_frac: float = 0.18):
  """AU R4-1 roundel (white face, red annulus, black legend). dashed = a limit not yet confirmed (the confirm banner's
  pending sign)."""
  r = d / 2
  if shadow:
    soft_disc(cx, cy, r * 1.4, 0.45 * alpha)
  c = rl.Vector2(cx, cy)
  rl.draw_circle_v(c, r, a(AU_WHITE, alpha))
  ring_in = r * (1 - ring_frac)
  if dashed:
    for k in range(12):
      s = k * 30 + 4
      rl.draw_ring(c, ring_in, r, s, s + 19, 8, a(AU_RED, alpha))
  else:
    rl.draw_ring(c, ring_in, r, 0, 360, 64, a(AU_RED, alpha))
  txt = str(int(value))
  cap = d * (0.40 if len(txt) >= 3 else 0.44)
  size, sx = fit_digits(txt, round(cap, 2), round(ring_in * 2 * 0.86, 2))
  text_ink(txt, size, cx, cy, a(AU_BLACK, alpha), sx=sx)


def stopwatch_glyph(right_x: float, cy: float, size: float = 28) -> float:
  """Filled white stopwatch, for a stamp(): a disc with its hand cut out, the crown on top. size = overall height. Returns
  its width."""
  r = size * 0.40
  cx = right_x - r
  ccy = cy + size * 0.08
  col, cut = WHITE, rl.Color(0, 0, 0, 255)
  rl.draw_circle_v(rl.Vector2(cx, ccy), r, col)
  rl.draw_rectangle_rounded(rl.Rectangle(cx - size * 0.13, ccy - r - size * 0.17, size * 0.26, size * 0.13), 0.5, 6, col)
  rl.draw_line_ex(rl.Vector2(cx, ccy), rl.Vector2(cx, ccy - r * 0.62), 2.4, cut)
  rl.draw_line_ex(rl.Vector2(cx, ccy), rl.Vector2(cx + r * 0.45, ccy + r * 0.2), 2.4, cut)
  return 2 * r


def stop_time(right_x: float, cy: float, txt: str, size: float, watch: float, gap: float, alpha: float = 1.0) -> float:
  """The stop time: a stopwatch (watch px tall) and ~35 px white digits, gap px apart, on one soft dark edge (stamp),
  right-aligned at right_x. Returns its left edge."""
  tw, th, _, _ = ink(txt, size)
  w, h = math.ceil(tw + gap + 0.8 * watch) + 1, math.ceil(max(th, watch * 1.1)) + 2

  def draw():
    text_ink(txt, size, w, h / 2, WHITE, anchor="right")
    stopwatch_glyph(w - tw - gap, h / 2, watch)
  draw_stamp(stamp(("stop time", txt, size, watch, gap), w, h, draw), right_x - w, cy - h / 2, WHITE, alpha)
  return right_x - w


# ------------------------------------------------------------------------------------------- alerts
BANNER_H = 66
BANNER_LINE_H = 40   # a one-line compact alert
BANNER_BIG_H = 80    # 'take control / turn exceeds limit': a prompt, read at a glance
CONFIRM_H = 46       # the compact confirm, with room for the pending sign
CONFIRM_SIGN_D = 36  # the pending sign it carries
KEY_W, KEY_H = 22, 10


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


def key_glyph(x: float, cy: float, lower: bool, alpha: float = 1.0):
  """The green '-' (or '+') of sunnypilot's confirm arrow, KEY_W wide, its left edge at x."""
  col = a(KEY_GREEN, alpha)
  rl.draw_rectangle_rounded(rl.Rectangle(x, cy - KEY_H / 2, KEY_W, KEY_H), 0.5, 6, col)
  if not lower:
    rl.draw_rectangle_rounded(rl.Rectangle(x + KEY_W / 2 - KEY_H / 2, cy - KEY_W / 2, KEY_H, KEY_W), 0.5, 6, col)


def confirm_banner(x: float, y: float, text: str, lower: bool | None, color: rl.Color, alpha: float = 1.0,
                   key_alpha: float = 1.0, value: int = 0, offset: int = 0, max_w: float | None = None) -> tuple[float, float]:
  """The speed-limit confirm as a compact banner: 'press + to set 55', the green key (blinking as the arrow does;
  none while the direction is not known) and, with value > 0, the pending limit as a dashed sign with its offset badge.
  Returns (w, h)."""
  pad, gap = 14, 12
  h = CONFIRM_H if value > 0 else BANNER_LINE_H
  extra = (gap + KEY_W if lower is not None else 0) + (gap + CONFIRM_SIGN_D if value > 0 else 0)
  size, sx = _fit(text, 24, (max_w or 1e9) - 2 * pad - extra)
  tw = ink(text, size, sx)[0]
  w = pad + tw + extra + pad
  cy = y + h / 2
  rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.3, 10, rl.Color(color.r, color.g, color.b, int(238 * alpha)))
  text_ink(text, size, x + pad, cy, a(WHITE, alpha), sx=sx, anchor="left")
  cx = x + pad + tw
  if lower is not None:
    key_glyph(cx + gap, cy, lower, key_alpha)
    cx += gap + KEY_W
  if value > 0:
    scx = cx + gap + CONFIRM_SIGN_D / 2
    sign(scx, cy, CONFIRM_SIGN_D, value, alpha=alpha, dashed=True, shadow=False)
    if offset:
      r = CONFIRM_SIGN_D / 2
      offset_badge(scx + r * 0.60, cy - r * 0.80, CONFIRM_SIGN_D * 0.2, offset, alpha=alpha)
  return w, h


def dashed_rrect(x: float, y: float, w: float, h: float, r: float, thick: float, dash: float, gap: float, col: rl.Color,
                 phase: float | None = None):
  """A rounded rectangle's outline in round-capped dashes, walked clockwise from the top edge's left end.

  phase (px along the outline, clockwise) animates it: the dashes are drawn that far on, so a phase growing with time
  marches them round the box. With a phase, dash and gap are stretched a little so a whole number of them fits the
  outline - no seam where the walk starts, so the march has no short dash blinking there. None: the plain dashes, as
  before the phase existed."""
  r = max(0.0, min(r, w / 2, h / 2))
  path = [(rl.Vector2(x + r, y), rl.Vector2(x + w - r, y))]
  corners = ((x + w - r, y + r, -90.0), (x + w - r, y + h - r, 0.0), (x + r, y + h - r, 90.0), (x + r, y + r, 180.0))
  edges = ((rl.Vector2(x + w, y + r), rl.Vector2(x + w, y + h - r)), (rl.Vector2(x + w - r, y + h), rl.Vector2(x + r, y + h)),
           (rl.Vector2(x, y + h - r), rl.Vector2(x, y + r)), None)
  for (cx, cy, a0), edge in zip(corners, edges, strict=True):
    arc = [rl.Vector2(cx + r * math.cos(math.radians(a0 + 90 * k / 8)), cy + r * math.sin(math.radians(a0 + 90 * k / 8)))
           for k in range(9)]
    path += list(itertools.pairwise(arc))
    if edge is not None:
      path.append(edge)
  on, left = True, dash
  if phase is not None:
    per = sum(math.hypot(p1.x - p0.x, p1.y - p0.y) for p0, p1 in path)
    k = per / (max(1, round(per / (dash + gap))) * (dash + gap))
    dash, gap = dash * k, gap * k
    p = (-phase) % (dash + gap)
    on, left = (True, dash - p) if p < dash else (False, dash + gap - p)
  for p0, p1 in path:
    seg = math.hypot(p1.x - p0.x, p1.y - p0.y)
    pos = 0.0
    while pos < seg - 1e-6:
      step = min(left, seg - pos)
      if on:
        q0 = rl.Vector2(p0.x + (p1.x - p0.x) * pos / seg, p0.y + (p1.y - p0.y) * pos / seg)
        q1 = rl.Vector2(p0.x + (p1.x - p0.x) * (pos + step) / seg, p0.y + (p1.y - p0.y) * (pos + step) / seg)
        rl.draw_line_ex(q0, q1, thick, col)
        rl.draw_circle_v(q0, thick / 2, col)
        rl.draw_circle_v(q1, thick / 2, col)
      pos += step
      left -= step
      if left <= 1e-6:
        on = not on
        left = dash if on else gap


def _solid_rrect(x: float, y: float, w: float, h: float, r: float, thick: float, col: rl.Color):
  rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), min(1.0, 2 * r / min(w, h)), 12, thick, col)


def _rr(x: float, y: float, w: float, h: float, r: float, col: rl.Color):
  """A filled rounded rectangle with a corner RADIUS of r px (raylib's own argument is a fraction of the short side)."""
  if w > 0 and h > 0:
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), min(1.0, 2 * r / min(w, h)), 12, col)


def _right_rounded(x: float, y: float, w: float, h: float, r: float, round_bottom: bool, col: rl.Color):
  """A filled rectangle whose RIGHT corners are rounded (the bottom one only when round_bottom) and whose left side is
  square: the part of a card right of a divider. Pieces that never overlap, so a see-through color stays even."""
  r = max(0.0, min(r, w, h / 2))
  if w <= 0 or h <= 0:
    return
  bottom_r = r if round_bottom else 0.0
  rl.draw_rectangle_rec(rl.Rectangle(x, y + r, w, h - r - bottom_r), col)
  rl.draw_rectangle_rec(rl.Rectangle(x, y, w - r, r), col)
  rl.draw_ring(rl.Vector2(x + w - r, y + r), 0.0, r, 270, 360, 8, col)   # (inner radius 0: raylib's circle sector)
  if round_bottom:
    rl.draw_rectangle_rec(rl.Rectangle(x, y + h - r, w - r, r), col)
    rl.draw_ring(rl.Vector2(x + w - r, y + h - r), 0.0, r, 0, 90, 8, col)


def _top_band(x0: float, x1: float, top: float, h: float, right: float, r: float, col: rl.Color):
  """A band h px tall along a card's top edge from x0 to x1, cut by the card's rounded top-right corner (radius r, the
  card's right edge at `right`) as the card itself is - the split card's red bar and its glow."""
  if x1 <= x0 or h <= 0:
    return
  cx = right - r
  if x1 <= cx:
    rl.draw_rectangle_rec(rl.Rectangle(x0, top, x1 - x0, h), col)
    return
  if cx > x0:
    rl.draw_rectangle_rec(rl.Rectangle(x0, top, cx - x0, h), col)
  # the corner: under the arc (center cx, top + r), down to the band's bottom, right to x1 - a fan from its bottom left
  h = min(h, r)
  end_y = math.asin((h - r) / r)                        # where the arc meets the band's bottom
  end_x = -math.acos(min(1.0, (x1 - cx) / r))           # ... and where it reaches x1
  end = min(end_y, end_x)
  n = 8
  pts = [rl.Vector2(cx + r * math.cos(-math.pi / 2 + (end + math.pi / 2) * k / n),
                    top + r + r * math.sin(-math.pi / 2 + (end + math.pi / 2) * k / n)) for k in range(n + 1)]
  if end_x < end_y:
    pts.append(rl.Vector2(x1, top + h))
  c = rl.Vector2(cx, top + h)
  for p0, p1 in itertools.pairwise(pts):
    _tri(c, p0, p1, col)


def chevron(cx: float, cy: float, s: float, down: bool, col: rl.Color):
  """A filled chevron-triangle s px wide, pointing down (a lower limit coming) or up (a higher one)."""
  k = 1 if down else -1
  _tri(rl.Vector2(cx - s / 2, cy - k * s * 0.28), rl.Vector2(cx + s / 2, cy - k * s * 0.28), rl.Vector2(cx, cy + k * s * 0.36),
       col)


SP_HALO = ((14, 50), (9, 90), (5, 140))   # the stock-plus card's flash: (stroke px, alpha), widest first
SC_HALO = ((9, 45), (6, 90))               # the split card's, round the target only: it must not swamp the card


def _flash_outline(x: float, y: float, w: float, h: float, r: float, line: float, alpha: float, halo: tuple):
  """The confirm's outline flashing: one solid white line with a soft halo round it (and a dark line under it, so it
  holds on a bright sky)."""
  for th, al in halo:
    _solid_rrect(x - (th - line) / 2, y - (th - line) / 2, w + th - line, h + th - line, r + (th - line) / 2, th,
                 rl.Color(255, 255, 255, int(al * alpha)))
  _solid_rrect(x + 1, y + 1, w, h, r, line + 1.0, rl.Color(0, 0, 0, int(110 * alpha)))
  _solid_rrect(x, y, w, h, r, line, rl.Color(255, 255, 255, int(255 * alpha)))


# ------------------------------------------------------------------------------------------- the card in MAX's place
# The coming limit and the confirm, in the stock MAX number's corner, in the style HudLimitStyle picks. Both drawers
# take the same hud_model.MaxCard - what to show and where each animation is, decided once by HudRendererSP - and
# return the (x0, y0, x1, y1) they drew in. They keep to the stock MAX number's corner: HudRenderer._draw_set_speed puts
# its digits at (x + 13 + 4, y + 3 - 8 - 3 + 4) in the DISPLAY font at FONT_SIZES.set_speed, 'MAX' at
# (x + 25, y + set_speed - 7 + 4) in SemiBold at FONT_SIZES.max_speed, in white at 0.9, each over its own drop shadow
# (_draw_text; a black radial shadow of radius 81 before sync1207). The sizes are upstream's own; the offsets are
# literals inside _draw_set_speed, copied.
MAX_DIGITS_X, MAX_DIGITS_Y = 13 + 4, 3 - 8 - 3 + 4
MAX_LABEL_X = 25
MAX_WHITE = 0.9


@lru_cache(maxsize=1)
def max_sizes() -> tuple[int, int, float]:
  """(the stock MAX digits' size, 'MAX''s size, 'MAX''s y): FONT_SIZES.set_speed, FONT_SIZES.max_speed and
  set_speed - 7 + 4. Imported here, not at the top: mici's hud_renderer imports confidence_ball, whose chain reaches
  mici's alert_renderer, which imports hud_alerts and so this module - before hud_renderer has defined FONT_SIZES."""
  from openpilot.selfdrive.ui.mici.onroad.hud_renderer import FONT_SIZES
  return FONT_SIZES.set_speed, FONT_SIZES.max_speed, FONT_SIZES.set_speed - 7 + 4


def _max_ink(txt: str) -> tuple[float, float, float, float]:
  """(x, y, w, h) of txt's ink as the stock MAX number draws it, from the HUD rect's top left."""
  iw, ih, ix0, iy0 = ink(txt, max_sizes()[0], 1.0, FontWeight.DISPLAY)
  return MAX_DIGITS_X + ix0, MAX_DIGITS_Y + iy0, iw, ih


def _stock_clip() -> rl.Rectangle:
  return clip.rect if clip.rect is not None else rl.Rectangle(0, 0, gui_app.width, gui_app.height)


def _stock_shadow(w: FontWeight, txt: str, size: int, x: float, y: float, alpha: float, s: float = 1.0, sx: float = 1.0):
  """The drop shadow upstream's HudRenderer._draw_text puts under txt at size (the stock MAX digits', 'MAX'), at alpha,
  for txt whose line box's top left is at (x, y), drawn s times that size and squeezed to sx: the card turning into the
  stock MAX number brings the shadow in with it, under its digits wherever they are on the way."""
  if alpha < 1e-3:
    return
  from openpilot.selfdrive.ui.mici.onroad import hud_renderer as stock
  font = gui_app.font(w)
  key = (font.texture.id, txt, size)
  if key not in stock._text_shadows:
    stock._text_shadows[key] = stock._text_shadow(font, txt, size, _stock_clip())
    clip.restore()
  shadow = stock._text_shadows[key]
  h, sw = shadow.shape
  pad, off = stock.SHADOW_PAD, stock.SHADOW_OFFSET
  rl.cpu.target_raylib()
  rl.cpu.blit(shadow, sw, h, sw, True, rl.Rectangle(0, 0, sw, h),
              rl.Rectangle(x - pad * s * sx, y + (off - pad) * s, sw * s * sx, h * s), rl.Vector2(0, 0), 0.0,
              rl.Color(0, 0, 0, int(255 * stock.SHADOW_ALPHA * max(0.0, min(1.0, alpha)))), True)


def _stock_max_label(x0: float, y0: float, alpha: float):
  """'MAX' as the stock MAX number draws it (upstream's _draw_text: its shadow, then the word in white at 0.9)."""
  _, label_size, label_y = max_sizes()
  _stock_shadow(FontWeight.SEMI_BOLD, tr("MAX"), label_size, x0 + MAX_LABEL_X, y0 + label_y, alpha)
  rl.draw_text_ex(gui_app.font(FontWeight.SEMI_BOLD), tr("MAX"), rl.Vector2(x0 + MAX_LABEL_X, y0 + label_y), label_size, 0,
                  rl.Color(255, 255, 255, int(255 * MAX_WHITE * alpha)))


# ---- D1, stock-plus: the number always in the stock MAX digits' place; a card round it says what it is. See-through
# with a thin outline and a draining bar: a limit coming. Solid, the stock MAX's size, a breathing outline and
# 'press [-] to set 100' on MAX's own line: the confirm. No card at all: MAX.
SP_CARD_X, SP_CARD_Y = 12.0, 10.0   # the card's top left, ~10 px outside the stock MAX digits' ink
SP_PAD = 10.0
SP_RADIUS = 12.0
SP_APPROACH_SIZE = 96   # a coming limit's digits: 69 px caps (the stock MAX 112: 81 px), their ink's top left the same
SP_LABEL = 24           # the row under the digits, ~17 px caps
SP_CHEVRON = 16
SP_ROW_GAP = 9.0        # the digits' ink to the row's
SP_BAR_H = 6.0          # 6 px: solid on the device, where a 2 px line is 1
SP_BAR_GAP = 9.0
SP_APPROACH_FILL = 145  # see-through: 4.9:1 for the digits over a 240-grey sky
SP_PENDING_FILL = 230   # solid: act
SP_BREATH_MIN = 170     # the confirm's outline breathes 170..255: still 'act' at its lowest
SP_KEY_FLOOR = 0.5      # the green key blinks 0.5..1, so 'press [-] to set 100' never loses its key


def approach_now(c: MaxCard) -> bool:
  """A coming limit's card at 'now': the word, or (push9) the press it takes - 'press - to set 100' - in its place, or
  (sla-flash) that press held: armed, 'sets 100 at sign'."""
  return c.kind == CARD_APPROACH and (c.armed or c.text == "now" or prompt_parts(c.text) is not None)


def _sp_row(c: MaxCard) -> list[tuple]:
  """The row under the digits: ('text', words, weight, alpha) | ('chev', down) | ('key', lower, alpha) | ('gap', px)."""
  if c.kind == CARD_APPROACH and c.armed:
    # sla-flash: the press held - the chevron and 'sets 100 at sign', no key (there is nothing more to press)
    return [("chev", bool(c.lower)), ("gap", 8.0), ("text", c.text, FontWeight.BOLD, 240)]
  if c.kind == CARD_APPROACH:
    parts, key_lower = prompt_parts(c.text), confirm_lower(c.text)
    if parts is not None and key_lower is not None:
      # push9: 'now' as the press it takes - the chevron (which way the limit goes), then 'press [-] to set 100'
      key = SP_KEY_FLOOR + (1.0 - SP_KEY_FLOOR) * c.key_alpha
      return [("chev", bool(c.lower)), ("gap", 8.0), ("text", parts[0], FontWeight.BOLD, 240), ("gap", 9.0),
              ("key", key_lower, key), ("gap", 9.0), ("text", parts[1], FontWeight.BOLD, 240)]
    return [("chev", bool(c.lower)), ("gap", 8.0),
            ("text", c.text, FontWeight.BOLD if c.text == "now" else FontWeight.SEMI_BOLD, 240)]
  parts = prompt_parts(c.text)
  if parts is None or c.lower is None:
    row: list[tuple] = [("text", c.text, FontWeight.BOLD, 240)]
  else:
    key = SP_KEY_FLOOR + (1.0 - SP_KEY_FLOOR) * c.key_alpha
    row = [("text", parts[0], FontWeight.BOLD, 240), ("gap", 9.0), ("key", c.lower, key), ("gap", 9.0),
           ("text", parts[1], FontWeight.BOLD, 240)]
  if c.note:
    row += [("gap", 12.0), ("text", c.note, FontWeight.MEDIUM, 215)]
  return row


def _sp_row_w(row: list[tuple], size: float = SP_LABEL, sx: float = 1.0) -> float:
  w = 0.0
  for p in row:
    w += ink(p[1], size, sx, p[2])[0] if p[0] == "text" else SP_CHEVRON if p[0] == "chev" else \
      KEY_W if p[0] == "key" else p[1]
  return w


def _sp_row_fit(row: list[tuple], max_w: float) -> tuple[float, float]:
  """(nominal size, squeeze) for the row's words so the row is no wider than max_w, as _fit does a banner's: squeezed
  down to 0.8 first, then smaller. The key, the chevron and the gaps keep their size."""
  words = _sp_row_w([p for p in row if p[0] == "text"])
  fixed = _sp_row_w(row) - words
  room = max(1.0, max_w - fixed)
  if words <= room or words <= 0:
    return SP_LABEL, 1.0
  sx = max(0.8, room / words)
  return (SP_LABEL if words * sx <= room else SP_LABEL * room / (words * sx)), sx


def _sp_draw_row(row: list[tuple], x: float, cy: float, alpha: float, size: float = SP_LABEL, sx: float = 1.0):
  """The row on ONE baseline, its caps centered on cy: 'press' (a descender) and 'to set 100' line up. size and sx: the
  words squeezed / shrunk to fit (_sp_row_fit), on the same baseline."""
  for p in row:
    if p[0] == "text":
      iw, ih, ix0, iy0 = ink(p[1], size, 1.0, p[2])
      cap = ink("H", size, 1.0, p[2])[1]
      top = cy + cap / 2 - unit_baseline(size, p[2])
      col = rl.Color(255, 255, 255, int(p[3] * alpha))
      if sx == 1.0:
        rl.draw_text_ex(gui_app.font(p[2]), p[1], rl.Vector2(x - ix0, top), size, 0, col)
      else:
        # squeezed: the same ink box, on the same baseline (top + its ink's offset), narrower
        text_ink(p[1], size, x, top + iy0 + ih / 2, col, sx=sx, w=p[2], anchor="left")
      x += iw * sx
    elif p[0] == "chev":
      chevron(x + SP_CHEVRON / 2, cy, SP_CHEVRON, p[1], rl.Color(255, 255, 255, int(240 * alpha)))
      x += SP_CHEVRON
    elif p[0] == "key":
      key_glyph(x, cy, p[1], p[2] * alpha)
      x += KEY_W
    else:
      x += p[1]


def stock_plus_card(c: MaxCard, x0: float, y0: float) -> tuple[float, float, float, float]:
  """D1. A coming limit: its digits at 96 with their ink's top left where the stock MAX's are, a chevron and 'in 300 m'
  under them, a bar that drains as the change comes ('now': the bar empty, the outline full white, one halo). The
  confirm: the target in the stock MAX digits exactly, 'press [-] to set 100' on MAX's line, the card solid in the
  alert's color, its outline flashing twice, then breathing. grow < 1: the coming limit's card turning into it. Done:
  the card and the prompt dissolve round the digits - already the stock MAX's - as 'MAX' and its shadow come in."""
  txt = str(int(c.value))
  a = c.alpha
  u = max(0.0, min(1.0, c.done)) if c.kind == CARD_DONE else 0.0
  max_size, label_size, label_y = max_sizes()
  ca = a * (1.0 - u)   # the card itself
  g = 0.0 if c.kind == CARD_APPROACH else max(0.0, min(1.0, c.grow))
  mx, my, _, _ = _max_ink(txt)
  ink_x, ink_y = x0 + mx, y0 + my
  size = round(SP_APPROACH_SIZE + (max_size - SP_APPROACH_SIZE) * g, 1)
  iw, _, ix0, iy0 = ink(txt, size, 1.0, FontWeight.DISPLAY)
  row = _sp_row(c)
  cap = ink("H", SP_LABEL, 1.0, FontWeight.BOLD)[1]
  # the row: under the coming limit's digits, or on the stock 'MAX' label's line for the confirm
  cy_a = ink_y + ink(txt, SP_APPROACH_SIZE, 1.0, FontWeight.DISPLAY)[1] + SP_ROW_GAP + cap / 2
  _, mh, _, my0 = ink("MAX", label_size, 1.0, FontWeight.SEMI_BOLD)
  cy_p = y0 + label_y + my0 + mh / 2
  row_cy = cy_a + (cy_p - cy_a) * g
  # never past max_right (the stop timer, the road's edge): a long row ('press - to set 110  limit 100 +10') squeezes
  row_size, row_sx = _sp_row_fit(row, c.max_right - SP_PAD - ink_x)
  inner_w = max(iw, _sp_row_w(row, row_size, row_sx))
  bottom = row_cy + cap / 2
  bar_y = None
  if c.kind == CARD_APPROACH:
    bar_y = bottom + SP_BAR_GAP
    bottom = bar_y + SP_BAR_H
  bx, by = x0 + SP_CARD_X, y0 + SP_CARD_Y
  bw, bh = ink_x + inner_w + SP_PAD - bx, bottom + SP_PAD - by
  # the card: see-through black for a coming limit, the alert's color, solid, for the confirm
  fill = SP_APPROACH_FILL + (SP_PENDING_FILL - SP_APPROACH_FILL) * g
  col = [int(v * g) for v in c.color[:3]]
  _rr(bx, by, bw, bh, SP_RADIUS, rl.Color(col[0], col[1], col[2], int(fill * ca)))
  if c.kind == CARD_APPROACH:
    line, line_a = 2.0, (255.0 if approach_now(c) else 150.0)
  else:
    line, line_a = 2.0 + g, SP_BREATH_MIN + (255.0 - SP_BREATH_MIN) * max(0.0, min(1.0, c.breath))
  if c.lit:
    _flash_outline(bx, by, bw, bh, SP_RADIUS, line, ca, SP_HALO)
  else:
    _solid_rrect(bx, by, bw, bh, SP_RADIUS, line, rl.Color(255, 255, 255, int(line_a * ca)))
  # (sla-flash: an armed coming limit's digits flash - c.digits - and nothing else on the card)
  if u > 0:   # the digits' drop shadow comes in as the card goes, as the stock MAX number's is under them
    _stock_shadow(FontWeight.DISPLAY, txt, max_size, ink_x - ix0, ink_y - iy0, u * a, size / max_size)
  rl.draw_text_ex(gui_app.font(FontWeight.DISPLAY), txt, rl.Vector2(ink_x - ix0, ink_y - iy0), size, 0,
                  rl.Color(255, 255, 255, int(255 * MAX_WHITE * a * (c.digits if c.kind == CARD_APPROACH else 1.0))))
  _sp_draw_row(row, ink_x, row_cy, a * max(0.0, 1.0 - 2.0 * u), row_size, row_sx)
  if u > 0:
    _stock_max_label(x0, y0, a * u)
  if bar_y is not None:
    # what is left of the window, anchored left: it drains toward the left as the change comes
    _rr(ink_x, bar_y, inner_w, SP_BAR_H, SP_BAR_H / 2, rl.Color(255, 255, 255, int(55 * a)))
    fw = inner_w * max(0.0, min(1.0, c.frac))
    if fw >= SP_BAR_H:
      _rr(ink_x, bar_y, fw, SP_BAR_H, SP_BAR_H / 2, rl.Color(255, 255, 255, int(235 * a)))
  return bx, by, bx + bw, by + bh


# ---- D3, split card: one black card in MAX's corner. Left, small: the MAX the car holds now. Right, big: the coming
# limit, a chevron and 'in 300 m', a red bar along its top filling as the change comes ('now': full, glowing twice, a
# white 'now' chip). The confirm: the same card, the target in a dashed outline (two flashes, then marching), a footer
# 'press - to set 100' and the green key. Done: the target slides into the stock MAX digits' place and grows to
# their size while the card fades, and the stock MAX number takes over where it lands.
SC_X, SC_Y = 10.0, 10.0
SC_RADIUS = 14.0
SC_PAD_X = 13.0         # each half's outer padding
SC_GUTTER = 16.0        # ... and on the divider's side
SC_PAD_TOP = 13.0       # clears the red bar and the dashes
SC_TARGET_CAP = 62.0    # the coming limit / the confirm's target, px of ink
SC_CTX_CAP = 40.0       # the MAX held now, beside it
SC_SX = 0.9             # numerals squeezed a little
SC_NUM_GAP = 9.0
SC_CAP_ROW = 20.0
SC_PAD_BOT = 9.0
SC_CAPTION = 19         # 'MAX', 'in 300 m': ~13.5 px caps
SC_CHEVRON = 13.0
SC_DIV_W = 1.5          # the hairline between the halves
SC_DIV_INSET = 14.0
SC_FOOT_H = 32.0
SC_FOOT_TEXT = 20
SC_RED_BAR = 4.0        # 4 device px: holds on a bright frame
SC_DASH_P = 5.0         # the dashed outline, this far round the target's ink
SC_FILL = 212
SC_FOOT_FRAC = 0.6      # the footer grows in the first 60 % of the hand-over (0.15 s)


@lru_cache(maxsize=8)
def _sc_num(cap: float) -> tuple[float, float]:
  """(nominal size, squeeze) for numerals cap px tall (all digits share the cap, so the en dash takes the same size)."""
  return fit_digits("0", cap, 999.0, sx=SC_SX, min_sx=SC_SX, w=FontWeight.DISPLAY)


def _red(alpha: float) -> rl.Color:
  return rl.Color(AU_RED.r, AU_RED.g, AU_RED.b, int(255 * max(0.0, min(1.0, alpha))))


def _sc_caption_w(txt: str, chip: bool, sx: float = 1.0) -> float:
  return SC_CHEVRON + 6 + ink(txt, SC_CAPTION, sx, FontWeight.SEMI_BOLD)[0] + (14 if chip else 0)


def _sc_caption(x: float, cy: float, lower: bool | None, txt: str, chip: bool, alpha: float, sx: float = 1.0):
  if not txt or alpha < 1e-3:
    return
  if lower is not None:
    chevron(x + SC_CHEVRON / 2, cy + (1.0 if lower else -0.5), SC_CHEVRON, lower, rl.Color(255, 255, 255, int(255 * alpha)))
  tx = x + SC_CHEVRON + 6
  if chip:
    tw = ink(txt, SC_CAPTION, sx, FontWeight.SEMI_BOLD)[0]
    _rr(tx - 1, cy - 11, tw + 14, 22, 6, rl.Color(255, 255, 255, int(255 * alpha)))
    text_ink(txt, SC_CAPTION, tx + 6, cy, rl.Color(0, 0, 0, int(255 * alpha)), sx=sx, w=FontWeight.SEMI_BOLD, anchor="left")
  else:
    text_ink(txt, SC_CAPTION, tx, cy, rl.Color(255, 255, 255, int(255 * alpha)), sx=sx, w=FontWeight.SEMI_BOLD, anchor="left")


SC_CAPTION_MIN_SX = 0.8  # a caption squeezed to keep the card short of max_right goes no narrower (as _sp_row_fit's words)


class SplitLayout(NamedTuple):
  lw: float          # the MAX half's width
  rw: float          # the coming half's (fully open)
  caption: str       # under the target: the distance, 'now', or the limit when it is not the target
  chip: bool         # ... as the white 'now' chip
  target: tuple      # the target's ink (x, y, w, h)
  caption_sx: float = 1.0  # the caption's squeeze: under 1 only to keep the card short of c.max_right


def split_layout(c: MaxCard, x0: float, y0: float) -> SplitLayout:
  """Where the split card puts things for c, from the HUD rect's top left (x0, y0): what split_card draws by."""
  ts, tsx = _sc_num(SC_TARGET_CAP)
  cs, csx = _sc_num(SC_CTX_CAP)
  if c.kind == CARD_APPROACH:
    # push9: at 'now' with the press it takes, the chip still says 'now' and the footer says 'press - to set 100'
    caption, chip = ("now", True) if approach_now(c) else (c.text, False)
  else:
    caption, chip = (c.note, False) if c.note else ("now", True)
  tw = ink(str(int(c.value)), ts, tsx, FontWeight.DISPLAY)[0]
  lw = SC_PAD_X + max(ink(c.current, cs, csx, FontWeight.DISPLAY)[0], ink("MAX", SC_CAPTION, 1.0, FontWeight.SEMI_BOLD)[0]) + SC_GUTTER
  reserve = _sc_caption_w("in 300 m", False)   # the distance's room: the card keeps its width as it counts down
  # never past max_right (the stop timer, the road's edge), as the stock-plus card's row (_sp_row_fit): a long caption
  # ('limit 100 +10' beside a stopped car's timer - since sync1207 the camera view is 12 px narrower) squeezes, and the
  # distance's room gives way; the target and the MAX half keep their size
  room = c.max_right - (x0 + SC_X + lw) - SC_GUTTER - SC_PAD_X
  cap_sx = 1.0
  cap_w = _sc_caption_w(caption, chip)
  if cap_w > room:
    txt_w = ink(caption, SC_CAPTION, 1.0, FontWeight.SEMI_BOLD)[0]
    if txt_w > 0:
      cap_sx = max(SC_CAPTION_MIN_SX, min(1.0, (room - (cap_w - txt_w)) / txt_w))
  reserve = min(reserve, max(0.0, room))
  rw = SC_GUTTER + max(tw, reserve, _sc_caption_w(caption, chip, cap_sx)) + SC_PAD_X
  return SplitLayout(lw, rw, caption, chip, (x0 + SC_X + lw + SC_GUTTER, y0 + SC_Y + SC_PAD_TOP, tw, SC_TARGET_CAP), cap_sx)


def split_card(c: MaxCard, x0: float, y0: float) -> tuple[float, float, float, float]:
  """D3 (see above): approach, pending and done (the slide) from one MaxCard."""
  x, y, a = x0 + SC_X, y0 + SC_Y, c.alpha
  val = str(int(c.value))
  ts, tsx = _sc_num(SC_TARGET_CAP)
  cs, csx = _sc_num(SC_CTX_CAP)
  L = split_layout(c, x0, y0)
  lw, rw, cap_txt, chip = L.lw, L.rw, L.caption, L.chip
  ch = SC_PAD_TOP + SC_TARGET_CAP + SC_NUM_GAP + SC_CAP_ROW + SC_PAD_BOT
  u = max(0.0, min(1.0, c.done)) if c.kind == CARD_DONE else 0.0
  enter = max(0.0, min(1.0, c.enter)) if c.kind == CARD_APPROACH else 1.0
  if c.kind == CARD_APPROACH:
    # push9: 'now' with its press; sla-flash: that press held ('sets 100 at sign')
    foot = SC_FOOT_H * enter if (c.armed or prompt_parts(c.text) is not None) else 0.0
  elif c.kind == CARD_PENDING:
    foot = SC_FOOT_H * min(1.0, max(0.0, c.grow) / SC_FOOT_FRAC)
  else:
    foot = SC_FOOT_H * (1.0 - min(1.0, u * 1.6))
  total = lw + rw * enter
  mx, my, mw, mh = _max_ink(val)
  max_size = max_sizes()[0]
  if u > 0:
    # the card narrows toward the stock MAX number as the target slides there, and fades: MAX is not on a card
    total += (x0 + mx + mw + SC_PAD_X - x - total) * u
  h = ch + foot
  ca = a * (1.0 - u)
  _rr(x + 2, y + 3, total, h, SC_RADIUS, rl.Color(0, 0, 0, int(70 * ca)))
  _rr(x + 1, y + 1.5, total, h, SC_RADIUS, rl.Color(0, 0, 0, int(40 * ca)))
  fill = c.color if c.kind != CARD_APPROACH else (0, 0, 0)
  _rr(x, y, total, h, SC_RADIUS, rl.Color(fill[0], fill[1], fill[2], int(SC_FILL * ca)))
  rx, right = x + lw, x + total
  if right - rx > 1:
    # the coming half: a step lighter, and the red bar along its top - its progress (a dim track, the bright part
    # growing as the change comes; full from 'now' on, glowing twice then)
    _right_rounded(rx, y, right - rx, ch, SC_RADIUS, foot < 0.5, rl.Color(255, 255, 255, int(24 * ca)))
    _top_band(rx, right, y, SC_RED_BAR, right, SC_RADIUS, _red(80 / 255 * ca))
    f = max(0.0, min(1.0, 1.0 - c.frac)) if c.kind == CARD_APPROACH and not approach_now(c) else 1.0
    _top_band(rx, rx + (right - rx) * f, y, SC_RED_BAR, right, SC_RADIUS, _red(ca))
    if c.lit and c.kind == CARD_APPROACH:
      for hv, al in ((12, 30), (8, 60), (6, 110)):
        _top_band(rx, right, y, hv, right, SC_RADIUS, _red(al / 255 * ca))
  if c.kind == CARD_APPROACH:
    _rr(rx - SC_DIV_W / 2, y + SC_DIV_INSET, SC_DIV_W, (ch - 2 * SC_DIV_INSET) * enter, SC_DIV_W / 2,
        rl.Color(255, 255, 255, int(60 * a)))
  base_y = y + SC_PAD_TOP + SC_TARGET_CAP        # the numerals' shared baseline
  cap_cy = base_y + SC_NUM_GAP + SC_CAP_ROW / 2
  # left: the MAX the car holds now, small
  la = a * max(0.0, 1.0 - 2.0 * u)
  text_ink(c.current, cs, x + SC_PAD_X, base_y - SC_CTX_CAP / 2, rl.Color(255, 255, 255, int(225 * la)), sx=csx,
           w=FontWeight.DISPLAY, anchor="left")
  text_ink("MAX", SC_CAPTION, x + SC_PAD_X, cap_cy, rl.Color(255, 255, 255, int(190 * la)), w=FontWeight.SEMI_BOLD,
           anchor="left")
  # right: the target, big
  rx0 = rx + SC_GUTTER
  ra = a * (max(0.0, (enter - 0.5) / 0.5) if c.kind == CARD_APPROACH else 1.0)
  if u > 0:
    # sliding into the stock MAX digits' place, growing to their size and color
    size = round(ts + (max_size - ts) * u, 1)
    sx = tsx + (1.0 - tsx) * u
    left = rx0 + (x0 + mx - rx0) * u
    bottom = base_y + (y0 + my + mh - base_y) * u
    _, ih, ix0, iy0 = ink(val, size, sx, FontWeight.DISPLAY)
    # the stock MAX digits' drop shadow comes in under them, sized and squeezed with them as they slide
    _stock_shadow(FontWeight.DISPLAY, val, max_size, left - ix0 * sx, bottom - ih - iy0, u * a, size / max_size, sx)
    text_ink(val, size, left, bottom - ih / 2, rl.Color(255, 255, 255, int((255 + (255 * MAX_WHITE - 255) * u) * a)),
             sx=sx, w=FontWeight.DISPLAY, anchor="left")
  else:
    # (sla-flash: an armed coming limit's number flashes - c.digits - and only it)
    da = ra * (c.digits if c.kind == CARD_APPROACH else 1.0)
    text_ink(val, ts, rx0, base_y - SC_TARGET_CAP / 2, rl.Color(255, 255, 255, int(255 * da)), sx=tsx,
             w=FontWeight.DISPLAY, anchor="left")
  _sc_caption(rx0, cap_cy, c.lower, cap_txt, chip, ra if u == 0 else a * max(0.0, 1.0 - 2.0 * u), L.caption_sx)
  if u > 0.5:
    _stock_max_label(x0, y0, a * (2.0 * u - 1.0))
  if c.kind == CARD_PENDING:
    # waiting for the driver: the target dashed (not set yet), flashing twice, then marching
    tx, ty, tw, th = L.target
    P = SC_DASH_P
    bx, by, bw, bh = tx - P, ty - P, tw + 2 * P, th + 2 * P
    if c.lit:
      _flash_outline(bx, by, bw, bh, 9, 3.4, a, SC_HALO)
    else:
      dashed_rrect(bx + 1, by + 1, bw, bh, 9, 3.4, 9, 6, rl.Color(0, 0, 0, int(110 * a)), phase=c.phase)
      dashed_rrect(bx, by, bw, bh, 9, 2.4, 9, 6, rl.Color(255, 255, 255, int(235 * a)), phase=c.phase)
  if foot > 0.5:
    fy, fa = y + ch, a * foot / SC_FOOT_H
    rl.draw_rectangle_rec(rl.Rectangle(x + 10, fy, total - 20, 1.2), rl.Color(255, 255, 255, int(46 * fa)))
    if foot > 18:
      key_lower = confirm_lower(c.text) if c.kind == CARD_APPROACH else c.lower   # push9: the press 'now' takes
      kw = 10 + KEY_W if key_lower is not None else 0.0
      size, sx = _fit(c.text, SC_FOOT_TEXT, total - 20 - kw)
      tw = ink(c.text, size, sx)[0]
      gx, fcy = x + (total - (tw + kw)) / 2, fy + foot / 2 + 0.5
      text_ink(c.text, size, gx, fcy, rl.Color(255, 255, 255, int(255 * fa)), sx=sx, anchor="left")
      if key_lower is not None:
        key_glyph(gx + tw + 10, fcy, key_lower, c.key_alpha * fa)
  _solid_rrect(x, y, total, h, SC_RADIUS, 1.2, rl.Color(255, 255, 255, int(38 * ca)))
  return x, y, x + total, y + h


def offset_badge(cx: float, cy: float, r: float, offset: int, alpha: float = 1.0):
  """A speed-limit offset on a sign, as sunnypilot's own sign shows it: a small black disc with a grey rim and the
  offset in white - '5' for +5, '-5' for -5."""
  txt = f"{'' if offset > 0 else '-'}{abs(int(offset))}"
  c = rl.Vector2(cx, cy)
  rl.draw_circle_v(c, r, a(OFFSET_FACE, alpha))
  rl.draw_ring(c, r - 2.0, r, 0, 360, 36, a(OFFSET_RIM, alpha))
  cap = r * (0.95 if len(txt) < 3 else 0.8)
  size, sx = fit_digits(txt, round(cap, 2), round(r * 1.55, 2), sx=0.9, min_sx=0.7)
  text_ink(txt, size, cx, cy, a(WHITE, alpha), sx=sx)


# ------------------------------------------------------------------------------------------- the right rail
# The glyphs of the approved style-B rail mockup (hud2/design/glyphs.py: SVGs on a 100x100 box), drawn here with raylib
# primitives instead of PNGs: round-capped strokes are a line plus a disc at each end and joint. They are drawn on the
# camera picture, so each is drawn once in white, opaque - the overlaps never show - and read back as a stamp() with a
# dark edge, which is then drawn in its color and faded as one.
RAIL_GREY = rl.Color(170, 170, 170, 255)  # the model's plan, which openpilot is not following
RAIL_UNIT_GAP = 1.5     # the figures to their unit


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


def stop_glyph(cx: float, top: float, size: float, solid: bool, col: rl.Color = WHITE):
  """The planned stop: an arrow coming down onto a stop line, in a size x size box. solid = openpilot is driving the
  speed and stopping on this plan: a solid line (the rail draws it white). Otherwise the line is dashed (grey): the
  model's plan only."""
  k = size / 100.0

  def p(x: float, y: float) -> rl.Vector2:
    return rl.Vector2(cx + (x - 50) * k, top + y * k)
  _stroke([p(50, 6), p(50, 52)], 14 * k, col)
  _stroke([p(25, 38), p(50, 63), p(75, 38)], 14 * k, col)
  if solid:
    rl.draw_rectangle_rounded(rl.Rectangle(cx - 42 * k, top + 80 * k, 84 * k, 13 * k), 1.0, 8, col)
  else:
    for x in (8, 30.3, 52.6, 75):
      rl.draw_rectangle_rounded(rl.Rectangle(cx + (x - 50) * k, top + 80 * k, 17 * k, 13 * k), 0.77, 6, col)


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


def rail_figure_size(num: str, unit: str, cap: float, max_w: float) -> tuple[float, float, float, float, float, float]:
  """(the figures' size and squeeze, the unit's size and squeeze, the figures' width, the total width) of rail_figure."""
  size, sx = fit_digits(num, round(cap, 2), round(max_w, 2), sx=0.9, min_sx=0.72)
  nw = ink(num, size, sx)[0]
  usize, usx = size * 0.66, 0.95
  uw = ink(unit, usize, usx, FontWeight.SEMI_BOLD)[0]
  unit_baseline(usize, FontWeight.SEMI_BOLD)   # (so every glyph rail_figure needs has been measured)
  total = nw + RAIL_UNIT_GAP + uw
  if total > max_w:
    f = max_w / total
    sx, usx, nw, total = sx * f, usx * f, nw * f, max_w
  return size, sx, usize, usx, nw, total


def rail_figure(num: str, unit: str, cx: float, cy: float, cap: float, max_w: float, col: rl.Color) -> float:
  """Condensed bold figures (cap px tall in ink) centered on cx, and their unit ('m', 'km/h') smaller after them on the
  same baseline; both squeezed together if they would be wider than max_w - the figures never lose height for their
  unit. Returns the total width."""
  size, sx, usize, usx, nw, total = rail_figure_size(num, unit, cap, max_w)
  nh = ink(num, size, sx)[1]
  _, uh, _, uy0 = ink(unit, usize, usx, FontWeight.SEMI_BOLD)
  x0 = cx - total / 2
  text_ink(num, size, x0, cy, col, sx=sx, anchor="left")
  # the unit's BASELINE on the figures' (their ink bottom: digits have no descenders) - not its ink bottom, which for
  # 'mph' is the p's descender and lifted the whole unit above the digits
  base = cy + nh / 2
  ucy = base - unit_baseline(usize, FontWeight.SEMI_BOLD) + uy0 + uh / 2
  text_ink(unit, usize, x0 + nw + RAIL_UNIT_GAP, ucy, col, sx=usx, w=FontWeight.SEMI_BOLD, anchor="left")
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
CAM_FILL = 205           # a black card the road shows through a little; small words need more than the coming limit's 145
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
  a queue - in a w x 0.9w box whose bottom edge is at `bottom`, centered on cx. Opaque, for a stamp(), like the rail's
  other glyphs; the rear windows are cut out."""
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
