"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(SPEED-LIMIT): limit-1227 - what Speed Limit Assist asks the driver, from the map to the dash and back to the set
speed, run through every process (speed_limit_chain.py).
"""
from dataclasses import dataclass, field
import itertools
import random

import openpilot.cereal.messaging as messaging
from openpilot.cereal import custom
from openpilot.common.parameterized import parameterized
from openpilot.common.constants import CV
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit import speed_limit_assist as sla_module
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Policy
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.now_confirm import ComingLimit, NowConfirm, END_OTHER_LIMIT
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.tests.speed_limit_chain import DASH_BLANK, AssistState, Signs
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.tests.test_speed_limit_confirm_grace import GraceTestBase

NOW_60 = ((6, 9, 60),)     # the map announces the 60 that begins at 10 in its messages at 6, 7 and 8


class ChainBase(GraceTestBase):
  def setup_method(self):
    super().openpilot_setup_method()
    self.params.put("SpeedLimitPolicy", int(Policy.map_data_only), block=True)

  def drive(self, mocker, set_kph: float, limits, seconds: float = 14., **kw) -> Signs:
    return Signs(mocker, set_kph, limits, **kw).run(seconds)


class TestWhatIsAsked(ChainBase):
  """longitudinalPlanSP.speedLimit.assist askKey / askTarget: the key and the set speed it gives, before the sign and
  after it alike. (0, 0): a press is an ordinary one."""
  @parameterized.expand([(80, 60, -1), (50, 70, 1)], names=["before", "after", "key"])
  def test_the_same_question_before_and_after_the_sign(self, mocker, before, after, key):
    d = self.drive(mocker, before, [(0, before), (10, after)], ahead=((6, 9, after),), seconds=18.)
    assert all(x.ask == (0, 0) for x in d.between(3., 6.)), "nothing coming: nothing asked"
    assert all(x.ask == (key, after) for x in d.between(6.1, 14.9)), "from 'now' through the prompt, without a gap"
    assert all(x.ask == (0, 0) for x in d.between(16.1, 18.)), "not answered: over"
    assert d.set_speeds() == [before]
    assert any(x.state == AssistState.preActive for x in d.log)

  def test_a_held_press_asks_nothing(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60, keys=[(7, 7.1, '-')])
    assert d.at(6.9).ask == (-1, 60)
    assert all(x.armed == 60 and x.ask == (0, 0) for x in d.between(7.3, 9.9))
    assert all(x.ask == (0, 0) for x in d.between(10., 14.)) and d.set_speeds() == [80, 60]

  def test_the_number_is_the_set_speed_with_the_offset(self, mocker):
    self.params.put("SpeedLimitOffsetType", 1, block=True)
    self.params.put("SpeedLimitValueOffset", 5, block=True)
    d = self.drive(mocker, 85, [(0, 80), (10, 60)], ahead=NOW_60, keys=[(12, 12.1, '-')])
    assert d.at(8.).ask == (-1, 65) and d.at(11.).ask == (-1, 65)
    assert d.set_speeds() == [85, 65], "the press gives the number that was asked"

  def test_the_key_follows_the_set_speed(self, mocker):
    """The limit is higher than the one before, but the set speed is higher still: '-'."""
    d = self.drive(mocker, 95, [(0, 60), (10, 70)], seconds=12.)
    assert d.at(11.).ask == (-1, 70)

  def test_nothing_with_cruise_off(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60, engage_at=100.)
    assert all(x.ask == (0, 0) and x.set_kph is None and x.dash == 255 for x in d.between(0.2, 14.))

  def test_a_message_without_the_fields(self):
    """An older log, or a planner that never set them: nothing is asked. The fields sit after all the older ones."""
    assist = messaging.new_message('longitudinalPlanSP').longitudinalPlanSP.speedLimit.assist
    assert (assist.askKey, assist.askTarget, assist.flashSpeed, assist.flashQuiet) == (0, 0, 0., 0)
    fields = custom.LongitudinalPlanSP.SpeedLimit.Assist.schema.fields
    order = {name: f.proto.ordinal.explicit for name, f in fields.items()}
    assert order['armEnd'] == 12 and [order[k] for k in ('askKey', 'askTarget', 'flashSpeed', 'flashQuiet')] == \
      [13, 14, 15, 16], order

  def test_no_assist_no_question(self, mocker):
    self.params.put("SpeedLimitMode", 1, block=True)     # information only
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60)
    assert all(x.ask == (0, 0) for x in d.log) and d.set_speeds() == [80]


class TestTheChain(ChainBase):
  """The drive itself: the timing the cases below are written for, and the dash's own pattern."""
  def test_a_limit_counts_on_its_second(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], seconds=11.)
    assert next(x.t for x in d.log if x.limit == 60) == 10.
    assert [len(list(g)) for v, g in itertools.groupby(x.dash for x in d.between(1., 10.))] == [900], "80 until it does"

  def test_an_early_press_flashes_on_the_dash(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60, keys=[(7, 7.1, '-')])
    flashing = [(v, len(list(g))) for v, g in itertools.groupby(x.dash for x in d.between(7.3, 9.9))]
    assert {v for v, _ in flashing} == {60, 255}, "the new number and dark, never the 80"
    assert set(flashing[1:-1]) == {(60, 40), (255, 20)}, "0.4 s lit, 0.2 s dark"
    assert {x.dash for x in d.between(10.1, 14.)} == {60}, "steady once it is the set speed"


