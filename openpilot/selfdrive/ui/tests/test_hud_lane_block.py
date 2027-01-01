"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the comma 4's 'no lane change there' sign and the road edges (hud_lane_block.py, hud_road_edge.py; HudLaneBlock).

Without a window: which block it shows (selfdrived's own order: a car in the blind spot, then a road edge; only while the
change waits), how long it stays and what ends it, one flash a refused nudge, and that whatever needs the wheel cuts it in
every state it can be in; the road edges' colors over time.

Then the real AugmentedRoadView in a headless raylib window (a child process on test_hud_road.py's harness, with a road
under the HUD; skipped where no window opens; HUD_RENDER_OUT=<dir> keeps the PNGs):
  * THE WHEEL IS BACK, ORANGE, ON THE WARNING'S OWN FRAME, pixel for pixel the wheel of a warning that has been up for a
    while: for each of selfdrived's alerts that colors it, in the middle of a flash, and for some of them in every state of
    the sign, on both sides, with the map open, whatever openpilot's status. Any other alert: the wheel, without the sign;
  * left the sign is in the black panel and nowhere else, right in its tab, by day as by night, and nothing is orange but
    the two flashes, in which the road edge on that side joins;
  * a refusal of 0.2 s and one of 7 s: it comes once and goes once;
  * beside the map it stands on its own black patch, and touches neither the face, the new limit's box nor the wheel;
  * the MAX number, the popup and the ball stay where they are; the ball makes way only low in its strip;
  * no white road edge in normal driving, the green one where the lane line is not seen; the setting off: upstream's.
