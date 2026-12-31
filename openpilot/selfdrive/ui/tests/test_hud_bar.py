"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HUD): the middle of the comma 4's black side panel (hud_bar.py): a new speed limit with the key that takes it, and the
curve. What decides it (bar_item, on real messages), and how it is drawn, state by state and through whole drives, on the
real AugmentedRoadView in a headless raylib window (the harness of test_hud_render.py):

  * the order: the question, the press held for the sign, the curve, the limit on its way - one at a time, or nothing;
  * every state in km/h and mph, with two and three digits: all of it inside the panel's middle, clear of the face and the
    wheel, the road untouched, and with the settings off the stock screen, pixel for pixel;
  * the question's box and key, the tick, the line that runs out, the arrow that turns;
  * the number flashes on exactly the frames the planner's flashSpeed is not 0 - 0.4 s lit, 0.2 s a quarter as bright, lit
    first - and nothing else of it does;
  * it is gone on the frame it is over: taken - the frame the set speed is the number asked for, before the planner's next
    message says so - not taken, the other key, cruise off, the driver taking the speed over;
  * with upstream's distance bars, its speed dial or navigation in the place: the same drawing on a black patch, what was
    under it back once it is over; under navigation the question comes before the MAX number, anything else after it, and
    the map stays up with the alert of a question, of a changed set speed and of a stop, which draw nothing;
  * 'now' never blinks up between '50 m' and the box, which comes a plan later;
  * no number the planner has dropped, and a flash only together with the dash's: all on the same messages, with plannerd's own
    loop and controlsd on the other side.