@dataclass(frozen=True)
class Case:
  name: str
  set_kph: float
  limits: tuple
  want: list                    # every set speed there is, in order; None: cruise off
  keys: tuple = ()
  ahead: tuple = ()
  seconds: float = 18.
  kw: dict = field(default_factory=dict)


TO_60 = ((0, 80), (10, 60))
AT_88 = {'v_kph': ((0, 90), (1, 88))}
CASES = (
  # the question: the limit has begun and no key was pressed before it
  Case('a lower limit ignored', 80, TO_60, [80]),
  Case('a lower limit answered', 80, TO_60, [80, 60], ((11, 11.1, '-'),), seconds=14.),
  Case('answered in the sixth second', 80, TO_60, [80, 60], ((15.6, 15.7, '-'),)),
  Case('a second limit gets its own 6 s', 80, ((0, 80), (10, 70), (14, 60)), [80, 60], ((19.5, 19.6, '-'),), seconds=22.),
  Case('the limit goes back', 80, ((0, 80), (10, 60), (12, 80)), [80], seconds=16.),
  Case('a long press in the question', 80, TO_60, [80, 60], ((11, 12.6, '-'),), seconds=15.),
  Case('a double press', 80, TO_60, [80, 60], ((11, 11.1, '-'), (11.25, 11.35, '-')), seconds=14.),
  Case('a triple press', 80, TO_60, [80, 60], ((11, 11.08, '-'), (11.2, 11.28, '-'), (11.4, 11.48, '-')), seconds=14.),
  Case('a real step 1.5 s after it', 80, TO_60, [80, 60, 59], ((11, 11.1, '-'), (12.6, 12.7, '-')), seconds=14.),
  Case('the other key straight after it', 80, TO_60, [80, 60, 61], ((11, 11.1, '-'), (11.4, 11.5, '+')), seconds=14.),
  Case('a new limit inside that second takes a press', 80, ((0, 80), (10, 60), (11, 50)), [80, 60, 50],
       ((10.2, 10.3, '-'), (11.15, 11.25, '-')), seconds=14.),
  Case('the number changes while the finger is down', 80, ((0, 80), (10, 70), (14, 60)), [80], ((13.95, 14.05, '-'),), seconds=22.),
  Case('... and one more press takes it', 80, ((0, 80), (10, 70), (14, 60)), [80, 60],
       ((13.95, 14.05, '-'), (15, 15.1, '-')), seconds=18.),
  Case('the key went down before there was a number', 80, TO_60, [80], ((9.95, 10.05, '-'),)),
  Case('... and stayed down past the 6 s', 80, TO_60, [80], ((9.8, 17.4, '-'),)),
  Case('... and stayed down as the limit went back', 80, ((0, 80), (10, 60), (12, 80)), [80], ((9.8, 14., '-'),), seconds=16.),
  # the other key of a question
  Case('a higher limit asked for, - takes 1 off', 60, ((0, 60), (10, 80)), [60, 59, 80], ((11, 11.1, '-'), (12, 12.1, '+')), seconds=15.),
  Case('+ in a press - question, short', 80, TO_60, [80], ((11, 11.1, '+'),)),
  Case('+ in the sixth second, short', 80, TO_60, [80], ((15.5, 15.6, '+'),)),
  Case('+ in the sixth second, long', 80, TO_60, [80], ((15.2, 16.8, '+'),)),
  Case('+ down in the sixth second, up after it', 80, TO_60, [80], ((15.8, 16.3, '+'),)),
  Case('+ down in the sixth second, held on after it', 80, TO_60, [80], ((15.8, 17.4, '+'),)),
  Case('+ works again after the 6 s', 80, TO_60, [80, 81], ((16.5, 16.6, '+'),)),
  # cruise switched on
  Case('cruise on at 105 in a 60', 105, ((0, 60),), [None, 105], seconds=14., kw={'engage_at': 5.}),
  Case('... the press that switched it on is no answer', 105, ((0, 60),), [None, 105], ((4.9, 5.1, '-'),), seconds=14.,
       kw={'engage_at': 5.05}),
  Case('... the one after it is', 105, ((0, 60),), [None, 105, 60], ((4.9, 5.1, '-'), (5.9, 6., '-')), seconds=14.,
       kw={'engage_at': 5.05}),
  Case('cruise on, and the first limit comes 7 s later', 105, ((0, 0), (12, 50)), [None, 105], seconds=20.,
       kw={'engage_at': 5., 'v_kph': ((0, 105), (6, 60))}),
  # a press before the sign
  Case('an early press', 80, TO_60, [80, 60], ((7, 7.1, '-'),), NOW_60, 13.),
  Case('an early press, five times', 80, TO_60, [80, 60],
       ((7, 7.1, '-'), (7.3, 7.4, '-'), (7.6, 7.7, '-'), (9.9, 10.1, '-'), (10.4, 10.5, '-')), NOW_60, 13.),
  Case('cancelled, short', 80, TO_60, [80], ((7, 7.1, '-'), (8, 8.1, '+')), NOW_60),
  Case('cancelled, long', 80, TO_60, [80], ((7, 7.1, '-'), (8, 9.2, '+')), NOW_60),
  Case('the cancel key still down as the limit begins', 80, TO_60, [80], ((7, 7.1, '-'), (9.7, 10.6, '+')), NOW_60),
  Case('... a short one', 80, TO_60, [80], ((7, 7.1, '-'), (9.95, 10.12, '+')), NOW_60),
  Case('... a cancel right after the press', 80, TO_60, [80], ((9.6, 9.7, '-'), (9.78, 9.9, '+')), NOW_60),
  Case('... and a higher limit begins that the set speed goes up to by itself', 80, ((0, 80), (10, 90)), [80, 90],
       ((7, 7.1, '-'), (8.8, 10.6, '+')), NOW_60),
  Case('an ordinary long + as it goes up by itself: its own step comes on top', 80, ((0, 80), (10, 90)), [80, 90, 95],
       ((9.8, 10.6, '+'),)),
  Case('... and a higher limit begins that is asked for', 60, ((0, 60), (10, 80)), [60],
       ((7, 7.1, '-'), (8.8, 10.6, '+')), ((6, 9, 50),)),
  Case('cancelled, and he changes his mind', 80, TO_60, [80, 60], ((7, 7.1, '-'), (8, 8.1, '+'), (8.8, 8.9, '-')), NOW_60, 13.),
  Case('held for 60, down again as it begins', 80, TO_60, [80, 60], ((9.9, 10.1, '-'),), NOW_60, 14.),
  # what the map says
  Case('held for 50, 60 comes', 80, TO_60, [80], ((7, 7.1, '-'),), ((6, 9, 50),)),
  Case('60, one second of 50, 60 again, pressed inside it', 80, ((0, 80), (11, 60)), [80, 60], ((7.4, 7.5, '-'),),
       ((5, 7, 60), (7, 8, 50), (8, 10, 60)), 14.),
  Case('held for 50, the 60 after it already announced', 60, ((0, 60), (10, 50)), [60, 50], ((7, 7.1, '-'),),
       ((6, 9, 50), (9, 14, 60)), 13.),
  # the set speed goes up by itself
  Case('a higher limit by itself', 80, ((0, 80), (10, 100)), [80, 100], (), ((6, 9, 100),), 13.),
  Case('... pressed early all the same, and twice', 80, ((0, 80), (10, 100)), [80, 100], ((8, 8.1, '+'), (10.3, 10.4, '+')),
       ((6, 9, 100),), 13.),
  Case('... + going down as it begins', 80, ((0, 80), (10, 100)), [80, 100], ((9.95, 10.15, '+'),), ((6, 9, 100),), 13.),
  # far above the new limit
  Case('90 to 50 at 88', 90, ((0, 90), (10, 50)), [90], kw=AT_88),
  Case('90 to 50 at 88, pressed', 90, ((0, 90), (10, 50)), [90, 50], ((12, 12.1, '-'),), kw=AT_88),
)