"""
import itertools
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from openpilot.cereal import log
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.tests.test_hud_render import run_child
from openpilot.selfdrive.ui.tests.test_hud_road import ROAD_CHILD

LCS, LCD = log.LaneChangeState, log.LaneChangeDirection
UI = Path(__file__).resolve().parents[1]
ROAD_VIEW = UI / "mici/onroad/augmented_road_view.py"
MODEL_RENDERER = UI / "mici/onroad/model_renderer.py"
ALERTS = UI / "mici/onroad/alert_renderer.py"
DT = 1 / 60


class FakeSM:
  def __init__(self, lc=LCS.preLaneChange, side=LCD.right, edge=False, car=False, refused=False, fresh=True):
    self.recv_frame = {"modelV2": 5 if fresh else 0, "modelDataV2SP": 5 if fresh else 0, "carState": 5}
    right = side == LCD.right
    self.data = {
      "modelV2": SimpleNamespace(meta=SimpleNamespace(laneChangeState=lc, laneChangeDirection=side)),
      "carState": SimpleNamespace(leftBlindspot=car and not right, rightBlindspot=car and right),
      "modelDataV2SP": SimpleNamespace(leftLaneChangeEdgeBlock=edge and not right, rightLaneChangeEdgeBlock=edge and right,
                                       laneChangeNudgeRefused=refused),
    }

  def __getitem__(self, k):
    return self.data[k]


BLOCKED = FakeSM(edge=True)
NUDGED = FakeSM(edge=True, refused=True)
ALLOWED = FakeSM()
STARTED = FakeSM(lc=LCS.laneChangeStarting)
OFF = FakeSM(lc=LCS.off, side=LCD.none)


def alert(kind: str, status=log.SelfdriveState.AlertStatus.normal, text="x"):
  from openpilot.selfdrive.ui.mici.onroad.alert_renderer import Alert
  return Alert(text1=text, text2="", size=log.SelfdriveState.AlertSize.small, status=status, alert_type=f"{kind}/warning")


class Sign:
  """A LaneBlockSign on a 60 Hz clock."""
  def __init__(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import LaneBlockSign
    self.s, self.t = LaneBlockSign(), 100.0

  def run(self, sm, seconds, on=True, **kw) -> list:
    """Per frame: (the side it is up on, how strongly, lit)"""
    rows = []
    for _ in range(round(seconds / DT)):
      self.t += DT
      self.s.update(sm, on, self.t, 1, **kw)
      rows.append((self.s.side(), self.s.alpha, self.s.lit))
    return rows


def showings(rows) -> int:
  up = [False] + [r[0] is not None for r in rows]
  return sum(b and not a for a, b in itertools.pairwise(up))


def up_for(rows) -> float:
  return sum(r[0] is not None for r in rows) * DT


class TestWhichBlock(OpenpilotTestCase):
  def test_selfdriveds_order_and_side(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import lane_block, Block, LEFT, RIGHT, EDGE, CAR
    assert lane_block(FakeSM(edge=True), 1) == Block(RIGHT, EDGE, False)
    assert lane_block(FakeSM(side=LCD.left, edge=True), 1) == Block(LEFT, EDGE, False)
    assert lane_block(FakeSM(car=True), 1) == Block(RIGHT, CAR, False)
    assert lane_block(FakeSM(edge=True, car=True), 1).word == CAR, "the blind spot first, as selfdrived"
    assert lane_block(FakeSM(edge=True, refused=True), 1).refused

  def test_only_while_the_change_waits_and_only_with_a_block(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import lane_block
    assert lane_block(FakeSM(), 1) is None, "no block: the stock 'steer right'"
    for lc in (LCS.off, LCS.laneChangeStarting, LCS.laneChangeFinishing):
      assert lane_block(FakeSM(lc=lc, edge=True, car=True), 1) is None, lc
    assert lane_block(FakeSM(side=LCD.none, edge=True), 1) is None
    # the edge on the other side is no block for this one
    sm = FakeSM(edge=True)
    sm.data["modelDataV2SP"].rightLaneChangeEdgeBlock, sm.data["modelDataV2SP"].leftLaneChangeEdgeBlock = False, True
    assert lane_block(sm, 1) is None

  def test_old_messages_show_nothing(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import lane_block
    assert lane_block(FakeSM(edge=True, fresh=False), 1) is None
    sm = FakeSM(edge=True, refused=True)
    sm.recv_frame["modelDataV2SP"] = 0
    assert lane_block(sm, 1) is None, "a road edge from before this drive"


class TestSign(OpenpilotTestCase):
  def test_it_comes_in_and_goes_out_softly(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import FADE_S
    s = Sign()
    a = [r[1] for r in s.run(BLOCKED, 1.5)]
    assert a[2] > 0.0 and a[round(FADE_S / DT) + 1] == 1.0 and a[-1] == 1.0, a[:20]
    a += [r[1] for r in s.run(OFF, 0.5)]
    assert max(abs(y - x) for x, y in itertools.pairwise(a)) < 1.5 * DT / FADE_S, "never in one step"
    assert a[-1] == 0.0 and s.s.side() is None

  def test_a_refusal_of_0_2_s_is_up_for_a_second_once(self):
    s = Sign()
    rows = s.run(BLOCKED, 0.2) + s.run(OFF, 3.0)   # the blinker was on for a moment
    assert showings(rows) == 1 and 1.0 <= up_for(rows) < 1.3, (showings(rows), up_for(rows))
    s = Sign()
    rows = s.run(BLOCKED, 0.05) + s.run(OFF, 3.0)   # the shortest in the logs: one model frame
    assert showings(rows) == 1 and 1.0 <= up_for(rows) < 1.3, (showings(rows), up_for(rows))

  def test_a_refusal_of_7_s_is_up_all_the_way_once(self):
    s = Sign()
    rows = s.run(BLOCKED, 7.0)
    assert showings(rows) == 1 and min(r[1] for r in rows[20:]) == 1.0
    rows += s.run(OFF, 1.0)
    assert showings(rows) == 1 and up_for(rows) < 7.3, up_for(rows)

  def test_it_goes_when_the_change_is_allowed_and_at_once_when_it_starts(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import FADE_S, GAP_S
    for first in (0.3, 3.0):   # no minimum time then: it would say the opposite of what openpilot does
      s = Sign()
      s.run(BLOCKED, first)
      assert GAP_S <= up_for(s.run(ALLOWED, 2.0)) < GAP_S + FADE_S + 0.05, first
      s = Sign()
      s.run(BLOCKED, first)
      assert up_for(s.run(STARTED, 2.0)) < FADE_S + 0.01, first

  def test_a_signal_that_drops_out_does_not_make_it_flicker(self):
    s, rows = Sign(), []
    car = FakeSM(car=True)
    for _ in range(20):
      rows += s.run(car, 0.1) + s.run(ALLOWED, 0.15)
    assert showings(rows) == 1 and min(r[1] for r in rows[20:]) == 1.0

  def test_the_other_blinker_is_another_sign(self):
    s = Sign()
    s.run(FakeSM(side=LCD.left, edge=True), 1.0)
    rows = s.run(FakeSM(side=LCD.right, edge=True), 0.5)
    assert "left" not in {r[0] for r in rows} and rows[1][1] < 0.3 and rows[-1][:2] == ("right", 1.0), "it comes up anew"
    s = Sign()
    s.run(FakeSM(side=LCD.left, edge=True), 0.2)
    assert up_for(s.run(FakeSM(side=LCD.right), 1.0)) < 0.25, "a change to the other side is allowed: no minimum time"

  def test_two_orange_flashes_a_refused_nudge(self):
    s = Sign()
    assert not any(r[2] for r in s.run(BLOCKED, 1.0))
    rows = s.run(NUDGED, 3.0)   # the flag holds as long as the hand does
    lit = [False] + [r[2] for r in rows]
    starts = [i for i in range(1, len(lit)) if lit[i] and not lit[i - 1]]
    assert len(starts) == 2 and starts[0] == 1 and sum(lit) * DT < 0.4 and not any(lit[round(0.6 / DT):]), starts
    assert not any(r[2] for r in s.run(BLOCKED, 1.0))
    assert s.run(NUDGED, 0.1)[0][2], "the next refused nudge flashes again"

  def test_a_nudge_as_it_comes_up_flashes_at_full_strength(self):
    s = Sign()
    assert s.run(NUDGED, DT) == [("right", 1.0, True)]

  def test_both_flashes_are_seen_to_the_end(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_lane_block import FLASH_S
    s = Sign()
    s.run(BLOCKED, 2.0)
    rows = s.run(NUDGED, 0.1) + s.run(OFF, 2.0)   # he pushes, and takes the blinker off
    assert sum(r[2] and r[1] == 1.0 for r in rows) * DT > 2 * FLASH_S - 0.05 and up_for(rows) < 1.0
    s = Sign()
    s.run(BLOCKED, 2.0)
    rows = s.run(NUDGED, 0.1) + s.run(STARTED, 2.0)
    assert up_for(rows) < 0.35, "but not over a lane change that has started"

  def states(self):
    """Every state the sign can be in: name -> a Sign in it, and the messages that go on."""
    def at(*steps):
      s = Sign()
      for sm, seconds in steps:
        s.run(sm, seconds)
      assert s.s.side() is not None
      return s, steps[-1][0]
    return {"coming in": at((BLOCKED, 0.08)), "up": at((BLOCKED, 2.0)), "first flash": at((BLOCKED, 1.0), (NUDGED, 0.1)),
            "between the flashes": at((BLOCKED, 1.0), (NUDGED, 0.27)), "second flash": at((BLOCKED, 1.0), (NUDGED, 0.45)),
            "nudged on its first frame": at((NUDGED, DT)), "kept up for its second": at((BLOCKED, 0.2), (OFF, 0.3)),
            "kept up over a gap": at((BLOCKED, 2.0), (ALLOWED, 0.1)), "kept up for its flashes": at((BLOCKED, 2.0), (NUDGED, 0.1), (OFF, 0.1)),
            "going out": at((BLOCKED, 2.0), (OFF, 0.1))}

  def test_whatever_needs_the_wheel_cuts_it_on_the_frame_in_every_state(self):
    prompt, critical = log.SelfdriveState.AlertStatus.userPrompt, log.SelfdriveState.AlertStatus.critical
    cuts = {"take control": {"alert": alert("steerSaturated", prompt), "warned": True}, "critical": {"alert": alert("x", critical), "warned": True},
            "a warning whose alert draws nothing": {"warned": True}, "any other alert": {"alert": alert("speedTooLow")},
            "an alert of no name": {"alert": alert("").__class__(text1="x")},
            "not steering": {"steering": False}, "the setting off": {"on": False}}
    for cut, kw in cuts.items():
      for name, (s, sm) in self.states().items():
        assert s.run(sm, DT, **kw) == [(None, 0.0, False)], f"{name}, {cut}"
        assert s.s.edge(0) == s.s.edge(1) == 0.0
        assert not any(r[0] for r in s.run(sm, 0.5, **kw)), f"{name}, {cut}: and it stays away"

  def test_after_the_alert_it_comes_back_without_an_old_flash(self):
    s = Sign()
    s.run(BLOCKED, 1.0)
    s.run(NUDGED, 0.1)
    s.run(NUDGED, 0.1, warned=True)
    rows = s.run(NUDGED, 1.0)
    assert rows[-1][:2] == ("right", 1.0) and not any(r[2] for r in rows)
    # a nudge that is first refused while the alert is up: no flash, then or later (nor a chime, lane_block_alert.py)
    s = Sign()
    s.run(BLOCKED, 1.0, warned=True)
    s.run(NUDGED, 0.2, warned=True)
    assert not any(r[2] for r in s.run(NUDGED, 1.0))

  def test_the_lane_changes_own_alerts_and_those_drawn_as_nothing_leave_it(self):
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_settings as HS
    for kind in ("preLaneChangeLeft", "preLaneChangeRight", "laneChange"):
      s = Sign()
      assert s.run(BLOCKED, 1.0, alert=alert(kind))[-1][1] == 1.0, kind
    old, HS.hud_settings.settings, next_ = HS.hud_settings.settings, HS.ALL_ON, HS.hud_settings._next
    HS.hud_settings._next = float("inf")
    try:
      for a in (alert("speedLimitPreActive", text="Press - to confirm speed limit"), alert("speedLimitChanged", text="Set speed changed")):
        s = Sign()
        assert s.run(BLOCKED, 1.0, alert=a)[-1][1] == 1.0
        assert any(r[2] for r in s.run(NUDGED, 0.5, alert=a)), "a refused nudge flashes it, but has no chime (test_lane_block_alert.py)"
    finally:
      HS.hud_settings.settings, HS.hud_settings._next = old, next_

  def test_a_view_not_drawn_for_a_while_shows_no_old_sign(self):
    s = Sign()
    s.run(BLOCKED, 0.3)
    s.t += 0.6
    assert not any(r[0] for r in s.run(OFF, 0.5))

  def test_the_road_edge_it_speaks_of(self):
    for side, i in ((LCD.left, 0), (LCD.right, 1)):
      s = Sign()
      s.run(FakeSM(side=side, edge=True), 1.0)
      assert s.s.edge(i) == 1.0 and s.s.edge(1 - i) == 0.0
      s = Sign()
      s.run(FakeSM(side=side, car=True), 1.0)
      assert s.s.edge(0) == s.s.edge(1) == 0.0, "'car' is not about the edge"


class TestRoadEdgeLines(OpenpilotTestCase):
  STOCK = (1, 2, 3, 4)

  def setUp(self):
    super().setUp()
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_settings as HS
    self.reader, self.was, self.settings = HS.hud_settings, (HS.hud_settings.settings, HS.hud_settings._next), HS
    self.reader.settings, self.reader._next = HS.ALL_ON, float("inf")

  def tearDown(self):
    self.reader.settings, self.reader._next = self.was
    super().tearDown()

  def colors(self, steps, sign=None, i=1, visible=1.0):
    """steps = [(the lane line's probability, the edge's std, seconds)]: the edge's color on each frame, (r, g, b, a)"""
    import raylib_nb as rl
    from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_road_edge import RoadEdgeLines
    lines, rows = RoadEdgeLines(), []
    lines.sign = sign
    r = SimpleNamespace(_visible=visible, _get_ll_color=lambda p, adjacent, left: rl.Color(0, 255, 64, int(min(p, 0.7) * 255)))
    for prob, std, seconds in steps:
      r._lane_line_probs, r._road_edge_stds = np.array([0.5, prob, prob, 0.5]), np.array([std, std])
      for _ in range(round(seconds / DT)):
        c = lines.color(r, i, rl.Color(*self.STOCK))
        rows.append((c.r, c.g, c.b, c.a))
    return rows

  def sign(self, side=LCD.right, lit=False, **kw):
    s = Sign()
    s.run(FakeSM(side=side, **(kw or {"edge": True})), 1.0)
    if lit:
      s.run(FakeSM(side=side, edge=True, refused=True), 0.05)
    return s.s

  def test_the_setting_off_is_upstreams_drawing(self):
    self.reader.settings = self.settings.ALL_OFF
    assert set(self.colors([(0.9, 0.2, 0.2), (0.1, 0.2, 0.2)], self.sign())) == {self.STOCK}

  def test_none_while_the_lane_line_is_seen(self):
    assert {c[3] for c in self.colors([(0.9, 0.0, 1.0), (0.55, 0.3, 1.0), (0.1, 1.0, 1.0)])} == {0}

  def test_green_where_it_stands_in_for_the_lane_line(self):
    c = self.colors([(0.1, 0.2, 2.0)])[-1]
    assert c[:3] == (0, 255, 64) and 170 <= c[3] <= 179, f"as strong as upstream's {c}"
    c = self.colors([(0.1, 0.6, 2.0)])[-1]
    assert 95 <= c[3] <= 102, "an edge the model is less sure of is fainter, as upstream's"

  def test_it_comes_and_goes_softly(self):
    # the lane line gone from one message to the next and back, and an edge the model loses for a frame
    a = [c[3] for c in self.colors([(0.9, 0.2, 0.5), (0.1, 0.2, 1.0), (0.1, 1.0, 0.05), (0.1, 0.2, 0.5), (0.9, 0.2, 2.5)])]
    assert max(a) > 170 and a[-1] <= 2 and max(abs(y - x) for x, y in itertools.pairwise(a)) <= 15, a
    dip = a[90:96]
    assert min(dip) > 140, f"one lost message does not blink it {dip}"

  def test_a_number_the_model_could_not_give(self):
    """NaN for the lane line: as a line the model sees, which is what upstream's 'line < 0.25' makes of it. For the edge: an edge
    it does not see. It never raises, and the next good message draws as ever: nothing of it stays in the filter."""
    nan, inf = float("nan"), float("inf")
    normal = self.colors([(0.1, 0.2, 2.0)])[-1]
    assert normal[3] > 170
    for bad, as_ in (((nan, 0.2), (0.9, 0.2)), ((0.1, nan), (0.1, 1.0)), ((nan, nan), (0.9, 1.0)), ((inf, 0.2), (0.9, 0.2)),
                     ((-inf, 0.2), (0.1, 0.2)), ((0.1, inf), (0.1, 1.0)), ((0.1, -inf), (0.1, 0.0))):
      for i in (0, 1):
        rows, same = (self.colors([(*x, 0.3), (0.1, 0.2, 2.0), (*x, 0.3), (0.1, 0.2, 2.0)], i=i) for x in (bad, as_))
        assert rows == same, f"{bad} is drawn as {as_}"
        assert rows[-1] == rows[137] == normal, f"{bad}: the next good message {rows[-1]}"
      assert self.colors([(*bad, 0.3)], self.sign()) == self.colors([(*as_, 0.3)], self.sign()), bad

  def test_white_while_the_sign_says_edge_and_orange_with_its_flashes(self):
    steps = [(0.9, 0.2, 0.3)]
    white = self.colors(steps, self.sign())[-1]
    assert white == (255, 255, 255, round(0.78 * 255)), white
    assert self.colors(steps, self.sign(lit=True))[-1] == (255, 115, 0, round(0.78 * 255))
    assert self.colors(steps, self.sign(side=LCD.left))[-1][3] == 0, "the other side's edge is not meant"
    assert self.colors(steps, self.sign(car=True))[-1][3] == 0
    assert self.colors([(0.1, 0.2, 1.0)], self.sign())[-1] == white, "also where the green one is"
    assert self.colors(steps, self.sign(), visible=0.5)[-1][3] == round(0.39 * 255), "it fades with the road"

  def test_green_and_white_cross_without_a_hole(self):
    s = Sign()
    s.run(BLOCKED, 0.1)   # half way in
    c = self.colors([(0.1, 0.2, 1.5)], s.s)[-1]
    assert 0 < c[0] < 255 and c[1] == 255 and c[3] > 170, c


