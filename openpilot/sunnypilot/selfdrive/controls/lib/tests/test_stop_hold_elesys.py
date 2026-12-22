"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU): upstream's StopHold (#2178) keeps a stop 0.1 s past its release. It is bypassed on HONDA_ELESYS,
whose stop release must stay in the frame it always came (e2e_stop.py, stop_gap.py, elesys_stop.py); every other car has
it. The last two tests run the real planner.
"""
from typing import Any, cast

from opendbc.car.honda.values import HONDA_ELESYS
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.tests.test_accel_boost import OTHER_CAR, PARAM, THIS_CAR, build_sm, planner
from openpilot.sunnypilot.selfdrive.controls.lib.longitudinal_planner import NoStopHold
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import RELEASE_DEBOUNCE_FRAMES, StopHold

# the model's stop flag, frame by frame: stops of one and two frames, a one-frame release, then a lasting one
STOPS = [False, True, False, False, False, True, True, False, True, False, False, False]
HELD = RELEASE_DEBOUNCE_FRAMES - 1


def _plan(pl) -> list[bool]:
  """The stop the planner publishes, per frame, for the model's STOPS (nothing else here asks for a stop)."""
  pl.update(cast(Any, build_sm(engaged=False)))
  out = []
  for stop in STOPS:
    sm = build_sm()
    model = sm['modelV2'].as_builder()
    model.action.shouldStop = stop
    sm['modelV2'] = model.as_reader()
    pl.update(cast(Any, sm))
    out.append(bool(pl.output_should_stop))
  return out


class TestStopHoldElesys(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    # e2e_stop.py off: the model's flag reaches the plan as it is, so only StopHold can change it
    Params().put_bool("HondaDynamicTuningEnabled", False, block=True)

  def tearDown(self):
    Params().remove(PARAM)
    Params().remove("HondaDynamicTuningEnabled")
    super().tearDown()

  def test_bypassed_on_this_car_only(self):
    assert THIS_CAR in HONDA_ELESYS and OTHER_CAR not in HONDA_ELESYS
    assert type(planner(THIS_CAR).stop_hold) is NoStopHold
    assert type(planner(OTHER_CAR).stop_hold) is StopHold

  def test_with_the_red_light_entry_built_too(self):
    Params().put_bool("HondaDynamicTuningEnabled", True, block=True)
    pl = planner(THIS_CAR)
    assert pl.e2e_stop is not None and type(pl.stop_hold) is NoStopHold

  def test_this_cars_plan_releases_in_the_models_frame(self):
    assert _plan(planner(THIS_CAR)) == STOPS

  def test_another_cars_plan_keeps_upstreams_debounce(self):
    want = [stop or any(STOPS[max(0, k - HELD):k]) for k, stop in enumerate(STOPS)]
    assert want != STOPS
    assert _plan(planner(OTHER_CAR)) == want