def press_behind(d: Signs, t: float, key: str) -> tuple[float, float, str] | None:
  """The press of `key` that moved the set speed at `t`: released on this very frame, or a long one's 0.5 s step; else released a
  moment ago (what the planner confirms comes back on a plan)."""
  tick = round(t * 100)
  presses = [p for p in d.keys if p[2] == key and round(p[0] * 100) < tick]
  for p in presses:
    down, up = round(p[0] * 100), round(p[1] * 100)
    if up == tick or (tick < up and tick - down >= 50):
      return p
  return next((p for p in reversed(presses) if 0 < tick - round(p[1] * 100) <= 16), None)


def check_the_set_speed(d: Signs) -> None:
  """What may never happen, on every drive: the set speed moves only for a press or where it goes up by itself, once for
  a short press, never while a press is held for the sign, never up in a 'press -' question."""
  used: dict = {}
  for before, x in itertools.pairwise(d.log):
    if before.set_kph is None or x.set_kph is None or before.set_kph == x.set_kph:
      continue
    where = f"{before.set_kph} -> {x.set_kph} at {x.t:.2f}"
    up = x.set_kph > before.set_kph
    if before.armed or x.t < before.t:
      assert x.limit != before.limit and x.set_kph == x.limit, f"{where}: moved while a press was held for the sign"
      continue
    if before.ask[0] == -1 and before.now_key == 0:
      assert not up, f"{where}: up in a 'press -' question"
    if up and x.limit != before.limit and x.set_kph == x.limit and min(x.set_kph, before.set_kph) >= 80:
      continue                                                # by itself
    p = press_behind(d, x.t, '+' if up else '-')
    assert p is not None, f"{where}: no press that way"
    used[p] = used.get(p, 0) + 1
    assert used[p] == 1 or p[1] - p[0] > 0.5, f"{where}: a second change for the short press {p}"