class TestHooks(OpenpilotTestCase):
  def test_the_wheel_knows_of_the_warning_before_the_sign_is_drawn(self):
    """The order the same-frame rule hangs on: the road view says what the wheel has to warn of, then the HUD decides about the
    sign, then the wheel is drawn."""
    src = ROAD_VIEW.read_text(encoding="utf-8")
    onroad = src[src.index("    self._switch_stream_if_needed(ui_state.sm)\n"):src.index("  def _render_offroad_text")]
    order = ["self._hud_renderer.set_wheel_critical_icon(", "hud_alerts.before_alerts(", "self._hud_renderer.render(self._content_rect)",
             "self._render_left_panel(show_navigation)"]
    at = [onroad.index(x) for x in order]
    assert at == sorted(at) and all(onroad.count(x) == 1 for x in order)

  def test_little_of_it_is_in_upstreams_model_renderer(self):
    lines = MODEL_RENDERER.read_text(encoding="utf-8").splitlines()
    ours = [ln for ln in lines if "road_edge_lines" in ln or "hud_road_edge" in ln]
    assert len(ours) == 3 and all("# FORK(HUD)" in ln for ln in ours), ours

  def test_the_lane_change_arrow_takes_its_side_from_the_model(self):
    src = ALERTS.read_text(encoding="utf-8")
    helper = src[src.index("  def _icon_helper"):src.index("  def _render(self")]
    lc = helper[helper.index("elif event_name == 'laneChange':"):helper.index("elif event_name == 'laneChangeBlocked':")]
    assert "# FORK(HUD)" in lc and "meta.laneChangeDirection" in lc and "else self._last_icon_side" in lc