Set HUD_RENDER_OUT=<dir> to keep the PNGs.
"""
from itertools import pairwise

from openpilot.common.parameterized import parameterized
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.sunnypilot.mici.onroad import hud_bar, hud_model as HM, hud_settings as HS
from openpilot.selfdrive.ui.sunnypilot.mici.onroad.hud_bar import AHEAD, ASK, CURVE, HELD, bar_item
from openpilot.selfdrive.ui.tests.test_hud_bend import FakeSM, STARTED
from openpilot.selfdrive.ui.tests.test_hud_render import CHILD as RENDER_CHILD, run_child
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Policy
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.tests.speed_limit_chain import Signs
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.tests.test_speed_limit_confirm_grace import GraceTestBase

KPH = 3.6
FAR = HM.Approach(limit=60, lower=True, dist=180.0, frac=0.5, held=False)
BEND = HM.CurveFrame(v=35 / KPH, left=True, num="35", unit="km/h")


def plan(ask=(0, 0), held=(0, 0), set_kph=80.0, enabled=True):
  sm = FakeSM()
  sm.put('carState').vCruiseCluster = set_kph
  sm.put('selfdriveState').enabled = enabled
  a = sm.put('longitudinalPlanSP').speedLimit.assist
  a.askKey, a.askTarget = ask
  a.armedLimit, a.armedTarget = held
  return sm


def item(sm, s=HS.ALL_ON, approach=None, curve=None, is_metric=True):
  return bar_item(sm, s, approach, curve, started=STARTED, is_metric=is_metric)


def settings(**kw):
  return HS.HudSettings(**{**dict.fromkeys(HS.FIELDS.values(), False), **kw})


class TestBarItem(OpenpilotTestCase):
  def test_one_thing_at_a_time_in_this_order(self):
    ask, held = (-1, 60), (60, 60)
    for sm, approach, curve, want in ((plan(ask, held), FAR, BEND, ASK), (plan(ask), FAR, BEND, ASK), (plan(held=held), FAR, BEND, HELD),
                                      (plan(), FAR, BEND, CURVE), (plan(), FAR, None, AHEAD), (plan(), None, BEND, CURVE)):
      it = item(sm, approach=approach, curve=curve)
      assert it is not None and it.kind == want, f"{it} {want}"
    assert item(plan()) is None and item(FakeSM()) is None, "nothing to show, or no message yet: an empty panel"

  def test_the_question_says_the_key_and_the_speed_it_sets(self):
    it = item(plan(ask=(-1, 65)))   # a 60 with the driver's own offset of 5: what the press really sets
    assert it == hud_bar.BarItem(ASK, "65", up=False, still="80")
    it = item(plan(ask=(1, 110), set_kph=100))
    assert it == hud_bar.BarItem(ASK, "110", up=True, still="100")
    it = item(plan(held=(60, 65)))
    assert it == hud_bar.BarItem(HELD, "65", still="80"), "the press held: the same number, its key no longer asked for"

  def test_the_limit_on_its_way(self):
    self.addCleanup(setattr, ui_state, "is_metric", ui_state.is_metric)   # (upstream's rounding of a distance reads it)
    ui_state.is_metric = True
    assert item(plan(), approach=FAR) == hud_bar.BarItem(AHEAD, "60", up=False, text="180 m", frac=0.5)
    higher = HM.Approach(limit=110, lower=False, dist=30.0, frac=0.1, held=False)
    assert item(plan(), approach=higher) == hud_bar.BarItem(AHEAD, "110", up=True, text="now"), "the last 50 m, nothing asked: no line left"
    held = HM.Approach(limit=60, lower=True, dist=0.0, frac=0.0, held=True)
    assert item(plan(), approach=held).text == "now"

  def test_far_out_the_distance_goes_in_steps_of_50_m(self):
    self.addCleanup(setattr, ui_state, "is_metric", ui_state.is_metric)
    ui_state.is_metric = True

    def said(dist):
      return item(plan(), approach=HM.Approach(limit=60, lower=True, dist=dist, frac=0.5, held=False)).text
    assert [said(d) for d in (500, 476, 474, 340, 260, 226, 224, 200)] == ["500 m", "500 m", "450 m", "350 m", "250 m", "250 m", "200 m", "200 m"]
    assert [said(d) for d in (199, 194, 80, 51, 49)] == ["200 m", "190 m", "80 m", "50 m", "now"], "nearer, as before"
    run_down = [said(d / 10) for d in range(5000, 499, -1)]
    assert len(set(run_down)) == 7 + 15 == 1 + sum(a != b for a, b in pairwise(run_down)), "each once, and never one back"
    ui_state.is_metric = False
    assert item(plan(), approach=HM.Approach(limit=45, lower=True, dist=240.0, frac=0.5, held=False), is_metric=False).text == "800 ft"

  def test_gone_on_the_frame_the_set_speed_is_there(self):
    # card has set 60, the plan that arrived last still asks for it, or still holds the press: never 'still 60' above a 60
    for q in ({"ask": (-1, 60)}, {"held": (60, 60)}, {"ask": (-1, 60), "held": (60, 60)}):
      assert item(plan(**q, set_kph=60)) is None, q
      assert item(plan(**q, set_kph=60), approach=FAR, curve=BEND).kind == CURVE and item(plan(**q, set_kph=60), approach=FAR).kind == AHEAD
      assert item(plan(**q, set_kph=61)).still == "61", "one off is not there yet"
    assert item(plan(ask=(-1, 65), set_kph=65)) is None and item(plan(ask=(-1, 65), set_kph=60)).still == "60", "the number asked for, not the limit"
    for mph, want in ((45, None), (46, "46")):
      it = item(plan(ask=(-1, 45), set_kph=mph / HM.KM_TO_MILE), is_metric=False)
      assert (it.still if it else None) == want, "in the units it is shown in"

  def test_a_question_needs_openpilot_holding_a_speed(self):
    # cruise off, or the brake: the question and an early press are gone on the frame, the plain number may stay
    for kw in ({"enabled": False}, {"set_kph": 0.0}, {"set_kph": 255.0}):
      for q in ({"ask": (-1, 60)}, {"held": (60, 60)}):
        assert item(plan(**q, **kw)) is None, (q, kw)
        assert item(plan(**q, **kw), approach=FAR).kind == AHEAD
    for svc in ('longitudinalPlanSP', 'carState', 'selfdriveState'):
      sm = plan(ask=(-1, 60))
      sm.alive[svc] = False   # no longer arriving
      assert item(sm) is None, svc
      sm = plan(ask=(-1, 60))
      sm.recv_frame[svc] = STARTED - 1   # the last drive's
      assert item(sm) is None, svc
    for q in ({"ask": (-1, 0)}, {"ask": (0, 60)}, {"held": (0, 60)}):
      assert item(plan(**q)) is None, q

  def test_the_settings(self):
    ask, held = plan(ask=(-1, 60)), plan(held=(60, 60))
    for s in (settings(approaching_limit=True), settings(compact_limit=True)):
      # the coming limit off: nothing before the sign, but the box still asks at it (the full-screen question does not)
      assert item(ask, s).kind == ASK and item(held, s).kind == HELD, s
    for s in (settings(), settings(curve=True), HS.ALL_OFF):
      assert item(ask, s) is None and item(held, s) is None, s
    # the coming limit and the curve have their own settings where they are worked out
    now = {'started_frame': STARTED, 'now': 1.0, 'is_metric': True}
    assert HM.ApproachState().update(plan(), settings(compact_limit=True), speed_limit_mode_on=True, **now) is None
    assert HM.CurveState().update(plan(), settings(approaching_limit=True), **now) is None

  def test_miles(self):
    it = item(plan(ask=(-1, 45), set_kph=55 / HM.KM_TO_MILE), is_metric=False)
    assert (it.num, it.still) == ("45", "55")

  def test_what_flashes_is_the_planners(self):
    # on the real message: its flashSpeed, and nothing else in it
    a = plan(ask=(-1, 60)).put('longitudinalPlanSP').speedLimit.assist
    assert HM.flash_speed(None) == 0.0 and HM.flash_speed(a) == 0.0
    a.armedSpeed = 10.0
    assert HM.flash_speed(a) == 0.0
    a.armedSpeed, a.flashSpeed = 0.0, 16.5
    assert HM.flash_speed(a) == 16.5, "a question after the sign"

  def test_the_rhythm_is_the_dashs(self):
    assert [HM.arm_flash(0.05 * i) for i in range(24)] == ([1.0] * 8 + [0.25] * 4) * 2


class TestNowDelay(OpenpilotTestCase):
  """hud_model.NowDelay on a 60 Hz screen: (seconds, distance in m, None: no limit ahead) in, what is drawn out."""
  def run_down(self, dists, limit=60, metric=True, dt=1 / 60):
    d, out = HM.NowDelay(), []
    for i, m in enumerate(dists):
      lim, m = m if isinstance(m, tuple) else (limit, m)
      a = None if m is None else HM.Approach(limit=lim, lower=True, dist=m, frac=0.1, held=m == 0.0)
      out.append(d.update(a, 100.0 + i * dt, metric))
    return [None if a is None else (a.limit, a.dist) for a in out]

  def test_the_row_stays_until_now_has_lasted(self):
    got = self.run_down([51.0, 50.2, 49.9] + [49.0] * 20)
    assert got[:2] == [(60, 51.0), (60, 50.2)]
    assert got[2:14] == [(60, 50.2)] * 12, "0.2 s of '50 m': longer than the box can be behind"
    assert got[14:] == [(60, 49.0)] * 9, "nothing asked: 'now'"

  def test_a_limit_first_seen_that_close_starts_with_nothing(self):
    assert self.run_down([None] + [40.0] * 13) == [None] * 13 + [(60, 40.0)]
    # another number in the last 50 m: never the old one's row under it
    got = self.run_down([51.0] + [49.0] * 13 + [(50, 30.0)] * 13)
    assert got[13] == (60, 49.0) and got[14:26] == [None] * 12 and got[26] == (50, 30.0)

  def test_a_distance_again_and_gone(self):
    got = self.run_down([51.0, 49.0, 65.0, 49.0, None, 49.0])
    assert got == [(60, 51.0), (60, 51.0), (60, 65.0), (60, 65.0), None, None]

  def test_held_and_feet(self):
    assert self.run_down([51.0] + [0.0] * 13)[-2:] == [(60, 51.0), (60, 0.0)], "the look-ahead over, held: 'now' as well"
    assert self.run_down([31.0] * 3, metric=False) == [(60, 31.0)] * 3, "102 ft is a distance ..."
    assert self.run_down([31.0, 30.0], metric=False) == [(60, 31.0)] * 2, "... 98 ft is 'now'"


class Screen(Signs):
  """speed_limit_chain's drive, plannerd's own loop, with the screen's coming limit on it: the plan it sent last, the same
  map message and carState. told: (t, the screen's 'now' limit, the planner's). shown: (t, the set speed, the number asked
  for or a press is held for by the plan the screen has, the side panel): that plan reaches the screen SCREEN_LATE ticks
  later than card, which has set the speed by it already. flashes: (t, what the side panel shows, the speed in it that
  flashes, km/h, 0 steady)."""
  CAR_CONTROLLER = False
  SCREEN_LATE = 3

  def __init__(self, *a, **kw):
    super().__init__(*a, **kw)
    self.approach, self.told, self.shown, self.flashes = HM.ApproachState(), [], [], []

  def _one(self):
    super()._one()
    sm = FakeSM()
    for svc, m in (('longitudinalPlanSP', self._plans[-1][2]), ('carState', self.cs), ('liveMapDataSP', self.plan_sm['liveMapDataSP'])):
      sm.put(svc)
      sm.data[svc] = m
    sm.recv_frame['liveMapDataSP'] = STARTED + self.plan_sm.recv_frame['liveMapDataSP']
    a = self.approach.update(sm, HS.ALL_ON, started_frame=STARTED, now=self.t, is_metric=True, speed_limit_mode_on=True)
    assert self.planner is not None
    self.told.append((self.t, a.limit if a is not None and HM.is_now(a, True) else 0, self.planner.sla.now_confirm.now_limit))
    sm.put('selfdriveState').enabled = True
    sm.data['longitudinalPlanSP'] = next(p for f, _, p in reversed(self._plans) if f + self.plan_lag + self.SCREEN_LATE < self.tick)
    assist = sm['longitudinalPlanSP'].speedLimit.assist
    it = item(sm, approach=a)
    self.shown.append((self.t, round(self.cs.vCruiseCluster), int(assist.askTarget if assist.askKey else assist.armedTarget), it))
    self.flashes.append((self.t, it and it.kind, round(HM.flash_speed(assist) * KPH)))


class TestWithThePlanner(GraceTestBase):
  def setup_method(self):
    super().openpilot_setup_method()
    self.params.put("SpeedLimitPolicy", int(Policy.map_data_only), block=True)

  def drive(self, mocker, limits, ahead, **kw):
    d = Screen(mocker, 80, limits, ahead=ahead, **kw).run(14.)
    longest = n = 0
    for _, screen, planner in d.told:
      n = n + 1 if screen != planner else 0
      longest = max(longest, n)
    assert longest <= 2 * 5, f"never apart for more than two plans (10 ms each): {longest}"
    return d

  def test_a_limit_held_back_drops_another_announced_one(self, mocker):
    # announced 50 all the way, and then the map has 60 here: plannerd holds it back for a second (from 9 to 10) and has
    # dropped the 50. The screen used to go on saying '50 now' in that second
    d = self.drive(mocker, ((0, 80), (10, 60)), ((5, 9, 50),))
    assert {s for t, s, _ in d.told if 6. < t < 8.9} == {50}
    assert {s for t, s, _ in d.told if 9.1 < t < 14.} == {0}, "an empty panel until 60 is asked for"
    assert d.at(10.2).ask == (-1, 60)

  def test_and_with_the_next_one_already_announced(self, mocker):
    d = self.drive(mocker, ((0, 80), (10, 60)), ((5, 9, 60), (9, 14, 40)))
    assert {s for t, s, _ in d.told if 6. < t < 9.9} == {60}, "60 stays, held, until it is in force ..."
    assert {s for t, s, _ in d.told if 10.2 < t < 12.} == {40}, "... and only then is 40 the next"

  def test_a_press_for_the_wrong_number(self, mocker):
    d = self.drive(mocker, ((0, 80), (10, 60)), ((5, 9, 50),), keys=[(7, 7.1, '-')])
    assert d.at(8.5).armed == 50 and d.at(9.3).armed == 0, "dropped with it"
    assert {s for t, s, _ in d.told if 9.1 < t < 14.} == {0}

  def test_a_number_that_is_out_of_date_goes_at_once(self, mocker):
    # asked for 70, and the map says 100 from 9.0 on, which counts at 10: an empty panel in that second, on both
    d = self.drive(mocker, ((0, 80), (6, 70), (10, 100)), ())
    said = [(t, it and (it.kind, it.num, it.up)) for t, _, _, it in d.shown]
    assert {s for t, s in said if 6.2 < t < 9.} == {(ASK, "70", False)} and {s for t, s in said if 9.12 < t < 10.} == {None}
    assert {s for t, s in said if 10.1 < t < 13.9} == {(ASK, "100", True)}
    assert {f for t, _, f in d.flashes if 9.12 < t < 10.} == {0} == {x.flash for x in d.between(9.12, 10.)}

  @parameterized.expand([(11.0, ASK), (7.0, HELD)], names=["pressed", "kind"])
  def test_it_goes_on_the_frame_the_speed_is_set(self, mocker, pressed, kind):
    # pressed after the sign, and early. The screen has carState's new set speed before the plan that stops asking
    d = self.drive(mocker, ((0, 80), (10, 60)), ((5, 9, 60),), keys=[(pressed, pressed + 0.1, '-')])
    i = next(i for i, (_, kph, _, _) in enumerate(d.shown) if kph == 60)
    before, after = d.shown[i - 1], d.shown[i:]
    assert before[3].kind == kind and (before[3].num, before[3].still) == ("60", "80"), before
    assert [n for _, _, n, _ in after[:4]] == [60, 60, 60, 0], f"its plan still has it on those frames: {after[:4]}"
    assert all(it is None for _, _, _, it in after), "an empty panel from that frame on"
    assert all(it is None or it.num != it.still for _, _, _, it in d.shown)

  @parameterized.expand([(70., None, 60), (90., None, 0), (90., 7., 60)], names=["v_kph", "pressed", "flash"])
  def test_the_number_flashes_with_the_dash(self, mocker, v_kph, pressed, flash):
    # one drive, plannerd's loop, controlsd and the screen: an 80 set, a 60 coming. After the sign the number in the box and
    # the one on the dash flash together; more than 25 over the new limit neither does, and the box asks all the same; a
    # press held for the sign flashes on both at any speed. Steady on both while a press before the sign would be early
    d = self.drive(mocker, ((0, 80), (10, 60)), ((5, 9, 60),), v_kph=v_kph, keys=[(pressed, pressed + 0.1, '-')] if pressed else [])
    assert {(kind, f) for t, kind, f in d.flashes if 6. < t < (pressed or 9.8)} == {(ASK, 0)}
    assert {x.flash for x in d.between(6., pressed or 9.8)} == {0}
    a, b = (7.5, 9.8) if pressed else (10.3, 13.9)
    assert {(kind, f) for t, kind, f in d.flashes if a < t < b} == {(HELD if pressed else ASK, flash)}
    assert {x.flash for x in d.between(a, b)} == {flash}

  def test_what_the_map_has_here(self):
    def waiting(here, limit=80, valid=True, conv=KPH):
      sm = FakeSM()
      m = sm.put('liveMapDataSP')
      m.speedLimit, m.speedLimitValid = here / conv, valid
      return HM.waiting_limit(sm, STARTED, conv, limit)
    assert [waiting(60), waiting(80), waiting(60, valid=False), waiting(0), waiting(60, limit=0)] == [60, 0, 0, 0, 0]
    assert waiting(45, limit=55, conv=2.23694) == 45
    sm = FakeSM()
    assert HM.waiting_limit(sm, STARTED, KPH, 80) == 0, "no map message yet"


CHILD = RENDER_CHILD.split("\nout = {}\n")[0] + r'''
out, states, images = {}, {}, {}
V80, V60, V110 = dict(v=78 / KPH, limit=80, set_kph=80), dict(v=58 / KPH, limit=60, set_kph=60), dict(v=108 / KPH, limit=110, set_kph=110)
CURVE = dict(kph=37, confident=True)
LEFT = dict(v=45 / KPH, limit=60, curve=CURVE)
MPH = 1.609344
METRIC = {   # as many as the design has, each in km/h
  "nothing": dict(V80),
  "ahead": dict(V80, ahead=60, ahead_dist=200.0),                       # 80 -> 60: '180 m' after a second of travel
  "ahead_3": dict(V110, ahead=100, ahead_dist=330.0),                   # the M4: 110 -> 100
  "ahead_higher": dict(V60, ahead=80, ahead_dist=100.0),
  "ahead_higher_3": dict(V80, ahead=100, ahead_dist=250.0),
  "ahead_now": dict(V80, ahead=60, ahead_dist=40.0),                    # the last 50 m and no key asked for (cruise at 60, say)
  "early": dict(V80, ahead=60, ahead_dist=60.0, ask=(-1, 60)),          # the last 50 m: a press takes it early
  "early_plus": dict(V60, ahead=80, ahead_dist=60.0, ask=(1, 80)),
  "early_3": dict(V110, ahead=100, ahead_dist=60.0, ask=(-1, 100)),
  "held": dict(V80, ahead=60, ahead_dist=60.0, held=(60, 60), flash=60),   # pressed early
  "held_3": dict(V110, ahead=100, ahead_dist=60.0, held=(100, 100), flash=100),
  "asked": dict(V80, limit=60, ask=(-1, 60), flash=60),                 # the limit has begun
  "asked_plus": dict(V60, limit=80, ask=(1, 80), flash=80),
  "asked_3": dict(V110, limit=100, set_kph=130, ask=(-1, 110), flash=110),
  "asked_steady": dict(V80, limit=60, ask=(-1, 60)),                    # ... and the dash stays quiet (cruise just on)
  "cruise_just_on": dict(v=100 / KPH, limit=60, set_kph=105, ask=(-1, 60)),
  "curve_left": LEFT,
  "curve_right": dict(LEFT, curve=dict(CURVE, right=True)),
  "curve_45": dict(LEFT, v=60 / KPH, curve=dict(CURVE, kph=45)),        # the widest of two digits
  "curve_3": dict(V110, curve=dict(CURVE, kph=101)),
  "curve_and_ahead": dict(LEFT, ahead=50, ahead_dist=150.0),
  "curve_and_asked": dict(LEFT, limit=50, set_kph=60, ask=(-1, 50), flash=50),
  # never: further off than 15 s, dead reckoning in a tunnel, a limit the car read from a sign, standing still, a question
  # without openpilot holding a speed
  "far": dict(v=20.0, limit=80, ahead=60, ahead_dist=480.0),
  "tunnel": dict(V80, ahead=60, ahead_dist=200.0, nsw_state=4),
  "from_the_car": dict(V80, ahead=60, ahead_dist=200.0, source="car"),
  "standing": dict(V80, v=0.0, standstill=True, ahead=60, ahead_dist=200.0),
  "curve_standing": dict(LEFT, v=0.0, standstill=True),
  "cruise_off": dict(V80, limit=60, ask=(-1, 60), flash=60, enabled=False),
  "cruise_off_ahead": dict(V80, ahead=60, ahead_dist=200.0, enabled=False),   # a coming limit needs no engagement
}
IMPERIAL = {
  "mph_ahead": dict(v=52 * MPH / KPH, limit=55 * MPH, set_kph=55 * MPH, ahead=45 * MPH, ahead_dist=250.0),
  "mph_early": dict(v=52 * MPH / KPH, limit=55 * MPH, set_kph=55 * MPH, ahead=45 * MPH, ahead_dist=50.0, ask=(-1, 45)),
  "mph_held": dict(v=52 * MPH / KPH, limit=55 * MPH, set_kph=55 * MPH, held=(45, 45), flash=45 * MPH),
  "mph_asked": dict(v=30 * MPH / KPH, limit=45 * MPH, set_kph=30 * MPH, ask=(1, 45), flash=45 * MPH),
  "mph_curve": dict(LEFT, limit=40 * MPH),
}
UNDER = (0, 158, X0, 170)   # where the line that runs out is, and nothing else of a coming limit


def gaps(on):
  """The dark columns between the glyphs of the curve's figure, px, from the left."""
  xs = np.nonzero((box(on, 0, 139, X0, 170).max(axis=2) > 60).any(axis=0))[0]
  return [int(b - a - 1) for a, b in zip(xs[:-1], xs[1:], strict=True) if b - a > 1]