def check_the_dash(d: Signs) -> None:
  """The dash's rule on every drive: it flashes only the number of the held press or of the open question, never the set
  speed, only with cruise on, 6 s at most for one question and 12 s for one press."""
  since: dict = {}
  for i, x in enumerate(d.log):
    # what the plans said since a moment ago: a flash outlasts them by 2 frames (NowFlashHold), a plan is under way for a few
    before = d.log[max(0, i - 6):i + 1]
    if not x.flash:
      since.clear()
      continue
    kind = 'held' if any(y.armed for y in before) else 'asked'
    since = {k: v for k, v in since.items() if k == (kind, x.flash)}
    start = since.setdefault((kind, x.flash), x.t)
    assert x.set_kph is not None or before[0].set_kph is not None, f"cruise is off, and {x.flash} flashes at {x.t:.2f}"
    assert x.t - start <= (12.1 if kind == 'held' else 6.1), f"{x.flash} flashes for longer at {x.t:.2f}"
    if kind == 'asked':
      assert any(y.ask[1] == x.flash and y.now_key == 0 for y in before), f"nobody asks for the {x.flash} at {x.t:.2f}"


class TestEveryCase(ChainBase):
  """The made-up drives the design was checked with, one by one, and what each must end with."""
  @parameterized.expand([(c.name.replace(' ', '_'), c) for c in CASES], names=["name", "case"])
  def test_case(self, mocker, name, case):
    d = self.drive(mocker, case.set_kph, case.limits, case.seconds, keys=case.keys, ahead=case.ahead, **case.kw)
    assert d.set_speeds() == case.want
    check_the_set_speed(d)

  @parameterized.expand([(3,), (6,)], names=["plan_lag"])
  def test_the_same_with_a_slow_plan(self, mocker, plan_lag):
    """The plan 30 and 60 ms on its way: the same end, every case - but a key that goes down within those 60 ms of a change
    may see the box as it was before it."""
    class NoCar(Signs):
      CAR_CONTROLLER = False
    for c in CASES:
      d = NoCar(mocker, c.set_kph, c.limits, keys=c.keys, ahead=c.ahead, plan_lag=plan_lag, **c.kw).run(c.seconds)
      assert d.set_speeds() == c.want, c.name
      check_the_set_speed(d)


  @parameterized.expand([(1,), (4,)], names=["plan_lag"])
  def test_a_key_that_goes_down_as_the_box_changes(self, mocker, plan_lag):
    """The planner knows the new number first, the box shows it 10 to 60 ms later, and the planner sees a key up to 50 ms
    late: a press takes the number only if it was on the plan the others had when the key went down."""
    class NoCar(Signs):
      CAR_CONTROLLER = False
    taken = []
    for i in range(16):
      down = 9.96 + 0.01 * i
      d = NoCar(mocker, 80, TO_60, keys=[(down, down + 0.1, '-')], plan_lag=plan_lag).run(11.)
      shown = d.at(down).ask == (-1, 60)
      assert d.set_speeds() == [80, 60] or d.set_speeds() == [80], f"down at {down:.2f}"
      assert shown or d.set_speeds() == [80], f"down at {down:.2f}, before the 60 was asked for"
      taken.append(d.set_speeds() == [80, 60])
    assert taken == sorted(taken) and taken[-1], "and from a tenth of a second after it appears, always"

  def test_a_step_straight_after_a_limit_was_set_stays(self, mocker):
    """The planner sees the new set speed a frame or two late: active, inactive, active. A '-' in between used to go
    back up by itself (90 set, 89, 90)."""
    class NoCar(Signs):
      CAR_CONTROLLER = False
    for i in range(12):
      up = 11.2 + 0.02 * i
      d = NoCar(mocker, 60, ((0, 60), (10, 90)), keys=[(11, 11.1, '+'), (up - 0.06, up, '-')], plan_lag=3).run(12.)
      assert d.set_speeds() == [60, 90, 89], f"released at {up:.2f}"
      check_the_set_speed(d)


