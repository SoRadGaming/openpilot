"""FORK: a dropped camera frame is not a localizer fault (commaai/openpilot#39701), and calibrationd does not make five bad
cycles out of one. The real main() of locationd and of calibrationd on the real SubMaster, fed by hand at 20 Hz."""
import contextlib
import random
from unittest import mock

import openpilot.cereal.messaging as messaging
from opendbc.car.structs import car
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.locationd import calibrationd, locationd
from openpilot.selfdrive.locationd.locationd import HandleLogResult

T0, DT = 1000., 0.05  # cameraOdometry's 20 Hz
SETTLED = 40  # good cycles before a fault: past the start, with the buffer empty
CALIBRATION_CYCLE = 1  # calibrationd's 4 Hz, on these cycles mod 5


class EndOfRow(Exception):
  pass


def row(*valid: bool, service='cameraOdometry') -> list[dict[str, bool]]:
  """One dict per cycle, service -> valid of the messages that arrive: `valid` for `service`, the others good."""
  cycles = [{'carState': True, 'cameraOdometry': True} | {service: v} for v in valid]
  for cycle in cycles[CALIBRATION_CYCLE::5]:
    cycle['extrinsicsCalibration'] = True
  return cycles


def run_main(process, cycles, handled=lambda cycle: HandleLogResult.SUCCESS):
  """Returns what the process sent, as (cycle, message), and the cycles whose cameraOdometry the filter was given.
  handled: what the filter answers to the cameraOdometry of a cycle."""
  now, sent, filtered = -1, [], []

  def message(service, valid=True):
    msg = messaging.new_message(service, valid=valid, logMonoTime=int((T0 + now * DT) * 1e9))
    if service == 'cameraOdometry':
      for field in ('trans', 'rot', 'transStd', 'rotStd'):
        setattr(msg.cameraOdometry, field, [0.1] * 3)
    return msg.as_reader()

  class FedSubMaster(messaging.SubMaster):
    def update(self, timeout=100):
      nonlocal now
      now += 1
      if now == len(cycles):
        raise EndOfRow
      self.update_msgs(T0 + now * DT, [message(s, valid) for s, valid in cycles[now].items() if s in self.services])

  class Estimator:
    def __init__(self, debug):
      pass

    def handle_log(self, t, which, msg):
      if which == 'cameraOdometry':
        filtered.append(now)
        return handled(now)
      return HandleLogResult.SUCCESS

    def get_msg(self, sensors_valid, inputs_valid, filter_initialized):
      msg = messaging.new_message('deviceMotion', valid=filter_initialized)
      msg.deviceMotion.inputsOK = inputs_valid
      return msg

  pub_master = mock.Mock()
  pub_master.send.side_effect = lambda service, msg: sent.append((now, msg))
  with contextlib.ExitStack() as patches:
    for target, name, new in (
      (messaging, 'SubMaster', FedSubMaster),
      (messaging, 'PubMaster', lambda *_: pub_master),
      (messaging, 'sub_sock', lambda service, **_: service),
      (messaging, 'drain_sock', lambda service: [message(service)]),
      (process, 'config_realtime_process', mock.DEFAULT),
      (locationd, 'LocationEstimator', Estimator),
      (locationd.time, 'monotonic', lambda: T0 + now * DT),
    ):
      patches.enter_context(mock.patch.object(target, name, new))
    with contextlib.suppress(EndOfRow):
      process.main()
  return sent, filtered


def inputs_ok(cycles, **kwargs) -> list[bool]:
  return [msg.deviceMotion.inputsOK for _, msg in run_main(locationd, cycles, **kwargs)[0]]


def calibration_valid(cycles) -> dict[int, bool]:
  return {cycle: msg.valid for cycle, msg in run_main(calibrationd, cycles)[0]}