for names, metric in ((METRIC, True), (IMPERIAL, False)):
  ui_state.is_metric = metric
  for name, kw in names.items():
    r, on, _ = single(name, kw)
    images[name] = on
    r.update({kind: count(on, GAP, kind) for kind in ("red", "white", "green", "grey")})
    r["number"] = lit_box(on, (8, 97, 64, 131), 150)   # inside the question's box: the number alone
    r["above"], r["below"] = lit_box(on, (0, 66, X0, 90)), lit_box(on, (0, 139, X0, 174))
    r["line_red"], r["line_lit"], r["gaps"] = count(on, (10, 161, 62, 165), "red"), lit_px(on, UNDER, 0), gaps(on)
    states[name] = r
ui_state.is_metric = True
out["states"] = states
out["box_edge"] = [[int(v) for v in images["early"][y, x]] for x, y in ((36, 92), (36, 135), (5, 114), (66, 114), (36, 89), (36, 139), (2, 114), (69, 114))]
curves = [box(images[n], *GAP).max(axis=2) for n in ("curve_left", "curve_right")]
out["curve_mirrored"] = same(images["curve_left"][66:134, :X0], images["curve_right"][66:134, :X0])
# the middle, x, of the arrow's head and of the stem it turns from
out["curve_side"] = [[round(float((c[a:b] * np.arange(X0)).sum() / c[a:b].sum()), 1) for a, b in ((18, 28), (46, 58))] for c in curves]