class TestTheBox(ChainBase):
  """When a key is asked for, and when not."""
  def asked(self, d: Signs, a: float, b: float) -> set:
    return {x.ask for x in d.between(a, b)}

  def test_the_question_is_6_seconds_for_one_limit(self, mocker):
    d = self.drive(mocker, 80, TO_60, 18.)
    assert self.asked(d, 0., 10.) == {(0, 0)} and self.asked(d, 10.01, 15.99) == {(-1, 60)} and self.asked(d, 16.06, 18.) == {(0, 0)}

  def test_a_second_limit_starts_its_own_6(self, mocker):
    d = self.drive(mocker, 80, ((0, 80), (10, 70), (14, 60)), 22.)
    assert self.asked(d, 10.01, 13.99) == {(-1, 70)} and self.asked(d, 14.01, 19.99) == {(-1, 60)}
    assert self.asked(d, 20.06, 22.) == {(0, 0)}

  def test_not_where_the_set_speed_goes_up_by_itself(self, mocker):
    d = self.drive(mocker, 80, ((0, 80), (10, 100)), 13., ahead=((6, 9, 100),))
    assert self.asked(d, 0., 13.) == {(0, 0)}
    assert d.at(8.).now_key == 1, "card still takes a + there: it is held for the 100, not a step to 81"
    # touched since it last matched: the change is a question, so the box is right
    d = self.drive(mocker, 80, ((0, 80), (10, 100)), 13., ahead=((6, 9, 100),), keys=[(3, 3.1, '+')])
    assert d.at(8.).ask == (1, 100) and d.at(11.).ask == (1, 100)

  def test_quiet_for_a_second_after_a_limit_was_taken(self, mocker):
    d = self.drive(mocker, 80, TO_60, 14., ahead=((6, 9, 60), (9, 14, 50)), keys=[(7, 7.1, '-')])
    assert d.set_speeds() == [80, 60]
    assert self.asked(d, 10., 10.99) == {(0, 0)} and d.at(11.1).ask == (-1, 50), "the 50 is asked for a second later"

  def test_a_booked_limit_that_is_not_the_one_coming(self, mocker):
    """Held for 50, and the map settles on 60 a second before it counts: the 50 is dropped then, nothing is asked for in
    that second, and then the 60 is."""
    d = self.drive(mocker, 80, TO_60, 14., ahead=((6, 9, 50),), keys=[(7, 7.1, '-')])
    assert all(x.armed == 50 for x in d.between(7.3, 9.))
    assert all(x.armed == 0 and x.ask == (0, 0) and x.dash == 80 for x in d.between(9.3, 10.)), "dropped, and the dash steady"
    assert d.at(11.).ask == (-1, 60)
    assert d.planner is not None and d.planner.sla.now_confirm.last_end == END_OTHER_LIMIT

  def test_the_cancel_works_as_the_key_goes_down(self, mocker):
    d = self.drive(mocker, 80, TO_60, 12., ahead=NOW_60, keys=[(7, 7.1, '-'), (8, 9.6, '+')])
    assert d.at(7.9).armed == 60 and d.at(8.1).armed == 0, "8.0 the key goes down"
    assert d.at(8.2).ask == (-1, 60), "asked again, should he change his mind"


