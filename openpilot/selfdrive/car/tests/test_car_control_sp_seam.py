"""The carControlSP seam card crosses every frame.

Since sunnypilot #2146 (sync1207) card hands CI.apply the capnp READER of carControlSP, as SubMaster gives it. push20
first rebuilt it as a structs.CarControlSP dataclass by hand (convert_carControlSP(), now gone), and that conversion
once missed a nested struct: when lateralControl was added (routes 15646e8515eda1a7 b5-b8) card died on
CC_SP.lateralControl.integrator every frame. With card down, the panda keeps blocking the stock SCM_BUTTONS (0x1A6)
that only card re-sends to the Elesys radar, the radar loses the car, and it latches ACC and CMBS faults.

With the reader there is no conversion left to miss, but every attribute the Honda CarController reads must answer on a
reader, and the car must get exactly the frames push20's dataclass gave it. So this drives the real HONDA_ACCORD_9G_AU
CarInterface.apply - card's own call - with carControlSP as it arrives over messaging and with the dataclass push20
built from it, and checks the frames are the same; that lateralControl reaches 0x500 (SP_HUD_STATUS: OP_SATURATED,
INTEGRATOR, INTEGRATOR_FROZEN) and the 'now' flash (speedLimitNowFlash) reaches the HUD, both as on push20. opendbc's
test_elesys.py TestElesysCarControlSPReader runs the CarController on both shapes one level down.

The other direction, CarStateSP dataclass -> capnp (convert_to_capnp), card still converts: checked below too.

Runs under tools/test_runner.py (unittest).
"""
import ast
import unittest
from pathlib import Path

import numpy as np

import openpilot.cereal.messaging as messaging
from opendbc.car import structs
from opendbc.car.honda.interface import CarInterface
from opendbc.car.honda.tests.test_elesys_stock_acc import _FakeCS, _params
from openpilot.selfdrive.car import helpers
from openpilot.selfdrive.car.helpers import convert_to_capnp

CARD = Path(__file__).resolve().parents[1] / "card.py"
SP_HUD_STATUS = 0x500
ACC_HUD = 0x30C
SKIP = (0x17C,)   # never compared or read here
FRAMES = 600