# a setting off: the coming limit's leaves the box at the sign; both off is the stock screen's question
off = {}
for name in ("ahead", "early", "held", "asked"):
  scene(**METRIC[name])
  for tag, prm in (("no_approach", NO_APPROACH), ("no_prompts", FULL_LIMIT), ("neither", {**NO_APPROACH, HS.PARAM_COMPACT_LIMIT: False})):
    render(f"{name}_{tag}", prm)
    off[f"{name}_{tag}"] = last["kind"]
scene(**LEFT)
render("curve_setting_off", {**ON, HS.PARAM_CURVE: False})
off["curve"] = last["kind"]
out["off"] = off

# ------------------------------------------------------------------------------------------------ the flash
EMPTY, EARLY, HELD, ASKED = METRIC["nothing"], METRIC["early"], METRIC["held"], METRIC["asked"]
STEADY = {k: v for k, v in ASKED.items() if k != "flash"}
NUMBER = (4, 91, 68, 137)


def frames(kw, n, tag, before=((EMPTY, 100),), params=ON):   # (100: the MAX number of the first 2.5 s has faded)
  g = run(params, [(b, k, f"{tag}_before_{i}") for i, (b, k) in enumerate(before)] + [(kw, 1, f"{tag}_{i:02d}") for i in range(n)])
  return g[len(before):], [dict(c) for c in phase_calls[len(before):]]


flash = {}
for tag, kw, before in (("held", HELD, ((EARLY, 100),)), ("asked", ASKED, ((EARLY, 103),)), ("steady", STEADY, ((EARLY, 100),)),
                        ("early", EARLY, ((EARLY, 100),)), ("asked_3", METRIC["asked_3"], ((dict(METRIC["asked_3"], flash=0), 100),))):
  g, c = frames(kw, 26, f"flash_{tag}", before)
  lit, dim = [i for i, f in enumerate(c) if f["digits"] == 1.0], [i for i, f in enumerate(c) if f["digits"] < 1.0]
  r = flash[tag] = {"kind": sorted({str(f["kind"]) for f in c}), "digits": [f["digits"] for f in c], "alpha": c[0]["alpha"],
                    "road": sum(road_same(g[0], x) for x in g)}
  moved = [np.abs(x - g[lit[-1]]).max(axis=2) > 0 for x in g[8:]]
  r["outside"] = max(int(m.sum() - m[NUMBER[1]:NUMBER[3], NUMBER[0]:NUMBER[2]].sum()) for m in moved)
  r["changed"] = max(int(m.sum()) for m in moved)
  if dim:
    n = (8, 96, 64, 132)
    r["brightest"] = [int(box(g[lit[-1]], *n).max()), int(box(g[dim[-1]], *n).max())]
# the number changes under a question (offset switched, another limit at once): lit again from its first frame
_, c = frames(dict(ASKED, limit=50, ask=(-1, 50), flash=50), 10, "flash_again", ((ASKED, 9),))
flash["again"] = [f["digits"] for f in c]
_, c = frames(dict(METRIC["curve_left"], flash=50), 12, "flash_nothing_asked", ((LEFT, 100),))
flash["nothing_asked"] = [f["digits"] for f in c]   # whatever flashes on the dash, only a question's number does here
out["flash"] = flash

# ------------------------------------------------------------------------------------------------ whole drives
def drive(tag, steps, params=ON):
  g = run(params, [(kw, n, f"{tag}_{i}_{nm}") for i, (kw, n, nm) in enumerate(steps)])
  return {nm: dict(c, max_white=count(x, MAX_BOX, "white"), gap_lit=lit_px(x, GAP, 0))
          for x, c, (_, _, nm) in zip(g, phase_calls, steps, strict=True)}


SIGN = dict(V80, limit=60, map_frame=8)
SET60 = dict(SIGN, set_kph=60)
drives = {}
approach_steps = [(dict(V80, map_frame=4), 100, "cruise"), (dict(V80, ahead=60, ahead_dist=300.0), 1, "first"),
                  (dict(V80, ahead=60, ahead_dist=300.0), 20, "far"),
                  (dict(V80, ahead=60, ahead_dist=150.0, map_frame=6), 5, "nearer"),
                  (dict(V80, ahead=60, ahead_dist=60.0, map_frame=7, ask=(-1, 60)), 5, "early")]