class TestTheAnnouncedNumber(ChainBase):
  """ComingLimit and NowConfirm (the screen's and the planner's 'what is coming') on plain values."""
  @staticmethod
  def run_map(messages, pending=(), v: float = 20., coming=None, hz: int = 20):
    """One map message a second: (limit in force, announced, its distance). `pending`: (from, to, limit). The announced
    limit (0: none) and its distance on every frame."""
    c = coming or ComingLimit()
    out = []
    for i in range(len(messages) * hz):
      t = i / hz
      limit, ahead, dist = messages[int(t)]
      a = c.update(t, map_frame=int(t) + 1, limit=limit, map_ok=True, car_ok=True, standstill=False, v_ego=v,
                   ahead_valid=ahead > 0, ahead_ms=ahead * CV.KPH_TO_MS, ahead_dist=dist, nsw_state=2, is_metric=True,
                   pending=next((p for f, to, p in pending if f <= t < to), 0))
      out.append((a.limit, round(a.dist)) if a is not None else (0, 0))
    return out

  def test_one_message_of_another_number_changes_nothing(self):
    out = self.run_map([(80, 60, 200.), (80, 60, 180.), (80, 50, 160.), (80, 60, 140.), (80, 60, 120.)])
    assert {n for n, _ in out} == {60}
    dist = [d for _, d in out]
    assert dist == sorted(dist, reverse=True) and 120 >= dist[-1] >= 100, "its distance runs down all the while"

  def test_two_in_a_row_change_it(self):
    out = self.run_map([(80, 60, 200.), (80, 60, 180.), (80, 50, 160.), (80, 50, 140.)])
    assert [out[i * 20][0] for i in range(4)] == [60, 60, 60, 50]
    assert out[60] == (50, 140)
    # one each: neither has been said twice in a row, so the first stays for as long as one that is no longer said (2 s)
    out = self.run_map([(80, 60, 200.), (80, 50, 180.), (80, 40, 160.), (80, 50, 140.)])
    assert {n for n, _ in out[:60]} == {60}

  def test_the_first_number_and_the_one_after_a_change_show_at_once(self):
    out = self.run_map([(80, 0, 0.), (80, 60, 60.), (60, 50, 200.)])
    assert out[20] == (60, 60) and out[40] == (50, 200)

  def test_a_waiting_limit_clears_any_other_number(self):
    """The change hold holds a 60 back for its second: an announced 50 is not the next one; an announced 60 is."""
    out = self.run_map([(80, 50, 40.), (80, 50, 20.), (80, 0, 0.)], pending=((1., 2., 60),))
    assert out[19][0] == 50 and {n for n, _ in out[20:40]} == {0}
    out = self.run_map([(80, 60, 40.), (80, 50, 300.), (60, 50, 280.)], pending=((1., 2., 60),))
    assert [out[i][0] for i in (19, 20, 39, 40)] == [60, 60, 60, 50]

  def test_without_the_waiting_limit_as_the_screen_calls_it(self):
    a = [(80, 60, 40.), (80, 0, 0.), (80, 0, 0.)]
    assert self.run_map(a) == self.run_map(a, pending=((0., 9., 0),))

  def test_a_held_press_goes_when_another_limit_settles(self):
    def held(messages, pending=()) -> tuple[list[int], NowConfirm]:
      n, out = NowConfirm(), []
      for i in range(len(messages) * 20):
        t = i / 20
        limit, ahead, dist = messages[int(t)]
        n.update(t, map_ok=True, map_frame=int(t) + 1, ahead_valid=ahead > 0, ahead_ms=ahead * CV.KPH_TO_MS, ahead_dist=dist,
                 nsw_state=2, car_ok=True, v_ego=20., standstill=False, limit=limit, is_metric=True,
                 pending=next((p for f, to, p in pending if f <= t < to), 0))
        if i == 1:
          assert n.arm(t, 60, False)
        out.append(n.armed)
      return out, n
    # the map waits with another one: at once
    out, n = held([(80, 60, 40.), (80, 0, 0.)], ((1., 2., 70),))
    assert out[19] == 60 and out[20] == 0 and n.last_end == END_OTHER_LIMIT
    # it waits with the held one: kept
    assert set(held([(80, 60, 40.), (80, 0, 0.)], ((1., 2., 60),))[0][1:]) == {60}
    # another one announced: from its second message
    out, _ = held([(80, 60, 40.), (80, 50, 300.), (80, 50, 280.)])
    assert out[39] == 60 and out[40] == 0
    # the held one begins with the next one already announced: SLA takes it on that frame, so it must still be there
    out, _ = held([(80, 60, 40.), (80, 50, 300.), (60, 50, 280.)])
    assert out[40] == 60


class TestAnyDrive(ChainBase):
  """Made-up drives nobody thought of: keys at any moment, limits and announcements of any kind."""
  @parameterized.expand([(i,) for i in range(92, 100)], names=["seed"])     # 94, 96 and 97 found a fault
  def test_the_rules_hold(self, mocker, seed):
    class NoCar(Signs):
      CAR_CONTROLLER = False
    rng = random.Random(seed)
    for _ in range(3):
      limits, ahead, keys = [(0, 80)], [], []
      t = 4
      while t < 36:
        kph = rng.choice((40, 50, 60, 70, 80, 90, 100, 110))
        limits.append((t, kph))
        if rng.random() < 0.7:
          a = max(t - rng.randint(2, 5), limits[-2][0])
          ahead.append((a, t - 1, kph if rng.random() < 0.8 else rng.choice((50, 60, 70))))
        t += rng.randint(2, 9)
      t = 1.
      while t < 38.:
        hold = rng.choice((0.06, 0.1, 0.15, 0.3, 0.9, 1.7))
        keys.append((round(t, 2), round(t + hold, 2), rng.choice('+--')))
        t += hold + rng.choice((0.08, 0.15, 0.4, 1., 2.5, 4.))
      set_kph = rng.choice((60, 80, 100))
      check_the_set_speed(NoCar(mocker, set_kph, limits, ahead=ahead, keys=keys, v_kph=((0, set_kph), (1, 80)),
                                plan_lag=rng.randint(1, 4)).run(40.))


