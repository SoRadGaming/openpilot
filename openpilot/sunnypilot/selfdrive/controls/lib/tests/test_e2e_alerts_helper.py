"""FORK(UPSTREAM-FIX): the green-light and "lead has driven off" chimes sound in a forward gear only (sunnypilot pull request
2135, by TechArts): on this car D and S, and L should a car send it; never in P, R or N."""
from types import SimpleNamespace

import openpilot.cereal.messaging as messaging
from opendbc.car.honda.carstate import CarState
from opendbc.car.honda.interface import CarInterface
from opendbc.car.honda.values import CAR
from opendbc.car.structs import car
from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.selfdrive.controls.lib.e2e_alerts_helper import E2EAlertsHelper, GREEN_LIGHT_X_THRESHOLD
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP

GEARS = set(car.CarState.GearShifter.schema.enumerants)
FORWARD = {'drive', 'sport', 'low', 'brake', 'eco', 'manumatic'}
# this car's gearbox message: (GEAR_SHIFTER, GEAR) as each lever position sends them. It has no code for L
LEVER = {'P': (1, 0), 'R': (2, 0), 'N': (4, 0), 'D': (8, 4), 'S': (0, 26)}


def make_sm(gear, v_ego=0.0, path_end=5.0, lead_d=None):
  cs = messaging.new_message('carState')
  cs.carState = car.CarState.new_message(standstill=v_ego < 0.1, vEgo=v_ego, gearShifter=gear)
  lead = SimpleNamespace(present=lead_d is not None, dRel=lead_d or 0.0, radarTrackId=1)
  return {
    'carState': cs.as_reader().carState,
    'carControl': SimpleNamespace(enabled=False),
    'modelV2': SimpleNamespace(position=SimpleNamespace(x=[0.0, path_end])),
    'radarState': SimpleNamespace(leadOne=lead),
  }


class TestE2EAlertsHelper(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    params = Params()
    params.put_bool("GreenLightAlert", True, block=True)
    params.put_bool("LeadDepartAlert", True, block=True)
    self.helper = E2EAlertsHelper()

  def chimes(self, gear, seconds, **kw):
    events, count = EventsSP(), 0
    for _ in range(round(seconds / DT_MDL)):
      self.helper.update(make_sm(gear, **kw), events)
      count += len(events.names)
      events.clear()
    return count

  def light_turns_green(self, gear):
    self.chimes(gear, 1.0, v_ego=10.0)
    self.assertEqual(self.chimes(gear, 4.0), 0, gear)
    return self.chimes(gear, 2.0, path_end=GREEN_LIGHT_X_THRESHOLD + 20.0)

  def lead_drives_off(self, gear):
    self.chimes(gear, 1.0, v_ego=10.0, lead_d=4.0)
    self.assertEqual(self.chimes(gear, 4.0, lead_d=4.0), 0, gear)
    return self.chimes(gear, 2.0, lead_d=6.0)

  def test_every_gear(self):
    self.assertEqual(GEARS - FORWARD, {'unknown', 'park', 'reverse', 'neutral'})
    for gear in sorted(GEARS):
      self.assertEqual(self.light_turns_green(gear), gear in FORWARD, gear)
      self.assertEqual(self.lead_drives_off(gear), gear in FORWARD, gear)

  def test_out_of_park_with_the_road_already_open(self):
    self.chimes('drive', 1.0, v_ego=10.0)
    self.assertEqual(self.chimes('park', 10.0, path_end=60.0), 0)
    self.assertEqual(self.chimes('drive', 5.0, path_end=60.0), 1)

  def test_this_cars_lever(self):
    fp = {bus: {} for bus in range(8)}
    fp[0][0x188] = 8
    args = (CAR.HONDA_ACCORD_9G_AU, fp, [], False, False, False)
    CP = CarInterface.get_params(*args)
    CS = CarState(CP, CarInterface.get_params_sp(CP, *args))
    got = {}
    for lever, (shifter, gear) in LEVER.items():
      got[lever] = bool(self.light_turns_green(CS.update_gear_elesys(shifter, gear)))
    self.assertEqual(got, {'P': False, 'R': False, 'N': False, 'D': True, 'S': True})