question = dict(SIGN, ask=(-1, 60), flash=60, alert=CONFIRM)
drives["asked_then_taken"] = drive("taken", approach_steps + [
  (question, 1, "sign"), (question, 40, "asked"), (dict(question, set_kph=60), 1, "plan_late"),
  (dict(SET60, alert=CHANGED), 1, "pressed"), (dict(SET60, alert=CHANGED), 20, "max"), (SET60, 60, "after")])
drives["asked_then_ignored"] = drive("ignored", approach_steps + [
  (question, 40, "asked"), (dict(SIGN, map_frame=9), 1, "over"), (dict(SIGN, map_frame=9), 60, "after")])
held = dict(V80, ahead=60, ahead_dist=60.0, map_frame=7, held=(60, 60), flash=60)
gone_ahead = dict(V80, map_frame=8, held=(60, 60), flash=60)   # the look-ahead over, the limit not yet in force
drives["early_then_taken"] = drive("early", approach_steps + [
  (held, 1, "press"), (held, 10, "held"), (gone_ahead, 40, "still_held"), (dict(gone_ahead, limit=60, set_kph=60), 1, "plan_late"),
  (dict(SET60, alert=CHANGED), 1, "at_sign"), (SET60, 80, "after")])
drives["early_then_cancelled"] = drive("cancel", approach_steps + [
  (held, 20, "held"), (dict(V80, ahead=60, ahead_dist=60.0, map_frame=7), 1, "other_key"), (dict(V80, map_frame=9), 80, "after")])
drives["cruise_off"] = drive("off", approach_steps + [
  (question, 20, "asked"), (dict(question, enabled=False, alert=None), 1, "off"), (dict(SIGN, enabled=False, map_frame=9), 40, "after")])
BR = dict(limit=60, v=60 / KPH, set_kph=60)   # a higher limit the car takes by itself: a plain number, then MAX
drives["goes_up_by_itself"] = drive("up", [
  (BR, 100, "cruise"), (dict(BR, ahead=80, ahead_dist=200.0), 20, "far"), (dict(BR, ahead=80, ahead_dist=55.0, map_frame=6), 15, "now"),
  (dict(BR, limit=80, set_kph=80, alert=ACTIVE, map_frame=7), 1, "sign"), (dict(BR, limit=80, set_kph=80, alert=ACTIVE, map_frame=7), 20, "max")])
# mapd: the look-ahead gone at the change is held as 'now', 3 s at most; missed far out it runs on, 2 s at most
M4 = dict(limit=110, v=110 / KPH, set_kph=110)
drives["never_comes"] = drive("hold", [
  (dict(M4, ahead=100, ahead_dist=400.0), 100, "far"), (dict(M4, ahead=100, ahead_dist=11.0, map_frame=6), 1, "at"),
  (dict(M4, map_frame=7), 50, "held"), (dict(M4, map_frame=7), 60, "gone")])
drives["message_missed"] = drive("gap", [
  (dict(M4, ahead=100, ahead_dist=400.0), 100, "far"), (dict(M4, map_frame=6), 10, "gap"), (dict(M4, ahead=100, ahead_dist=330.0, map_frame=7), 1, "back"),
  (dict(M4, map_frame=8), 100, "gone")])
# the curve: once it has lasted 0.3 s; it stays 0.5 s after smart cruise control lets go of it; a question comes before it
STRAIGHT = dict(LEFT, curve=dict(confident=True))
ASK_IN_CURVE = dict(LEFT, set_kph=60, limit=50, ask=(-1, 50), flash=50)
drives["curve"] = drive("curve", [
  (STRAIGHT, 60, "straight"), (LEFT, 4, "debounce"), (LEFT, 4, "first"), (LEFT, 20, "curve"), (ASK_IN_CURVE, 1, "question"),
  (LEFT, 1, "back"), (STRAIGHT, 6, "held"), (STRAIGHT, 8, "gone")])
drives["driver_takes_over"] = drive("takeover", [(LEFT, 40, "curve"), (dict(LEFT, curve=dict(CURVE, over=True)), 1, "over")])
out["drives"] = drives

# the last 50 m, frame by frame: the screen's run-down is there (frame 10: 49 m) before the planner's box (frame 12)
CLOSE = dict(V80, ahead=60, ahead_dist=60.0, map_frame=6)
AT_40 = dict(V80, ahead=60, ahead_dist=40.0, map_frame=6)
close = {}
for tag, before, kw, boxed in (("box", dict(V80, ahead=60, ahead_dist=100.0), CLOSE, 12), ("no_box", dict(V80, ahead=60, ahead_dist=100.0), CLOSE, 99),
                               ("box_first_seen", V80, AT_40, 2), ("no_box_first_seen", V80, AT_40, 99)):
  g = run(ON, [(before, 100, f"close_{tag}_before")] +
          [(dict(kw, ask=(-1, 60)) if i >= boxed else kw, 1, f"close_{tag}_{i:02d}") for i in range(18)])
  close[tag] = {"said": [c["text"] if c["kind"] == "ahead" else c["kind"] for c in phase_calls[1:]],
                "line": [count(x, (10, 161, 62, 165), "red") for x in g[1:]], "under": [lit_px(x, UNDER, 0) for x in g[1:]]}
out["close"] = close

# ------------------------------------------------------------------------------------------------ something in its place
place = {}
BARS = {**ON, HS.PARAM_DISTANCE_BARS: True}
PATCH = np.s_[GAP[1]:GAP[3], :X0]
for tag, prm, long in (("bars", BARS, True), ("dial", ON, False)):
  ui_state.has_longitudinal_control = long
  for name in ("nothing", "ahead", "early", "held", "asked_3", "curve_left"):
    kw = dict(METRIC[name], lead=20.0)
    scene(**kw)
    on, stock = render(f"{tag}_{name}", prm), render(f"{tag}_{name}_stock", prm, stock=True)
    rest = np.abs(on - stock).max(axis=2) > 0
    rest[PATCH] = False
    place[f"{tag}_{name}"] = {"rest": int(rest.sum()), "vs_free": int((np.abs(on[PATCH] - images[name][PATCH]).max(axis=2) > 0).sum()),
                              "vs_stock": int((np.abs(on[PATCH] - stock[PATCH]).max(axis=2) > 0).sum()), "stock_lit": lit_px(stock, GAP)}
  g = run(prm, [(dict(EMPTY, lead=20.0), 100, f"{tag}_live_0"), (dict(ASKED, lead=20.0), 10, f"{tag}_live_1"),
                (dict(EMPTY, lead=20.0, map_frame=8), 1, f"{tag}_live_2")])
  place[f"{tag}_live"] = [phase_calls[i]["kind"] for i in range(3)] + [same(g[0], g[2])]
ui_state.has_longitudinal_control = True
out["place"] = place

# navigation has the panel's place: the same column over the picture, on its patch
ui_state.navigation_enabled = ui_state.nav_destination_set = True
from openpilot.selfdrive.ui.mici.onroad.augmented_road_view import LEFT_COLUMN_WIDTH
column = (LEFT_COLUMN_WIDTH - X0) // 2
nav = {}
for name in ("nothing", "ahead", "early", "held", "asked_3", "curve_left"):
  scene(**METRIC[name])
  on = render(f"nav_{name}", ON, frames=125)   # (the limit waits for the MAX number to go, then fades in)
  s = dict(last)
  off_ = render(f"nav_{name}_off", OFF, frames=125)
  stock = render(f"nav_{name}_stock", ON, stock=True, frames=125)
  p = np.s_[GAP[1] + 8:GAP[3] - 8, column + 2:column + X0 - 2]
  nav[name] = {"seen": s, "off_vs_stock": same(off_, stock), "stray": stray(on, stock, [*s["places"], [column, GAP[1], column + X0 - 1, GAP[3] - 1]], 0, 0),
               # (over 1: ten pixels to the right the edge of a glyph can round one level apart)
               "vs_free": int((np.abs(on[p] - images[name][GAP[1] + 8:GAP[3] - 8, 2:X0 - 2]).max(axis=2) > 1).sum())}