# ------------------------------------------------------------------------------------------- the real view
CHILD = ROAD_CHILD.split("\nV60 = dict(", maxsplit=1)[0] + r'''
import types
from openpilot.cereal import custom, log
import openpilot.selfdrive.ui.mici.onroad.alert_renderer as ar_mod
ar_mod.time = types.SimpleNamespace(monotonic=lambda: clock["t"])   # the turn-signal arrow's blink on the same clock
rl.set_target_fps(0)   # the clock is the test's: no waiting for 60 frames a second
LCS, LCD = log.LaneChangeState, log.LaneChangeDirection
DT = 1 / 60
SIGN_OFF = {**ON, HS.PARAM_LANE_BLOCK: False}
PANEL, WHEEL, TAB, TAB_MAP = (0, 174, 72, 240), (0, 174, 72, 240), (470, 148, 536, 240), (209, 148, 275, 240)
PATCH = (10, 174, 82, 240)
STEER_LEFT = ("preLaneChangeLeft/warning", "Steer Left", "Confirm Lane Change", "mid", "normal")
STEER_RIGHT = ("preLaneChangeRight/warning", "Steer Right", "Confirm Lane Change", "mid", "normal")
CHANGING = ("laneChange/warning", "Changing Lanes", "", "small", "normal")
ROAD_EDGE = ("laneChangeRoadEdge/warning", "Lane Change Unavailable: Road Edge", "", "small", "userPrompt")
BASE = dict(v=60 / KPH, limit=60, set_kph=60, face=True)


def lane(lc=None, side="right", edge=False, car=False, refused=False, blinker=None, sure=True):
  """After scene() and road(): a lane change's messages. sure: how sure the model is of itself, so how high the ball is."""
  left = side == "left"
  meta = sm["modelV2"].meta
  meta.laneChangeState = {None: LCS.off, "pre": LCS.preLaneChange, "starting": LCS.laneChangeStarting}[lc]
  meta.laneChangeDirection = LCD.none if lc is None else (LCD.left if left else LCD.right)
  p = 0.05 if sure else 0.9
  meta.disengagePredictions.brakeDisengageProbs = meta.disengagePredictions.steerOverrideProbs = [p] * 6
  cs = sm["carState"]
  blink = (lc is not None) if blinker is None else blinker
  cs.leftBlinker, cs.rightBlinker, cs.leftBlindspot, cs.rightBlindspot = blink and left, blink and not left, car and left, car and not left

  def md(d):
    d.leftLaneChangeEdgeBlock, d.rightLaneChangeEdgeBlock, d.laneChangeNudgeRefused = edge and left, edge and not left, refused
  put("modelDataV2SP", md)


class Drive:
  """One view, driven frame by frame: at the screen's 60 Hz, or 20 where nothing but time has to pass."""
  def __init__(self, params=ON, nav=False, status="ENGAGED", stock_edges=False, no_sign=False):
    ui_state.params.v = dict(params)
    HS.hud_settings.get(force=True)
    ui_state.status = UIStatus[status]
    self.view, self.nav = AugmentedRoadView(), nav
    self.view.set_rect(rect)
    self.hr = self.view._hud_renderer
    self.t = clock["t"] = 100.0
    ui_state.navigation_enabled = ui_state.nav_destination_set = nav
    if no_sign:
      self.hr.lane_sign.update = lambda *a, **k: None
    self.view._confidence_ball._confidence_filter.x = 1.0   # as after a while, not rising through red from the bottom
    if stock_edges:
      self.view._model_renderer.road_edge_lines.color = lambda r, i, stock: stock

  def say(self, scene_=None, road_=None, **lane_):
    scene(**{**BASE, **(scene_ or {})})
    road(**{"v0": 16.0, **(road_ or {})})
    lane(**lane_)
    return self

  def go(self, seconds=DT, each=None, fps=60):
    rows = []
    for _ in range(max(1, round(seconds * fps))):
      self.t += 1 / fps
      clock["t"] = self.t
      frame_once(self.view, "sign")
      if each is not None:
        rows.append(each(self))
    return rows

  def see(self, name=None):
    a = grab()
    if name:
      save(a, "sign_" + name)
    return a

  def done(self):
    self.view.close()
    ui_state.navigation_enabled = ui_state.nav_destination_set = False
    ui_state.status = UIStatus.ENGAGED


def off_by(a, b, where):
  return int(np.abs(box(a, *where) - box(b, *where)).max())


def wheel_off(a, ref, where=(0, 174, 72, 240)):
  """How far the wheel in a is from the one in ref, over ref's orange pixels (beside the map the road shows through it)."""
  p, q = box(a, *where), box(ref, *where)
  m = (q[..., 0] >= 250) & (q[..., 2] < 0.6 * q[..., 0])
  assert m.sum() > 600, int(m.sum())
  return int(np.abs(p - q).max(axis=2)[m].max())


def px(a, b, outside=()):
  d = np.abs(a - b).max(axis=2) > 0
  for x0, y0, x1, y1 in outside:
    d[y0:y1, x0:x1] = False
  return int(d.sum())


def orange(a, where=(0, 0, W, H)):
  """The sign's, the wheel's and the edge line's warning color, also where that line lets the road through."""
  p = box(a, *where)
  r, g, b = p[..., 0], p[..., 1], p[..., 2]
  return int(((r > 110) & (g > 0.3 * r) & (g < 0.62 * r) & (b < 0.3 * r)).sum())


out = {}
BLOCK = {side: dict(lc="pre", side=side, edge=True) for side in ("left", "right")}

# ---- 1. the wheel a warning that has been up for a while has: the reference, in the panel, and beside the map
_settled = {}


def settled(alert, status="ENGAGED", nav=False):
  if (alert, status, nav) not in _settled:
    d = Drive(nav=nav, status=status).say(dict(alert=alert), lc=None)
    d.go(4.5, fps=20)
    _settled[alert, status, nav] = d.see()
    d.done()
  return _settled[alert, status, nav]


orange_wheel = settled(SATURATED)
out["reference"] = [orange(orange_wheel, WHEEL), orange(settled(None), WHEEL)]

# ---- 2. every alert selfdrived has, on a frame in the middle of the first flash, hands on the wheel
from openpilot.selfdrive.selfdrived.events import EVENTS, Alert, ET
from openpilot.sunnypilot.selfdrive.selfdrived.events import EVENTS_SP
from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import DM_ALERTS, UNCOLORED_ALERTS
from opendbc.car.structs import car as car_st
NAMES = {v: k for k, v in log.OnroadEvent.EventName.schema.enumerants.items()}, {v: k for k, v in custom.OnroadEventSP.EventName.schema.enumerants.items()}
alerts = {}
for table, names in zip((EVENTS, EVENTS_SP), NAMES, strict=True):
  for e, types_ in table.items():
    for et, al in types_.items():
      if not isinstance(al, Alert):
        try:
          al = al(ui_state.CP, sm["carState"], sm, True, 0, log.LongitudinalPersonality.standard)
        except Exception:
          continue
      if al.alert_size == log.SelfdriveState.AlertSize.none:
        continue
      name = names[int(e)]
      if name in ("laneChangeBlocked", "laneChangeRoadEdge", "preLaneChangeLeft", "preLaneChangeRight", "laneChange"):
        continue   # the lane change's own
      alerts[f"{name}/{et}"] = (f"{name}/{et}", al.alert_text_1, al.alert_text_2, al.alert_size, al.alert_status, al.visual_alert)


def warns(a):
  """What augmented_road_view colors the wheel for."""
  st, event = a[4], a[0].split("/")[0]
  return event not in UNCOLORED_ALERTS and event not in DM_ALERTS and \
    (int(st) != 0 or int(a[5]) == int(car_st.CarControl.HUDControl.VisualAlert.steerRequired))


def hit(d, status, alert, name=None, say=None):
  """One frame with the alert, from whatever the sign is at: how far the wheel is from the settled orange one, the sign's side."""
  before = d.hr.lane_sign.side(), round(d.hr.lane_sign.alpha, 2), d.hr.lane_sign.lit
  ui_state.status = UIStatus[status]
  d.say(dict(alert=alert, enabled=status != "DISENGAGED"), **(say or {}))
  d.go()
  a = d.see(name)
  return before, a, d.hr.lane_sign.side()


d = Drive(status="OVERRIDE")
every = {}
for name, al in alerts.items():
  d.say(None, **BLOCK["left"]).go(0.3, fps=20)
  d.say(None, **BLOCK["left"], refused=True).go(0.05, fps=20)
  before, a, side = hit(d, "OVERRIDE", al, say=dict(BLOCK["left"], refused=True))
  every[name] = dict(before=before, side=side, warns=warns(al), wheel=wheel_off(a, orange_wheel), orange=orange(a, WHEEL),
                     drawn=not hud_alerts.frees_top_icons(ar_mod.get_alert(sm)))
  # the next one on a screen that has long forgotten this one
  ui_state.status = UIStatus.OVERRIDE
  d.view._alert_renderer._prev_alert, d.view._alert_renderer._alpha_filter.x, d.hr._wheel_critical_filter.x = None, 0.0, 0.0
  d.say(None, lc=None).go(0.1, fps=20)
d.done()
out["every"] = every

# ---- 3. some of them in every state of the sign, both sides, the map open too, every status
STATES = {"coming in": [(0.08, {})], "black, no sign yet": [(0.05, {})], "up": [(1.2, {})], "first flash": [(0.4, {}), (0.08, dict(refused=True))],
          "between": [(0.4, {}), (0.25, dict(refused=True))], "second flash": [(0.4, {}), (0.42, dict(refused=True))],
          "kept up": [(0.3, {}), (0.3, None)], "going out": [(1.2, {}), (0.1, None)]}
cases, pics = [], 0
for nav in (False, True):
  for side in ("left", "right"):
    for state, steps in STATES.items():
      for al, status in ((SATURATED, "OVERRIDE"), (CRITICAL, "DISENGAGED"), (FULL_PROMPT, "ENGAGED"), (STOPPED, "LAT_ONLY"), (DISENGAGE, "ENGAGED")):
        if nav and state not in ("up", "first flash", "between"):
          continue
        d = Drive(nav=nav, status="OVERRIDE").say(None, lc=None)
        d.go(1.0, fps=20)
        for seconds, lane_ in steps:
          last_lane = dict(lc=None) if lane_ is None else {**BLOCK[side], **lane_}
          d.say(None, **last_lane).go(seconds, fps=20 if seconds > 1 else 60)
        name = f"cut_{side}_{state.replace(' ', '_').replace(',', '')}{'_map' if nav else ''}_{al[0].split('/')[0]}"
        before, a, side_after = hit(d, status, al, name, last_lane)
        # the map closes for an alert that draws something: the wheel is in the panel then, else still in the map's column
        map_up = nav and al is STOPPED
        where = (20, 178, 72, 230) if map_up else WHEEL
        ref = settled(al, nav=True) if map_up else orange_wheel
        cases.append(dict(name=name, before=before, side=side_after, wheel=wheel_off(a, ref, where), orange=orange(a, where), colors=al is not DISENGAGE))
        d.done()
out["cases"] = cases

# ---- 4. where the sign is: left and right, 'edge' and 'car', by day and by night, without and with the map
places = {}
for word in ("edge", "car"):
  for side in ("left", "right"):
    for light, rgb in (("night", 0), ("day", 235)):
      for nav in (False, True):
        ground[0] = rl.Color(rgb, rgb, rgb, 255)
        kw = dict(lc="pre", side=side, **{word: True})
        imgs = []
        for no_sign in (False, True):
          d = Drive(nav=nav, no_sign=no_sign)
          d.view._model_renderer.road_edge_lines.sign = None   # the edge's line has its own test
          d.say(None, **kw).go(1.5, fps=20)
          imgs.append(d.see(f"{word}_{side}_{light}{'_map' if nav else ''}{'_without' if no_sign else ''}"))
          d.done()
        where = (PATCH if nav else PANEL) if side == "left" else (TAB_MAP if nav else TAB)
        on = imgs[0]
        places[f"{word} {side} {light}{' map' if nav else ''}"] = dict(
          outside=px(*imgs, [where]), inside=px(*imgs) - px(*imgs, [where]), orange=orange(on), white=count(on, where, "white"),
          green=count(on, where, "green"), img=box(on, *where)[16:, 16:-16].tolist() if nav is False else None)
ground[0] = rl.BLACK
for word in ("edge", "car"):
  for side in ("left", "right"):
    a, b = (places[f"{word} {side} {light}"].pop("img") for light in ("night", "day"))
    out[f"day_night {word} {side}"] = int(np.abs(np.array(a) - np.array(b)).max())
for p in places.values():
  p.pop("img", None)
out["places"] = places

# ---- 5. a refused nudge through the real view: the orange pixels per frame, in the sign and on the road
for side in ("left", "right"):
  d = Drive()
  rows = []
  where = PANEL if side == "left" else TAB
  look = lambda d: rows.append([orange(a := d.see(), where), orange(a) - orange(a, where), d.hr.lane_sign.lit])
  d.say(None, lc=None).go(1.0, fps=20)
  d.say(None, **BLOCK[side]).go(0.8, look)
  n = len(rows)
  d.say(None, **BLOCK[side], refused=True).go(0.1)
  d.see(f"flash_{side}")
  rows.append([orange(a := d.see(), where), orange(a) - orange(a, where), d.hr.lane_sign.lit])
  d.go(1.4, look)
  d.done()
  out[f"flash {side}"] = dict(before=rows[:n], after=rows[n:])

# ---- 6. 0.2 s and 7 s
for name, seconds in (("0.2 s", 0.2), ("7 s", 7.0)):
  for side in ("left", "right"):
    d, where = Drive(), (16, 180, 20, 212) if side == "left" else (519, 168, 522, 200)   # the wall
    d.say(None, lc=None).go(0.5)
    look = lambda d: int(np.median(box(d.see(), *where)))
    fps = 60 if seconds < 1 else 20
    rows = d.say(None, **BLOCK[side]).go(seconds, look, fps) + d.say(None, lc=None).go(2.0, look, fps)
    d.done()
    up = [False] + [v > 150 for v in rows]
    out[f"{name} {side}"] = [sum(b and not a for a, b in zip(up, up[1:], strict=False)), round(sum(up) / fps, 2)]

# ---- 7. with the rest of the HUD: nothing touches (frame_once's check_overlaps, each frame above too)
def meets(a, b):
  return a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5


rest = {}
ASK = dict(limit=50, set_kph=60, ask=(-1, 50), alert=CONFIRM)
COMING = dict(ahead=50, ahead_dist=180.0)
for nav in (False, True):
  for side in ("left", "right"):
    for name, sc in (("ask", ASK), ("coming", COMING), ("close follow", dict(cf=(True, True)))):
      d = Drive(nav=nav)
      d.say(sc, dict(lead_d=14.0), **BLOCK[side])
      d.go(0.2)
      max_up = d.hr._set_speed_alpha_filter.x > 0.5
      d.go(4.0, fps=20)   # past the MAX number's 2.5 s
      a = d.see(f"rest_{name.replace(' ', '_')}_{side}{'_map' if nav else ''}")
      col = 92 if nav else 72
      face, wheel = (col / 2 - 26, 8, col / 2 + 26, 66), (col / 2 - 26, 178, col / 2 + 26, 230)
      sign = (PATCH if nav else PANEL) if side == "left" else d.hr.lane_sign.tab
      others = {"face": face, **({"bar": d.hr.bar.rect} if d.hr.bar.rect else {}), **({"wheel": wheel} if side == "right" else {}),
                **({"ball": d.view._confidence_ball.hud_box} if d.view._confidence_ball.hud_box else {})}
      rest[f"{name} {side}{' map' if nav else ''}"] = dict(
        side=d.hr.lane_sign.side(), bar=d.hr.bar.item.kind if d.hr.bar.rect else None, max=max_up, mark=d.view._close_follow_mark.rect_drawn,
        ball="ball" in others, meets=[k for k, o in others.items() if meets(sign, o)], green=count(a, [int(v) for v in wheel], "green"),
        face=count(a, [int(v) for v in face], "white"))
      d.done()
out["rest"] = rest

# the patch and the new limit's box over it are one black column: no road between them
ground[0] = rl.Color(235, 235, 235, 255)
d = Drive(nav=True)
d.say(ASK, **BLOCK["left"]).go(4.0, fps=20)
a = d.see("joined_map_day")
d.done()
ground[0] = rl.BLACK
out["joined"] = [int(box(a, 10, 160, 12, 190).max()), int(box(a, 80, 160, 82, 190).max())]

# the ball: it makes way for the tab only low in its strip, and is back once it is well clear
d = Drive()
ball = {}
for name, sure, lane_ in (("high", True, BLOCK["right"]), ("low", False, BLOCK["right"]), ("left sign", False, BLOCK["left"]), ("back", True, BLOCK["right"])):
  d.say(None, sure=sure, **lane_).go(6.0, fps=20)
  ball[name] = d.view._confidence_ball.hud_box is not None
  a = d.see(f"ball_{name.replace(' ', '_')}")
d.say(None, sure=False, lc=None).go(6.0, fps=20)
ball["low, no sign"] = d.view._confidence_ball.hud_box is not None
d.done()
out["ball"] = ball

# ---- 8. without a block: the screen without the sign, pixel for pixel; and the setting off: upstream's, edges and all
same_ = {}
for name, (sc, kw) in {"cruise": ({}, {}), "steer left": (dict(alert=STEER_LEFT), dict(lc="pre", side="left")),
                       "steer right": (dict(alert=STEER_RIGHT), dict(lc="pre")), "changing": (dict(alert=CHANGING), dict(lc="starting")),
                       "edge, no blinker": ({}, dict(edge=True)), "car, no blinker": ({}, dict(car=True))}.items():
  imgs = []
  for no_sign in (False, True):
    d = Drive(no_sign=no_sign)
    d.say(sc, **kw).go(1.5, fps=20)
    imgs.append(d.see())
    d.done()
  same_[name] = px(*imgs)
for name, al in (("setting off", ROAD_EDGE), ("setting off, refused", ROAD_EDGE)):
  imgs = []
  for stock in (False, True):
    d = Drive(params=SIGN_OFF, no_sign=stock, stock_edges=stock)
    d.say(dict(alert=al), **BLOCK["left"], refused="refused" in name).go(1.5, fps=20)
    imgs.append(d.see(None if stock else name.replace(", ", "_").replace(" ", "_")))
    d.done()
  same_[name] = px(*imgs)
out["same"] = same_

# 'steer right' takes over when the change is allowed; the sign goes and the wheel was there all along
d = Drive()
d.say(None, **BLOCK["left"]).go(2.0, fps=20)
d.say(dict(alert=STEER_LEFT), lc="pre", side="left").go(0.1)
first = d.hr.lane_sign.side()
d.go(0.5)
out["allowed"] = [first, d.hr.lane_sign.side(), count(d.see("allowed"), WHEEL, "green")]
d.done()

# ---- 9. parked with the sign up: the panel shows the wheel, not an old sign
d = Drive()
d.say(None, **BLOCK["left"]).go(1.0)
ui_state.started = False
d.go(0.1)
a = d.see("parked")
ui_state.started, ui_state.status = True, UIStatus.ENGAGED
d.done()
d = Drive(no_sign=True)
d.say(None, lc=None).go(1.0)
ui_state.started = False
d.go(0.1)
b = d.see()
ui_state.started = True
d.done()
out["parked"] = off_by(a, b, WHEEL)

# ---- 10. the road edges: what of the picture is theirs, by the same frame without them
def edges(name, road_=None, params=ON, **lane_):
  imgs = []
  for without in (False, True):
    d = Drive(params=params)
    if without:
      m = d.view._model_renderer
      draw = m._draw_lane_lines
      def no_edges(m=m, draw=draw):
        kept, m._road_edges = m._road_edges, []
        draw()
        m._road_edges = kept
      m._draw_lane_lines = no_edges
      d.hr.lane_sign.draw_tab = lambda r, d=d: None   # (the tab lies over the end of the right one)
    else:
      d.hr.lane_sign.draw_tab = lambda r, d=d: None
    d.say(None, road_, **lane_).go(3.0, fps=20)
    imgs.append(d.see(None if without else "edges_" + name))
    d.done()
  a, b = imgs
  diff = np.abs(a - b).max(axis=2) > 8
  diff[:, :72] = False
  found = {}
  for side, part in (("left", diff[:, :304]), ("right", diff[:, 304:])):
    im = a[:, :304] if side == "left" else a[:, 304:]
    found[side] = [int(part.sum()), [int(v) for v in np.median(im[part], axis=0)] if part.sum() else None]
  return found


out["edges"] = {
  "driving": edges("driving"), "line not seen": edges("line_not_seen", dict(lines=0.1)),
  "line NaN": edges("line_nan", dict(lines=float("nan"))), "setting off, line NaN": edges("setting_off_line_nan", dict(lines=float("nan")), params=SIGN_OFF),
  "refused left": edges("refused_left", **BLOCK["left"]), "refused right": edges("refused_right", **BLOCK["right"]),
  "car right": edges("car_right", lc="pre", car=True), "setting off": edges("setting_off", params=SIGN_OFF),
  "setting off, line not seen": edges("setting_off_line_not_seen", dict(lines=0.1), params=SIGN_OFF)}
out["overlaps"] = overlaps
print("RESULT " + json.dumps(out), flush=True)
'''