class TestLocationdMsgValidity(OpenpilotTestCase):
  def test_the_start_is_as_before(self):
    # before, inputsOK was all_valid() itself: bad until every service has sent a valid message
    for bad in range(12):
      self.assertEqual(inputs_ok(row(*[False] * bad, *[True] * 8)), [i >= max(bad, CALIBRATION_CYCLE) for i in range(bad + 8)])
    # and a start that comes and goes shows as it is
    self.assertEqual(inputs_ok(row(False, False, True, False, True, False, True)), [False, False, True, False, True, False, True])
    never_sent = [{'carState': True, 'cameraOdometry': True}] * 30
    self.assertNotIn(True, inputs_ok(never_sent))

  def test_one_or_two_bad_cycles_are_not_a_fault_and_never_reach_the_filter(self):
    given = run_main(locationd, row(*[True] * (SETTLED + 12)))[1]
    self.assertEqual(given, list(range(given[0], SETTLED + 12)))
    self.assertLess(given[0], SETTLED)
    for service in ('cameraOdometry', 'carState'):
      for bad in (1, 2):
        sent, filtered = run_main(locationd, row(*[True] * SETTLED, *[False] * bad, *[True] * (12 - bad), service=service))
        self.assertTrue(all(msg.deviceMotion.inputsOK for cycle, msg in sent if cycle >= CALIBRATION_CYCLE), (service, bad))
        if service == 'cameraOdometry':
          self.assertEqual(filtered, [i for i in given if not SETTLED <= i < SETTLED + bad])

  def test_a_real_fault_shows_100_ms_after_its_first_bad_cycle(self):
    for service in ('cameraOdometry', 'carState'):
      ok = inputs_ok(row(*[True] * SETTLED, *[False] * 60, *[True] * 3, service=service))
      self.assertEqual(ok[CALIBRATION_CYCLE:], [True] * (SETTLED + 2 - CALIBRATION_CYCLE) + [False] * 58 + [True] * 3, service)

  def test_bad_and_good_in_turn_show_within_400_ms(self):
    ok = inputs_ok(row(*[True] * SETTLED, *[False, True] * 20))
    self.assertEqual(ok.index(False, CALIBRATION_CYCLE), SETTLED + 8)

  def test_it_never_faults_on_a_good_cycle(self):
    rng = random.Random(39701)
    for bad_share in (0.05, 0.3, 0.6):
      valid = [rng.random() > bad_share for _ in range(400)]
      ok = inputs_ok(row(*valid))
      self.assertFalse([i for i, v in enumerate(valid) if v and not ok[i] and i >= CALIBRATION_CYCLE])

  def test_failed_observations_still_drop_the_inputs(self):
    # the other half of inputsOK, its limit and its timing untouched: the tenth failed observation in a row
    first = run_main(locationd, row(*[True] * SETTLED))[1][0]
    ok = inputs_ok(row(*[True] * SETTLED), handled=lambda cycle: HandleLogResult.TIMING_INVALID)
    self.assertEqual(ok.index(False, CALIBRATION_CYCLE), first + 9)
    self.assertNotIn(True, ok[first + 9:])

  def test_a_long_fault_clears_ten_seconds_after_its_end(self):
    # commaai/openpilot#39732: the count of rejected observations had no upper end, so a minute of them took 15 minutes to clear
    for bad_s in (0.5, 5, 60):
      end = SETTLED + round(bad_s / DT)
      ok = inputs_ok(row(*[True] * (end + round(15 / DT))),
                     handled=lambda cycle, end=end: HandleLogResult.TIMING_INVALID if SETTLED <= cycle < end else HandleLogResult.SUCCESS)
      # the fault shows with its tenth observation, as before, and for as long as it lasts
      self.assertEqual(ok.index(False, CALIBRATION_CYCLE), SETTLED + 9)
      self.assertNotIn(True, ok[SETTLED + 9:end])
      self.assertIn(True, ok[end:], bad_s)
      self.assertAlmostEqual((ok.index(True, end) - end) * DT, 10, delta=0.2)


class TestCalibrationdMsgValidity(OpenpilotTestCase):
  def setup_method(self):
    Params().put("CarParams", car.CarParams.new_message().to_bytes(), block=True)

  def test_one_dropped_frame_on_any_cycle_shows_nowhere(self):
    for phase in range(5):
      cycles = row(*[i != SETTLED + phase for i in range(SETTLED + 20)])
      calibration = calibration_valid(cycles)
      self.assertEqual(sorted(calibration), list(range(0, len(cycles), 5)))
      self.assertTrue(all(valid for cycle, valid in calibration.items() if cycle > 5), phase)
      # and in locationd, which reads each calibration on the cycle after it was sent
      for i, cycle in enumerate(cycles):
        cycle.pop('extrinsicsCalibration', None)
        if i - 1 in calibration:
          cycle['extrinsicsCalibration'] = calibration[i - 1]
      self.assertNotIn(False, inputs_ok(cycles)[10:], phase)

  def test_an_invalid_calibration_is_five_bad_cycles(self):
    # why calibrationd needs the buffer as well: it sends at 4 Hz, and locationd's own buffer must not hide five bad cycles
    cycles = row(*[True] * (SETTLED + 20))
    cycles[SETTLED + CALIBRATION_CYCLE]['extrinsicsCalibration'] = False
    bad = [i for i, ok in enumerate(inputs_ok(cycles)) if not ok and i >= CALIBRATION_CYCLE]
    self.assertEqual(bad, [SETTLED + CALIBRATION_CYCLE + i for i in (2, 3, 4)])

  def test_the_start_and_a_real_fault_are_told(self):
    for service in ('cameraOdometry', 'carState'):
      calibration = calibration_valid(row(*[False] * 12, *[True] * SETTLED, *[False] * 20, service=service))
      for cycle, valid in calibration.items():
        self.assertEqual(valid, 12 <= cycle < 12 + SETTLED + 2, (service, cycle))

  def test_a_service_that_stops_is_told_at_once(self):
    cycles = row(*[True] * (SETTLED + 10))
    for cycle in cycles[SETTLED:]:
      cycle.pop('carState')
    calibration = calibration_valid(cycles)
    self.assertTrue(calibration[SETTLED])
    self.assertFalse(calibration[SETTLED + 5])