nav_drive = drive("nav_drive", [
  (V80, 10, "engaged"), (dict(V80, ahead=60, ahead_dist=200.0), 10, "ahead_waits"), (dict(V80, ahead=60, ahead_dist=200.0), 80, "ahead"),
  (dict(EARLY, map_frame=6), 1, "early"), (dict(V80, limit=60, set_kph=60, map_frame=7), 10, "max_60"),
  (dict(ASKED, limit=50, set_kph=60, ask=(-1, 50), flash=50, map_frame=8), 1, "asked_over_max"),
  (dict(V80, limit=50, set_kph=50, map_frame=9), 10, "max_50"), (dict(V80, limit=50, set_kph=50, map_frame=9), 80, "after")])
# the alerts that come with it all: those that draw nothing leave the map up, any other is upstream's, over the whole width
from openpilot.selfdrive.ui.mici.onroad.navigation import PANEL_WIDTH
STOP = dict(V80, v=0.0, standstill=True)
alerts = {}
for tag, kw, prm in (("question", dict(ASKED, alert=CONFIRM), ON), ("question_up", dict(METRIC["asked_plus"], alert=CONFIRM_PLUS), ON),
                     ("changed", dict(V80, limit=60, set_kph=60, alert=CHANGED), ON), ("by_itself", dict(V80, limit=100, set_kph=100, alert=ACTIVE), ON),
                     ("stopped", dict(STOP, alert=STOPPED), ON),
                     ("banner", dict(V80, alert=SATURATED), ON), ("critical", dict(V80, alert=CRITICAL), ON),
                     ("question_full", dict(ASKED, alert=CONFIRM), FULL_LIMIT), ("stopped_full", dict(STOP, alert=STOPPED), OFF)):
  kw, free, after = dict(kw, face=True), dict(V80, face=True), dict(V80, face=True, map_frame=7)
  g = run(prm, [(free, 100, f"nav_{tag}_before"), (kw, 3, f"nav_{tag}_first"), (kw, 30, f"nav_{tag}"), (after, 3, f"nav_{tag}_ending"),
                (after, 60, f"nav_{tag}_after")])
  alerts[tag] = {"map_moved": [same(x[:, W - PANEL_WIDTH:], g[0][:, W - PANEL_WIDTH:]) for x in g[1:]], "map_lit": lit_px(g[0], (W - PANEL_WIDTH, 0, W, H)),
                 "kind": [c["kind"] for c in phase_calls], "bar": phase_calls[2]["bar"], "max": phase_calls[2]["max"],
                 "wheel_orange": count(g[2], (10, GAP[3], 82, H), "orange"), "face": [lit_px(x, (20, 34, 72, 62)) for x in g]}
out["nav"] = {"column": column, "states": nav, "drive": nav_drive, "alerts": alerts}
ui_state.navigation_enabled = ui_state.nav_destination_set = False