class TestTheDash(ChainBase):
  """The number on the dash: steady is the set speed, flashing is not set yet. `flashes()` is what controlsd sends the car,
  the bytes are what the car controller puts on the bus."""
  @staticmethod
  def flashes(d: Signs) -> list[tuple[int, float, float]]:
    """(the number, from, to) of each unbroken flash, to 0.1 s."""
    out = []
    for number, xs in itertools.groupby(d.log, key=lambda x: x.flash):
      ticks = list(xs)
      if number:
        out.append((number, round(ticks[0].t, 1), round(ticks[-1].t, 1)))
    return out

  def test_an_ignored_question_flashes_for_its_6_seconds(self, mocker):
    d = self.drive(mocker, 80, TO_60, 18.)
    assert self.flashes(d) == [(60, 10., 16.)]
    assert {x.dash for x in d.between(0.2, 10.)} == {80} and {x.dash for x in d.between(16.2, 18.)} == {80}
    # 0.4 s of 60, 0.2 s of nothing, never the 80 in between
    shown = [(n, round(len(list(g)) * 0.01, 1)) for n, g in itertools.groupby(d.between(10.2, 15.9), key=lambda x: x.dash)]
    assert {n for n, _ in shown} == {60, DASH_BLANK}
    assert set(shown[1:-1]) == {(60, 0.4), (DASH_BLANK, 0.2)}

  def test_an_answer_is_steady_at_once(self, mocker):
    d = self.drive(mocker, 80, TO_60, 14., keys=((11, 11.1, '-'),))
    assert self.flashes(d) == [(60, 10., 11.2)]
    assert 80 not in {x.dash for x in d.between(10.2, 14.)}, "the old number never comes back"
    assert {x.dash for x in d.between(11.3, 14.)} == {60}

  def test_the_offer_before_the_sign_is_steady(self, mocker):
    """38 of 104 of those boxes in his drives came to nothing."""
    d = self.drive(mocker, 80, ((0, 80),), 12., ahead=NOW_60)
    assert {x.ask for x in d.between(6.1, 9.)} == {(-1, 60)}
    assert self.flashes(d) == [] and {x.dash for x in d.between(0.2, 12.)} == {80}

  @parameterized.expand([
    ('a second limit', 80, ((0, 80), (10, 70), (14, 60)), (), (), [(70, 10., 14.), (60, 14., 20.)], {}),
    ('an early press', 80, TO_60, ((7, 7.1, '-'),), NOW_60, [(60, 7.2, 10.)], {}),
    ('cancelled: not again for this limit', 80, TO_60, ((7, 7.1, '-'), (8, 8.1, '+')), NOW_60, [(60, 7.2, 8.1)], {}),
    ('cancelled and pressed again', 80, TO_60, ((7, 7.1, '-'), (8, 8.1, '+'), (8.8, 8.9, '-')), NOW_60,
     [(60, 7.2, 8.1), (60, 9., 10.)], {}),
    ('cancelled, wanted after all, and the limit comes late', 80, ((0, 80), (15, 60)),
     ((5, 5.1, '-'), (5.5, 5.6, '+'), (6, 6.1, '-')), ((4, 6, 60),), [(60, 5.2, 5.6), (60, 6.2, 11.7), (60, 15., 21.)], {}),
    ('cancelled 15 s and more before', 80, ((0, 80), (22, 60)), ((5, 5.1, '-'), (5.5, 5.6, '+')), ((4, 6, 60),),
     [(60, 5.2, 5.6), (60, 22., 23.)], {}),
    ('cancelled, and another limit comes', 60, ((0, 60), (10, 80)), ((7, 7.1, '-'), (8.8, 9., '+')), ((6, 9, 50),),
     [(50, 7.2, 8.9), (80, 10., 16.)], {}),
    ('booked 50, 60 comes', 80, TO_60, ((7, 7.1, '-'),), ((6, 9, 50),), [(50, 7.2, 9.1), (60, 10., 16.)], {}),
    ('by itself', 80, ((0, 80), (10, 100)), (), ((6, 9, 100),), [], {}),
    ('cruise switched on far from the limit', 105, ((0, 60),), (), (), [], {'engage_at': 5.}),
    ('... and that limit changes while it is asked for', 105, ((0, 60), (8, 80)), (), (), [(80, 8., 14.)],
     {'engage_at': 5., 'v_kph': ((0, 105), (6, 90))}),
    ('the first limit comes 7 s after cruise on', 105, ((0, 0), (12, 50)), (), (), [],
     {'engage_at': 5., 'v_kph': ((0, 105), (6, 60))}),
    ('... and the one after it', 105, ((0, 0), (12, 50), (16, 40)), (), (), [(40, 16., 22.)],
     {'engage_at': 5., 'v_kph': ((0, 105), (6, 60))}),
    ('25 km/h over it', 90, ((0, 90), (10, 50)), (), (), [], {'v_kph': ((0, 90), (1, 76))}),
    ('24 km/h over it', 90, ((0, 90), (10, 50)), (), (), [(50, 10., 16.)], {'v_kph': ((0, 90), (1, 74))}),
  ], names=["name", "set_kph", "limits", "keys", "ahead", "want", "kw"])
  def test_when(self, mocker, name, set_kph, limits, keys, ahead, want, kw):
    d = self.drive(mocker, set_kph, limits, 23., keys=keys, ahead=ahead, **kw)
    got = self.flashes(d)
    assert [n for n, _, _ in got] == [n for n, _, _ in want], (name, got)
    assert all(abs(a - x) <= 0.15 and abs(b - y) <= 0.15 for (_, a, b), (_, x, y) in zip(got, want, strict=True)), (name, got)
    check_the_dash(d)

  def test_a_quiet_question_is_still_asked_and_says_why(self, mocker):
    d = self.drive(mocker, 105, ((0, 60),), 14., engage_at=5.)
    assert {x.ask for x in d.between(5.7, 11.4)} == {(-1, 60)}
    assert {x.quiet for x in d.between(5.7, 11.4)} == {sla_module.QUIET_FIRST} and d.at(12.).quiet == 0
    d = self.drive(mocker, 90, ((0, 90), (10, 50)), 14., v_kph=((0, 90), (1, 88)), keys=((12, 12.1, '-'),))
    assert d.at(11.).ask == (-1, 50) and d.at(11.).quiet == sla_module.QUIET_FAR_ABOVE
    assert d.set_speeds()[-1] == 50, "the press counts as ever"
    d = self.drive(mocker, 80, TO_60, 14., ahead=NOW_60, keys=((7, 7.1, '-'), (8, 8.1, '+')))
    assert d.at(11.).ask == (-1, 60) and d.at(11.).quiet == sla_module.QUIET_CANCELLED

  def test_the_switch(self, mocker):
    self.params.put_bool("SpeedLimitDashFlash", False, block=True)
    d = self.drive(mocker, 80, TO_60, 18.)
    assert self.flashes(d) == [] and {x.dash for x in d.between(0.2, 18.)} == {80}
    assert d.at(12.).ask == (-1, 60) and d.at(12.).quiet == sla_module.QUIET_OFF, "the comma asks all the same"
    d = self.drive(mocker, 80, TO_60, 13., ahead=NOW_60, keys=((7, 7.1, '-'),))
    assert self.flashes(d) == [(60, 7.2, 10.)], "an early press flashes as before"

  def test_it_is_on_by_default(self):
    assert self.params.get("SpeedLimitDashFlash", return_default=True) is True

  def test_cruise_off_ends_it(self, mocker):
    class Off(Signs):
      def engaged(self, t: float) -> bool:
        return t < 12.
    d = Off(mocker, 80, TO_60).run(16.)
    assert d.at(11.9).flash == 60
    assert all(x.flash == 0 and x.ask == (0, 0) for x in d.between(12.1, 16.))
    assert {x.dash for x in d.between(12.2, 16.)} == {DASH_BLANK}

  def test_the_first_limit_after_cruise_comes_back_is_quiet_again(self, mocker):
    class OffAndOn(Signs):
      def engaged(self, t: float) -> bool:
        return not 6. <= t < 8.
    d = OffAndOn(mocker, 80, TO_60).run(17.)
    assert d.at(11.).quiet == sla_module.QUIET_NO and d.at(11.).flash == 60, "the 80 was dealt with as cruise came back"
    d = OffAndOn(mocker, 105, ((0, 105), (7, 90))).run(16.)
    assert d.at(9.).ask == (-1, 90) and d.at(9.).quiet == sla_module.QUIET_FIRST
    assert all(x.flash == 0 for x in d.log)

  def test_a_planner_that_stops_ends_it(self, mocker):
    """The last plan says 'flash 60' for ever: controlsd stops when the plan is no longer arriving."""
    d = Signs(mocker, 80, TO_60)
    d.plan_dead_from = 12.
    d.run(20.)
    assert d.at(12.4).flash == 60 and all(x.flash == 0 for x in d.between(12.6, 20.))
    assert {x.dash for x in d.between(12.8, 20.)} == {80}

  def test_no_drive_breaks_the_rule(self, mocker):
    for c in CASES:
      check_the_dash(self.drive(mocker, c.set_kph, c.limits, c.seconds, keys=c.keys, ahead=c.ahead, **c.kw))


class TestImperial(ChainBase):
  def test_the_same_in_miles(self, mocker):
    self.params.put_bool("IsMetric", False, block=True)
    mph = CV.MPH_TO_KPH
    d = self.drive(mocker, 45 * mph, ((0, 45 * mph), (10, 35 * mph)), 14., keys=((11, 11.1, '-'),))
    assert d.at(10.8).ask == (-1, 35) and d.at(10.8).flash == round(35 * mph)
    assert d.set_speeds() == [72, 56]
