"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(SPEED-LIMIT): limit-1227 - what Speed Limit Assist asks the driver, from the map to the dash and back to the set
speed, run through every process (speed_limit_chain.py).
"""
import itertools

import openpilot.cereal.messaging as messaging
from openpilot.cereal import custom
from openpilot.common.parameterized import parameterized
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.common import Policy
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.tests.speed_limit_chain import AssistState, Signs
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
    assert (assist.askKey, assist.askTarget) == (0, 0)
    fields = custom.LongitudinalPlanSP.SpeedLimit.Assist.schema.fields
    order = {name: f.proto.ordinal.explicit for name, f in fields.items()}
    assert order['armEnd'] == 12 and (order['askKey'], order['askTarget']) == (13, 14), order

  def test_no_assist_no_question(self, mocker):
    self.params.put("SpeedLimitMode", 1, block=True)     # information only
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60)
    assert all(x.ask == (0, 0) for x in d.log) and d.set_speeds() == [80]


class TestTheChain(ChainBase):
  """The drive itself: the timing the cases below are written for, and the dash's own pattern."""
  def test_a_limit_counts_on_its_second(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], seconds=11.)
    assert next(x.t for x in d.log if x.limit == 60) == 10.
    assert [len(list(g)) for v, g in itertools.groupby(x.dash for x in d.between(1., 11.))] == [1000], "80 all the time"

  def test_an_early_press_flashes_on_the_dash(self, mocker):
    d = self.drive(mocker, 80, [(0, 80), (10, 60)], ahead=NOW_60, keys=[(7, 7.1, '-')])
    flashing = [(v, len(list(g))) for v, g in itertools.groupby(x.dash for x in d.between(7.3, 9.9))]
    assert {v for v, _ in flashing} == {60, 255}, "the new number and dark, never the 80"
    assert set(flashing[1:-1]) == {(60, 40), (255, 20)}, "0.4 s lit, 0.2 s dark"
    assert {x.dash for x in d.between(10.1, 14.)} == {60}, "steady once it is the set speed"