def _state(i: int, **override) -> dict:
  f32 = lambda x: float(np.float32(x))  # noqa: E731 - the capnp Float32 and the dataclass then carry the same value
  s = {"mads_enabled": (i // 40) % 2 == 0, "mads_available": (i // 90) % 2 == 0, "integrator": f32(0.8 * np.cos(i / 29.0)),
       "steer_saturated": (i // 33) % 2 == 1, "integrator_frozen": (i // 21) % 3 == 0,
       "flash": 27.75 if (i // 120) % 2 else 0.0}
  s.update(override)
  return s


def _reader(s: dict):
  """carControlSP as card's SubMaster hands it over: published, serialized, read back."""
  msg = messaging.new_message('carControlSP')
  m = msg.carControlSP
  m.mads.enabled, m.mads.available = s["mads_enabled"], s["mads_available"]
  m.lateralControl.integrator = s["integrator"]
  m.lateralControl.steerSaturated = s["steer_saturated"]
  m.lateralControl.integratorFrozen = s["integrator_frozen"]
  m.speedLimitNowFlash = s["flash"]
  return messaging.log_from_bytes(msg.to_bytes()).carControlSP


def _dataclass(s: dict) -> structs.CarControlSP:
  """What push20's convert_carControlSP() built from the same message."""
  c = structs.CarControlSP()
  c.mads.enabled, c.mads.available = s["mads_enabled"], s["mads_available"]
  c.lateralControl.integrator = s["integrator"]
  c.lateralControl.steerSaturated = s["steer_saturated"]
  c.lateralControl.integratorFrozen = s["integrator_frozen"]
  c.speedLimitNowFlash = s["flash"]
  return c


def _car_control(i: int):
  """carControl as card's SubMaster hands it over."""
  msg = messaging.new_message('carControl')
  cc = msg.carControl
  cc.enabled = True
  cc.latActive = (i // 50) % 3 != 0
  cc.longActive = (i // 70) % 2 == 0
  cc.actuators.torque = float(np.sin(i / 37.0))
  cc.actuators.accel = float(-2.0 * np.sin(i / 53.0))
  cc.hudControl.speedVisible = True
  cc.hudControl.setSpeed = 25.0
  cc.hudControl.leadVisible = i % 2 == 0
  cc.hudControl.lanesVisible = True
  return messaging.log_from_bytes(msg.to_bytes()).carControl


def _drive(shape, state=_state, frames: int = FRAMES) -> list[list[tuple[int, bytes, int]]]:
  """card's CI.apply, frame by frame, on the Elesys Accord with openpilot longitudinal (the comma pedal)."""
  CP, CP_SP = _params()
  CI = CarInterface(CP, CP_SP)
  CI.CS = _FakeCS()   # what CarController.update() reads from CarState
  out = []
  for i in range(frames):
    _, sends = CI.apply(_car_control(i), shape(state(i)), i * int(1e7))
    frames = [(m[0], bytes(m[1]), m[2]) if isinstance(m, tuple) else (m.address, bytes(m.dat), m.src) for m in sends]
    out.append([f for f in frames if f[0] not in SKIP])
  return out


def _changed(a, b) -> set[int]:
  """The addresses whose frames differ between two drives."""
  return {x[0] for fa, fb in zip(a, b, strict=True) for x in set(fa) ^ set(fb)}


class TestCarControlSPSeam(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.reader = _drive(_reader)

  def test_card_hands_ci_apply_the_reader(self):
    src = CARD.read_text(encoding="utf-8")
    tree = ast.parse(src)
    update = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "controls_update")
    calls = [ast.unparse(c) for c in ast.walk(update) if isinstance(c, ast.Call) and ast.unparse(c.func) == "self.CI.apply"]
    self.assertEqual(calls, ["self.CI.apply(CC, CC_SP, now_nanos)"])
    self.assertIn("self.controls_update(CS, self.sm['carControl'], self.sm['carControlSP'])", src)
    self.assertFalse(hasattr(helpers, "convert_carControlSP"), "no conversion left to miss a field")

  def test_the_reader_sends_what_push20s_dataclass_sent(self):
    self.assertEqual(self.reader, _drive(_dataclass))
    self.assertEqual(sum(a == SP_HUD_STATUS for f in self.reader for a, _, _ in f), FRAMES // 10, "0x500 at 10 Hz")

  def test_lateral_control_reaches_0x500_and_nothing_else(self):
    for field in ("steer_saturated", "integrator_frozen"):
      with self.subTest(field=field):
        flipped = _drive(_reader, lambda i, field=field: _state(i, **{field: not _state(i)[field]}))
        self.assertEqual(_changed(self.reader, flipped), {SP_HUD_STATUS})
    zero = _drive(_reader, lambda i: _state(i, integrator=0.0))
    self.assertEqual(_changed(self.reader, zero), {SP_HUD_STATUS})

  def test_the_now_flash_reaches_the_hud(self):
    never = _drive(_reader, lambda i: _state(i, flash=0.0))
    changed = _changed(self.reader, never)
    self.assertEqual(changed, {ACC_HUD}, "the cluster's set speed, and nothing else")
    self.assertEqual(_changed(_drive(_dataclass), _drive(_dataclass, lambda i: _state(i, flash=0.0))), changed,
                     "the same frames as push20's")

  def test_a_default_message(self):
    """The expression that took card down, on a default message, and a drive on default messages."""
    def blank(_):
      return messaging.log_from_bytes(messaging.new_message('carControlSP').to_bytes()).carControlSP
    default = blank(None)
    self.assertEqual(default.lateralControl.integrator, 0.0)
    self.assertFalse(default.lateralControl.steerSaturated)
    self.assertEqual(default.speedLimitNowFlash, 0.0)
    self.assertEqual(_drive(blank, frames=50), _drive(lambda _: structs.CarControlSP(), frames=50))


class TestCarStateSPToCapnp(unittest.TestCase):
  """card's other direction: the CarStateSP dataclass it publishes as capnp (convert_to_capnp)."""

  def test_linbus_gateway(self):
    cs_sp = structs.CarStateSP()
    cs_sp.linbusGateway.present = True
    cs_sp.linbusGateway.actuating = True
    cs_sp.linbusGateway.valid = True
    cap = convert_to_capnp(cs_sp)
    self.assertTrue(cap.linbusGateway.present and cap.linbusGateway.actuating)
    r = cap.as_reader()
    self.assertTrue(r.linbusGateway.present and r.linbusGateway.actuating and r.linbusGateway.valid)
    self.assertFalse(r.linbusGateway.dryRun or r.linbusGateway.blinkerCapped)
    cs_sp.linbusGateway.blinkerCapped = True
    self.assertTrue(convert_to_capnp(cs_sp).as_reader().linbusGateway.blinkerCapped, "0x704 INH_BLINKER")

  def test_firmware_identity(self):
    """Written by a decoder in the opendbc submodule and read by a UI page in this repo, so nothing else makes the two
    halves meet. fwGitHash is UInt32: about half of all commits have the top bit set, and an Int32 would make those
    negative on the wire and unrecognisable against git log."""
    cs_sp = structs.CarStateSP()
    cs_sp.linbusGateway.fwValid = True
    cs_sp.linbusGateway.fwGitHash = 0xF1234567
    cs_sp.linbusGateway.fwAppSlot = True
    cs_sp.linbusGateway.fwBootloader = True
    cs_sp.linbusGateway.boardUid = 0x3F2A10
    rf = convert_to_capnp(cs_sp).as_reader().linbusGateway
    self.assertTrue(rf.fwValid and rf.fwAppSlot and rf.fwBootloader)
    self.assertEqual((rf.fwGitHash, rf.boardUid), (0xF1234567, 0x3F2A10))
    self.assertFalse(rf.fwDirty or rf.fwReadOnly)

  def test_speed_limit_now(self):
    """FORK(SPEED-LIMIT): sla-flash - the 'now' arm report: zeros from the car layer, written by card on the builder."""
    cap = convert_to_capnp(structs.CarStateSP())
    self.assertEqual((cap.as_reader().speedLimitNow.consumedSeq, cap.as_reader().speedLimitNow.consumedPlus), (0, False))
    cap.speedLimitNow.consumedSeq, cap.speedLimitNow.consumedLimit, cap.speedLimitNow.consumedPlus = 0xFFFFFFFF, 80, True
    rn = cap.as_reader().speedLimitNow
    self.assertEqual((rn.consumedSeq, rn.consumedLimit, rn.consumedPlus), (0xFFFFFFFF, 80, True))


if __name__ == "__main__":
  unittest.main()