out["overlaps"], out["frames"] = overlaps, frames_drawn[0]
print("RESULT " + json.dumps(out), flush=True)
'''

# name: (kind, number, up, still, text)
WANT = {
  "ahead": (AHEAD, "60", False, "", "180 m"), "ahead_3": (AHEAD, "100", False, "", "300 m"),
  "ahead_higher": (AHEAD, "80", True, "", "80 m"), "ahead_higher_3": (AHEAD, "100", True, "", "250 m"),
  "ahead_now": (AHEAD, "60", False, "", "now"), "cruise_off_ahead": (AHEAD, "60", False, "", "180 m"),
  "early": (ASK, "60", False, "80", ""), "early_plus": (ASK, "80", True, "60", ""), "early_3": (ASK, "100", False, "110", ""),
  "held": (HELD, "60", False, "80", ""), "held_3": (HELD, "100", False, "110", ""),
  "asked": (ASK, "60", False, "80", ""), "asked_plus": (ASK, "80", True, "60", ""), "asked_3": (ASK, "110", False, "130", ""),
  "asked_steady": (ASK, "60", False, "80", ""), "cruise_just_on": (ASK, "60", False, "105", ""),
  "curve_left": (CURVE, "35", False, "", ""), "curve_right": (CURVE, "35", False, "", ""),
  "curve_45": (CURVE, "45", False, "", ""), "curve_3": (CURVE, "100", False, "", ""),
  "curve_and_ahead": (CURVE, "35", False, "", ""), "curve_and_asked": (ASK, "50", False, "60", ""),
  "mph_ahead": (AHEAD, "45", False, "", "700 ft"), "mph_early": (ASK, "45", False, "55", ""), "mph_held": (HELD, "45", False, "55", ""),
  "mph_asked": (ASK, "45", True, "30", ""), "mph_curve": (CURVE, "25", False, "", ""),
}
NOTHING = {"nothing", "far", "tunnel", "from_the_car", "standing", "curve_standing", "cruise_off"}


class TestBarDrawn(OpenpilotTestCase):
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
    self.states = self.r["states"]
    self.shown = {name: s for name, s in self.states.items() if s["seen"]["kind"] is not None}

  def by_kind(self, *kinds):
    return {name: s for name, s in self.shown.items() if s["seen"]["kind"] in kinds}

  def test_each_state_shows_its_own_thing(self):
    assert set(self.states) == set(WANT) | NOTHING
    for name, want in WANT.items():
      s = self.states[name]["seen"]
      assert tuple(s.get(k) for k in ("kind", "num", "up", "still", "text")) == want, f"{name}: {s}"
    for name in NOTHING:
      assert self.states[name]["seen"]["kind"] is None and self.states[name]["gap_lit"] == 0, f"{name}: an empty panel {self.states[name]}"
    assert [self.states[n]["seen"]["curve"] for n in ("curve_left", "curve_right", "curve_3", "mph_curve")] == \
      [[True, "35", "km/h"], [False, "35", "km/h"], [True, "100", "km/h"], [True, "25", "mph"]]

  def test_the_road_is_untouched_and_the_settings_off_are_stock(self):
    for name, s in self.states.items():
      assert s["off_vs_stock"] == 0, f"{name}: every setting off, {s['off_vs_stock']} pixels from the stock screen"
      assert s["road_vs_stock"] == 0, f"{name}: nothing over the road {s['road_box']}"
      assert s["panel_vs_stock"] == 0, f"{name}: the face and the wheel, pixel for pixel"
      assert not s["seen"]["top_icons"], f"{name}: no top icon"

  def test_all_of_it_fits_between_the_face_and_the_wheel(self):
    for name, s in self.shown.items():
      x0, y0, x1, y1 = s["gap_box"]
      assert 2 <= x0 and x1 <= 70 and 70 <= y0 and y1 <= 168, f"{name}: {s['gap_box']}"
      assert s["seen"]["bar"] == [0, 66, 72, 174], s["seen"]["bar"]
    assert self.r["overlaps"] == {}, self.r["overlaps"]
    assert self.r["frames"] > 9000, self.r["frames"]

  def test_the_number_stays_put(self):
    # the same place, and size, from the plain number to the question and the press held: only what is round it changes
    for names in (("ahead", "ahead_now", "early", "asked_steady"), ("ahead_3", "early_3")):
      boxes = [self.states[n]["number"] for n in names]
      assert all(b == boxes[0] for b in boxes), dict(zip(names, boxes, strict=True))
    for name, s in self.by_kind(ASK, HELD, AHEAD).items():
      x0, y0, x1, y1 = s["number"]
      digits = len(s["seen"]["num"])
      assert abs((y0 + y1) / 2 - 114) <= 1.5 and abs((x0 + x1) / 2 - 36) <= 2.5, f"{name}: in the middle of its box {s['number']}"
      assert (30 <= y1 - y0 <= 33) if digits == 2 else (22 <= y1 - y0 <= 25), \
        f"{name}: as large as the box takes, three digits a little smaller {s['number']}"
      assert x0 > 8 and x1 < 64 and y0 > 97 and y1 < 131, f"{name}: clear of the box's line {s['number']}"

  def test_the_question_has_a_box_and_a_green_key(self):
    for s in self.by_kind(ASK).values():
      assert s["green"] > 150 and s["above"] is not None and s["red"] == 0, s
    on_line, off_line = self.r["box_edge"][:4], self.r["box_edge"][4:]
    assert all(min(c) > 200 for c in on_line) and all(max(c) == 0 for c in off_line), f"a white line, thin: {self.r['box_edge']}"
    minus, plus = self.states["early"]["green"], self.states["early_plus"]["green"]
    assert minus > plus + 10, f"the plus has the upright as well: less green is left {minus} {plus}"

  def test_a_press_held_has_a_tick_and_no_box(self):
    for name, s in self.by_kind(HELD).items():
      assert 20 < s["green"] < 150 and s["above"] is not None and s["red"] == 0, f"{name}: the tick {s}"
      assert s["white"] < self.states["early" if name != "held_3" else "early_3"]["white"], f"{name}: no box {s}"

  def test_a_coming_limit_is_a_plain_number_and_a_line_that_runs_out(self):
    for name, s in self.by_kind(AHEAD).items():
      assert s["green"] == 0 and s["above"] is None, f"{name}: no key, and nothing above it {s}"
      lower = not s["seen"]["up"]
      assert (s["line_red"] > 0) == (lower and s["seen"]["text"] != "now"), f"{name}: red for a lower limit {s}"
      if s["seen"]["text"] == "now":
        assert s["below"][1] < 150 and s["below"][3] < 156 and s["line_lit"] == 0, f"{name}: 'now' and no empty line under it {s}"
      else:
        assert s["below"][1] < 150 and s["below"][3] in (165, 166) and s["line_lit"] > 150, f"{name}: the distance and the line {s}"
    far, near = self.states["ahead_3"], self.states["ahead"]
    assert far["line_red"] > near["line_red"] > 40, f"{far['seen']} {near['seen']}"

  def test_the_curve_arrow_turns_the_way_the_road_does(self):
    left, right = self.r["curve_side"]   # (head, stem)
    assert left[0] < 34 and left[1] > 44, f"up from the right, its head to the left {left}"
    assert all(abs(a + b - 71) < 1 for a, b in zip(left, right, strict=True)), f"and its mirror image {left} {right}"
    assert self.r["curve_mirrored"] > 300
    for s in self.by_kind(CURVE).values():
      assert s["white"] > 400 and s["green"] == s["red"] == 0, s

  def test_a_small_gap_between_the_curves_speed_and_its_unit(self):
    for name, s in self.by_kind(CURVE).items():
      digits = len(s["seen"]["num"])
      gap, rest = s["gaps"][digits - 1] if len(s["gaps"]) >= digits else 0, max(s["gaps"][digits:])
      if digits == 2:   # '45 km/h', not '45km/h'
        assert gap >= 3 and gap > rest, f"{name}: {s['gaps']}"
      x0, _, x1, _ = s["below"]
      assert 4 <= x0 and x1 <= 68, f"{name}: no wider than the box, three digits as well {s['below']}"

  def test_the_settings(self):
    off = self.r["off"]
    assert [off[f"{n}_no_approach"] for n in ("ahead", "early", "held", "asked")] == [None, ASK, HELD, ASK], off
    assert [off[f"{n}_no_prompts"] for n in ("ahead", "early", "held", "asked")] == [AHEAD, ASK, HELD, ASK], off
    assert all(off[f"{n}_neither"] is None for n in ("ahead", "early", "held", "asked")) and off["curve"] is None, off

  # ----------------------------------------------------------------------------------------- the flash
  def test_the_number_flashes_while_it_is_not_set(self):
    for tag, kind in (("held", HELD), ("asked", ASK), ("asked_3", ASK)):
      f = self.r["flash"][tag]
      assert f["kind"] == [kind] and f["digits"] == ([1.0] * 8 + [0.25] * 4) * 2 + [1.0] * 2, \
        f"{tag}: lit 0.4 s, dim 0.2 s, lit first {f}"
      assert f["changed"] > 100 and f["outside"] == 0 and f["road"] == 0, f"{tag}: the number alone {f}"
      lit, dim = f["brightest"]
      assert lit == 255 and 55 <= dim <= 70, f"{tag}: a quarter as bright, not gone {f}"

  def test_it_is_steady_whenever_the_dash_is(self):
    for tag in ("steady", "early"):
      f = self.r["flash"][tag]
      assert f["kind"] == [ASK] and set(f["digits"]) == {1.0} and f["changed"] == 0, f"{tag}: {f}"
    assert set(self.r["flash"]["nothing_asked"]) == {1.0}, "and nothing but a question's number flashes"

  def test_a_new_number_starts_lit(self):
    assert self.r["flash"]["again"] == [1.0] * 8 + [0.25] * 2, self.r["flash"]["again"]

  # ----------------------------------------------------------------------------------------- through a drive
  def test_the_approach(self):
    d = self.r["drives"]["asked_then_taken"]
    assert d["cruise"]["kind"] is None and d["cruise"]["gap_lit"] == 0
    assert d["first"]["kind"] == AHEAD and 0.1 < d["first"]["alpha"] < 0.9 and d["far"]["alpha"] > 0.95, f"it fades in {d}"
    assert [d[n]["text"] for n in ("far", "nearer")] == ["300 m", "150 m"], d
    assert d["first"]["frac"] > d["far"]["frac"] > d["nearer"]["frac"] > 0, "the line runs out"
    assert d["early"]["kind"] == ASK and d["early"]["alpha"] > 0.98, "the box, on the same number: no second fade"

  def test_taken_it_empties_at_once_and_max_says_the_new_speed(self):
    d = self.r["drives"]["asked_then_taken"]
    assert d["sign"]["kind"] == d["asked"]["kind"] == ASK and d["sign"]["digits"] == 1.0
    assert not d["asked"]["max"] and not d["asked"]["top_icons"], "nothing over the road while it asks"
    for n in ("plan_late", "pressed"):
      assert d[n]["kind"] is None and d[n]["gap_lit"] == 0, f"on the frame the speed is set, the planner's message or not: {d[n]}"
    assert d["max"]["max_white"] > 2000 and d["after"]["max_white"] == 0 and d["after"]["gap_lit"] == 0, d

  def test_not_taken_it_empties_at_once_and_nothing_else_comes(self):
    d = self.r["drives"]["asked_then_ignored"]
    assert d["asked"]["kind"] == ASK
    for n in ("over", "after"):
      assert d[n]["kind"] is None and d[n]["gap_lit"] == 0 and not d[n]["max"], f"{n}: {d[n]}"

  def test_an_early_press_flashes_to_the_sign(self):
    d = self.r["drives"]["early_then_taken"]
    for n in ("press", "held", "still_held"):   # also once mapd's look-ahead has ended
      assert d[n]["kind"] == HELD and d[n]["num"] == "60" and d[n]["still"] == "80", f"{n}: {d[n]}"
    assert d["press"]["digits"] == 1.0, d
    for n in ("plan_late", "at_sign"):
      assert d[n]["kind"] is None and d[n]["gap_lit"] == 0, f"{n}: {d[n]}"
    c = self.r["drives"]["early_then_cancelled"]
    assert c["held"]["kind"] == HELD and c["other_key"]["kind"] == AHEAD and c["other_key"]["text"] == "now", c
    assert c["after"]["kind"] is None and not c["after"]["max"], c

  def test_cruise_off_ends_the_question(self):
    d = self.r["drives"]["cruise_off"]
    assert d["asked"]["kind"] == ASK and d["off"]["kind"] is None and d["off"]["gap_lit"] == 0 and d["after"]["gap_lit"] == 0, d

  def test_a_limit_the_car_takes_by_itself(self):
    d = self.r["drives"]["goes_up_by_itself"]
    assert (d["far"]["kind"], d["far"]["up"], d["now"]["text"]) == (AHEAD, True, "now"), d
    assert d["sign"]["kind"] is None and d["sign"]["gap_lit"] == 0 and d["max"]["max_white"] > 2000, d

  def test_no_blink_of_now_before_the_box(self):
    c = self.r["close"]
    assert c["box"]["said"][:12] == ["60 m"] * 5 + ["50 m"] * 7, f"'50 m' until the box is there {c['box']}"
    assert set(c["box"]["said"][12:]) == {ASK}, c["box"]
    assert min(c["box"]["line"][:12]) > 0, "nor an empty line"
    # nothing asked: 'now', 0.2 s later, and the line gone with the last meters, not left there empty
    assert c["no_box"]["said"] == ["60 m"] * 5 + ["50 m"] * 9 + ["now"] * 4, c["no_box"]
    assert min(c["no_box"]["under"][:14]) > 150 and c["no_box"]["under"][14:] == [0] * 4, c["no_box"]
    # a limit first seen inside the last 50 m starts at the box
    assert c["box_first_seen"]["said"] == [None] * 2 + [ASK] * 16, c["box_first_seen"]
    assert c["no_box_first_seen"]["said"] == [None] * 4 + ["now"] * 14, c["no_box_first_seen"]

  def test_a_look_ahead_that_ends(self):
    d = self.r["drives"]["never_comes"]
    assert d["held"]["text"] == "now" and d["gone"]["kind"] is None and d["gone"]["gap_lit"] == 0, "held as 'now', 3 s at most"
    d = self.r["drives"]["message_missed"]
    assert d["far"]["text"] == "350 m" and d["gap"]["text"][0].isdigit() and d["gap"]["frac"] < d["far"]["frac"], "it runs on, never 'now'"
    assert d["back"]["text"] == "350 m" and d["gone"]["kind"] is None, d

  def test_the_curve_through_a_drive(self):
    d = self.r["drives"]["curve"]
    assert [d[n]["kind"] for n in ("straight", "debounce", "first", "curve", "question", "back", "held", "gone")] == \
      [None, None, CURVE, CURVE, ASK, CURVE, CURVE, None], {n: s["kind"] for n, s in d.items()}
    assert d["gone"]["gap_lit"] == 0
    d = self.r["drives"]["driver_takes_over"]
    assert d["curve"]["kind"] == CURVE and d["over"]["kind"] is None and d["over"]["gap_lit"] == 0, "gone on the frame"

  # ----------------------------------------------------------------------------------------- something in its place
  def test_over_the_distance_bars_and_the_speed_dial(self):
    for tag in ("bars", "dial"):
      for name in ("ahead", "early", "held", "asked_3", "curve_left"):
        p = self.r["place"][f"{tag}_{name}"]
        assert p["stock_lit"] > 200 and p["vs_stock"] > 200, f"{tag} {name}: upstream's drawing is under it {p}"
        assert p["vs_free"] == 0, f"{tag} {name}: on its black patch, as over the empty panel {p}"
        assert p["rest"] == 0, f"{tag} {name}: nothing outside it {p}"
      p = self.r["place"][f"{tag}_nothing"]
      assert p["vs_stock"] == p["rest"] == 0 < p["stock_lit"], f"{tag}: upstream's while there is nothing to show {p}"
      assert self.r["place"][f"{tag}_live"] == [None, ASK, None, 0], f"{tag}: and back on the frame it is over {self.r['place']}"

  def test_under_navigation(self):
    nav, x = self.r["nav"], self.r["nav"]["column"]
    for name, s in nav["states"].items():
      assert s["off_vs_stock"] == 0, name
      assert s["seen"]["kind"] == self.states[name]["seen"]["kind"], name
      if name == "nothing":
        assert s["seen"]["bar"] is None and s["stray"] == 0
        continue
      assert s["seen"]["bar"] == [x, 66, x + 72, 174] and s["seen"]["bar"] in s["seen"]["places"], f"{name}: given as a place {s}"
      assert s["stray"] == 0 and s["vs_free"] == 0, f"{name}: the same drawing, on its patch, nothing outside it {s}"

  def test_under_navigation_the_question_comes_before_max(self):
    d = self.r["nav"]["drive"]
    assert d["engaged"]["max"] and d["ahead_waits"]["max"] and d["ahead_waits"]["kind"] is None, "MAX has the place first"
    assert d["ahead"]["kind"] == AHEAD and not d["ahead"]["max"]
    assert d["early"]["kind"] == ASK and not d["early"]["max"] and not d["early"]["top_icons"], d["early"]
    assert d["max_60"]["max"] and d["max_60"]["kind"] is None, "taken: MAX"
    assert d["asked_over_max"]["kind"] == ASK and not d["asked_over_max"]["max"], f"a question at once after it: MAX goes on the frame {d}"
    assert d["max_50"]["max"] and d["max_50"]["kind"] is None and d["after"]["kind"] is None and not d["after"]["max"], d

  def test_the_map_stays_while_an_alert_draws_nothing(self):
    a, x = self.r["nav"]["alerts"], self.r["nav"]["column"]
    for tag in ("question", "question_up", "changed", "by_itself", "stopped"):
      assert a[tag]["map_lit"] > 500 and a[tag]["map_moved"] == [0, 0, 0, 0], f"{tag}: from its first frame to after its last {a[tag]}"
    for tag in ("question", "question_up"):
      assert a[tag]["kind"] == [None, ASK, ASK, None, None] and a[tag]["bar"] == [x, 66, x + 72, 174], f"{tag}: the box beside it {a[tag]}"
      assert not a[tag]["max"], a[tag]
    assert a["changed"]["max"] and a["by_itself"]["max"], "MAX has the new speed"
    for tag in ("question", "question_up", "stopped"):
      assert min(a[tag]["face"][:4]) > 500, f"{tag}: the driver's face stays as well {a[tag]}"
    assert a["stopped"]["wheel_orange"] > 200 and a["question"]["wheel_orange"] == 0, f"the stop's orange wheel, map or not {a['stopped']}"
    for tag in ("banner", "critical", "question_full", "stopped_full"):   # drawn over the road: as upstream has it
      moved = a[tag]["map_moved"]
      assert min(moved[:2]) > 500 and moved[-1] == 0, f"{tag}: the road view over the whole width, the map back after it {a[tag]}"