class TestLaneBlockRender(OpenpilotTestCase):
  r: dict = {}
  stdout = stderr = ""
  returncode = -1

  @classmethod
  def setup_class(cls):
    cls.r, cls.stdout, cls.stderr, cls.returncode = run_child(CHILD)

  def setUp(self):
    super().setUp()
    if "INIT_OK" not in self.stdout:
      self.skipTest(f"no headless raylib window here: {self.stderr[-300:]}")
    assert self.returncode == 0 and self.r, self.stderr[-3000:]

  # the wheel comes first
  def test_SAFETY_every_warning_has_the_orange_wheel_back_on_its_first_frame_mid_flash(self):
    settled, none = self.r["reference"]
    assert settled > 600 and none == 0, self.r["reference"]
    every = self.r["every"]
    warn = {k: v for k, v in every.items() if v["warns"]}
    assert len(warn) > 50 and len(every) - len(warn) > 50, (len(warn), len(every))
    for name, v in every.items():
      assert v["before"] == ["left", 1.0, True], f"{name}: the sign was up and lit {v}"
      if v["warns"]:
        assert v["side"] is None and v["wheel"] <= 2, f"{name}: the orange wheel, at once {v}"
      elif v["drawn"]:
        assert v["side"] is None and v["orange"] == 0, f"{name}: the wheel, without a warning {v}"
      else:
        assert v["side"] == "left", f"{name}: nothing is drawn for it, so the sign stays {v}"
    for name in ("steerSaturated/warning", "controlsMismatchLateral/immediateDisable", "manualRestart/warning", "fcw/permanent"):
      assert name in warn, name

  def test_SAFETY_in_every_state_of_the_sign_on_both_sides_and_beside_the_map(self):
    cases = self.r["cases"]
    assert len(cases) == (8 + 3) * 2 * 5
    for c in cases:
      assert c["before"][0] is not None and c["side"] is None, c
      if c["colors"]:
        assert c["orange"] > 500 and c["wheel"] <= 2, c
      else:
        assert c["orange"] == 0, c

  def test_parked_it_is_the_wheel(self):
    assert self.r["parked"] == 0

  # where it is, and what it looks like
  def test_the_sign_is_in_its_place_and_nowhere_else(self):
    places = self.r["places"]
    assert len(places) == 16
    for name, p in places.items():
      assert p["outside"] == 0 and p["inside"] > 800 and p["white"] > 150, f"{name}: {p}"
      assert p["orange"] == 0, f"{name}: no orange {p}"
      assert p["green"] == 0 or "right" in name, f"{name}: no wheel under it (on the right a lane line passes the tab's round corner) {p}"

  def test_it_looks_the_same_by_day_and_by_night(self):
    for word in ("edge", "car"):
      for side in ("left", "right"):
        assert self.r[f"day_night {word} {side}"] == 0, (word, side)

  def test_a_refused_nudge_flashes_the_wall_and_the_edge_twice_in_orange(self):
    for side in ("left", "right"):
      f = self.r[f"flash {side}"]
      assert all(w == r == 0 and not lit for w, r, lit in f["before"]), f"{side}: nothing orange before {f['before']}"
      wall = [w > 100 for w, _, _ in f["after"]]
      assert [w for w, _, _ in f["after"]][0] > 100 and all((w > 100) == lit and (w > 100 or w == 0) for w, _, lit in f["after"]), f
      assert sum(b and not a for a, b in itertools.pairwise(wall)) == 1 and sum(wall) < 24, f"{side}: two flashes {wall}"
      edge = [r > 50 for _, r, _ in f["after"]]
      assert edge[1:] == wall[:-1], f"{side}: the road edge with it, a frame later {f['after']}"

  def test_0_2_s_and_7_s_come_once_and_go_once(self):
    for side in ("left", "right"):
      times, seconds = self.r[f"0.2 s {side}"]
      assert times == 1 and 0.8 < seconds < 1.3, self.r[f"0.2 s {side}"]
      times, seconds = self.r[f"7 s {side}"]
      assert times == 1 and 6.7 < seconds < 7.3, self.r[f"7 s {side}"]

  def test_when_the_change_is_allowed_the_wheel_is_back(self):
    first, then, green = self.r["allowed"]
    assert first == "left" and then is None and green > 500, self.r["allowed"]

  # with the rest of the screen
  def test_it_touches_nothing(self):
    assert self.r["overlaps"] == {}, self.r["overlaps"]
    for name, r in self.r["rest"].items():
      assert r["side"] is not None and r["meets"] == [], f"{name}: {r}"
      assert r["face"] > 150 or ("map" in name and r["max"]), f"{name}: the face, or beside the map the MAX number in its place {r}"
      if "right" in name:
        assert r["green"] > 500, f"{name}: the wheel {r}"
      if name.startswith(("ask", "coming")):
        assert r["bar"] == name.split()[0].replace("coming", "ahead"), f"{name}: the new limit's box beside it {r}"
      assert r["max"] == (not name.startswith("ask") or "map" not in name), f"{name}: the MAX number stays {r}"
      assert r["ball"] == ("map" not in name), f"{name}: and the ball {r}"
      if name == "close follow right":
        assert r["mark"] is None, "close follow's mark is where the tab is"

  def test_beside_the_map_sign_and_limit_are_one_black_column(self):
    assert max(self.r["joined"]) <= 2, self.r["joined"]

  def test_the_ball_makes_way_only_where_the_tab_is(self):
    assert self.r["ball"] == {"high": True, "low": False, "left sign": True, "back": True, "low, no sign": True}

  def test_without_a_block_it_changes_nothing_and_off_is_upstreams(self):
    assert self.r["same"] == dict.fromkeys(self.r["same"], 0) and len(self.r["same"]) == 8, self.r["same"]

  # the road edges
  def test_the_road_edges(self):
    e = self.r["edges"]
    assert e["driving"] == {"left": [0, None], "right": [0, None]}, "none in normal driving"
    assert e["car right"] == {"left": [0, None], "right": [0, None]}
    # no number for the lane line: no green edge, as upstream, whose edge is the white one then
    assert e["line NaN"] == e["driving"] and e["setting off, line NaN"] == e["setting off"], (e["line NaN"], e["setting off, line NaN"])
    for side in ("left", "right"):
      n, (r, g, b) = e["line not seen"][side]
      assert n > 100 and g > 2 * r and g > 2 * b, f"green where it stands in {e['line not seen']}"
      n, (r, g, b) = e[f"refused {side}"][side]
      assert n > 100 and r == g == b and r > 120, f"white on the refused side {e[f'refused {side}']}"
      assert e[f"refused {side}"]["right" if side == "left" else "left"][0] == 0, "on that side only"
      assert e["setting off"][side][0] > 100 and len(set(e["setting off"][side][1])) == 1, "upstream's white one"
      assert e["setting off, line not seen"][side][1][1] > 2 * e["setting off, line not seen"][side][1][0]
