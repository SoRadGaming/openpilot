"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

The EPS-LKAS flasher runs inside pandad's wrapper, in the one window where
nothing else owns the panda. That placement is what makes it useful and it is
also what makes it dangerous: anything that escapes from it takes the wrapper
with it, the pandad binary never starts, and the car has no CAN at all until
manager notices.

So the invariants this file pins are mostly about what the module must NOT do.
The protocol itself is proven against real hardware -- a spare board on a bench
candleLight, A to B to A with the slot CRC as the witness -- not here.
"""
import ast
import json
import re
import struct
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[3]      # openpilot/
REPO = Path(__file__).parents[4]      # the repo root, which holds opendbc_repo/
FLASHER = ROOT / "sunnypilot/selfdrive/pandad/eps_lkas_flasher.py"
IMAGE = ROOT / "sunnypilot/selfdrive/pandad/eps_lkas_appslot.bin"

APP_ID_OFFSET = 0x100
APP_ID_MAGIC = 0x314C5041
APP_ORIGIN = 0x08004000


def _module():
  """Import the module without importing panda or python-can.

  Both transports import their library inside __init__, so the module itself is
  importable anywhere -- which is the point, and worth asserting by doing it.
  """
  import importlib.util
  spec = importlib.util.spec_from_file_location("eps_lkas_flasher", FLASHER)
  assert spec is not None and spec.loader is not None
  mod = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(mod)
  return mod


def _tracing_flasher(mod, frames):
  """A Flasher fed a fixed frame list, pumped until the transport is empty."""
  class T:
    def __init__(self): self.n = 0
    def describe(self): return "fake"
    def send(self, *a): pass
    def poll(self, timeout=0.0):
      self.n += 1
      return frames if self.n <= 3 else []
    def close(self): pass
  f = mod.Flasher(T(), log=lambda s: None)
  for _ in range(4):
    f._pump()
  return f


def _replay(mod, frames):
  """A Flasher with a trace already loaded, no transport activity."""
  class T:
    def describe(self): return "replay"
    def send(self, *a): pass
    def poll(self, timeout=0.0): return []
    def close(self): pass
  f = mod.Flasher(T(), log=lambda s: None)
  for t, addr, data in frames:
    f._trace.append((t, addr, data))
  return f


def _synth(mod, span_deg, torque):
  frames = []
  for i in range(20):
    raw = int(round((span_deg if i > 10 else 0.0) / -0.1))
    frames.append((i * 0.01, 0x156,
                   bytes([(raw >> 8) & 0xFF, raw & 0xFF, 0, 0, 0, 0])))
    frames.append((i * 0.01, 0x18F,
                   bytes([((-torque) >> 8) & 0xFF, (-torque) & 0xFF, 0, 0, 0, 0, 0])))
  return _replay(mod, frames).summarise_trace()


def _f18f(value: int, counter: int) -> bytes:
  """A 7-byte 0x18F with STEER_TORQUE_SENSOR = value and the given counter."""
  raw = (-value) & 0xFFFF
  return bytes([raw >> 8, raw & 0xFF, 0, 0, 0, 0, (counter & 3) << 4])


def _f17c(rpm: int) -> bytes:
  return bytes([0, 0, rpm >> 8, rpm & 0xFF, 0, 0, 0, 0])


class TestEpsLkasFlasher(unittest.TestCase):
  def test_module_imports_without_panda_or_python_can(self):
    mod = _module()
    assert mod.PROTO_VERSION == 1
    assert mod.ID_HOST == 0x710 and mod.ID_BOARD == 0x711 and mod.ID_DATA == 0x712

  def test_no_hard_dependency_at_module_scope(self):
    """python-can is not in the lockfile and panda is not importable off-device."""
    tree = ast.parse(FLASHER.read_text())
    top = []
    for node in tree.body:
      if isinstance(node, ast.Import):
        top += [a.name.split(".")[0] for a in node.names]
      elif isinstance(node, ast.ImportFrom) and node.module:
        top.append(node.module.split(".")[0])
    for banned in ("can", "usb", "panda", "openpilot", "cereal"):
      assert banned not in top, f"{banned} is imported at module scope"

  def test_nothing_raises_out_of_the_flasher(self):
    """SystemExit inherits BaseException and would slip past pandad's `except
    Exception`. The firmware repo's equivalent check raises it five times; this
    port must return strings instead."""
    tree = ast.parse(FLASHER.read_text())

    # The AST, not a substring search: this module explains at length WHY it must
    # not raise SystemExit, and a text search matches the explanation.
    guard_lines: set[int] = set()
    for node in tree.body:
      if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
          and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__"):
        guard_lines = set(range(node.lineno, (node.end_lineno or node.lineno) + 1))

    offences = []
    for node in ast.walk(tree):
      if getattr(node, "lineno", None) in guard_lines:
        continue
      if (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
          and isinstance(node.exc.func, ast.Name) and node.exc.func.id == "SystemExit"):
        offences.append(f"raise SystemExit at line {node.lineno}")
      if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
          and node.func.attr == "exit" and isinstance(node.func.value, ast.Name)
          and node.func.value.id == "sys"):
        offences.append(f"sys.exit() at line {node.lineno}")
    assert not offences, f"these would slip past pandad's except Exception: {offences}"

    # run_flash is the entry point pandad will call: it must catch everything
    run_flash = next(n for n in tree.body
                     if isinstance(n, ast.FunctionDef) and n.name == "run_flash")
    handlers = [h for n in ast.walk(run_flash) if isinstance(n, ast.Try) for h in n.handlers]
    assert any(isinstance(h.type, ast.Name) and h.type.id == "Exception" for h in handlers), \
      "run_flash does not catch Exception"

  def test_image_check_rejects_a_standalone_image(self):
    """The check that stops a standalone image being branched into 16 KB from its
    real reset handler."""
    mod = _module()

    good = IMAGE.read_bytes()
    assert mod.check_app_slot_image(good) is None, mod.check_app_slot_image(good)

    # same image with the marker's magic corrupted -- i.e. what a standalone
    # image looks like at that offset
    bad = bytearray(good)
    bad[APP_ID_OFFSET:APP_ID_OFFSET + 4] = struct.pack("<I", 0xD30D428B)
    assert "STANDALONE" in (mod.check_app_slot_image(bytes(bad)) or "")

    # linked for the wrong address
    wrong = bytearray(good)
    wrong[APP_ID_OFFSET + 4:APP_ID_OFFSET + 8] = struct.pack("<I", 0x08000000)
    assert "linked for" in (mod.check_app_slot_image(bytes(wrong)) or "")

    assert "not a firmware image" in (mod.check_app_slot_image(b"\x00" * 16) or "")
    assert mod.check_app_slot_image(b"\xff" * (200 * 1024)) is not None

  def test_bundled_image_is_an_app_slot_image(self):
    assert IMAGE.exists(), "no bundled image to flash"
    d = IMAGE.read_bytes()
    magic, origin, _git, _flags = struct.unpack("<4I", d[APP_ID_OFFSET:APP_ID_OFFSET + 16])
    assert magic == APP_ID_MAGIC, f"marker is {magic:#010x}, not APL1"
    assert origin == APP_ORIGIN, f"linked for {origin:#010x}"
    sp, pc = struct.unpack("<II", d[0:8])
    assert 0x20000000 <= sp <= 0x20024000
    assert APP_ORIGIN < pc < APP_ORIGIN + 112 * 1024

    mod = _module()
    ident = mod.image_identity(d)
    assert re.fullmatch(r"[0-9a-f]{8}", ident["git"]), ident["git"]
    assert not ident["dirty"], \
      "the bundled image was built from an edited tree; 0x707 would report a commit it is not"

  def test_crc16_matches_the_bootloader(self):
    """CRC-16/CCITT-FALSE. A wrong CRC here fails every one of the 182 chunks."""
    mod = _module()
    assert mod.crc16_ccitt(b"123456789") == 0x29B1     # the standard check value
    assert mod.crc16_ccitt(b"") == 0xFFFF

  def test_elm327_param_is_not_zero(self):
    """In elm327 mode panda does `if (param == 0) set_can_mode(CAN_MODE_OBD_CAN2)`,
    which re-multiplexes bus 1 onto the OBD-II port. The default param is 0."""
    mod = _module()

    # Against opendbc's own header, NOT a literal. This assertion used to read
    # `== 15` and so locked in the bug it was supposed to prevent: 15 is
    # SAFETY_VOLKSWAGEN_MQB. A test that compares a constant to itself proves
    # only that somebody typed the same number twice.
    decl = (REPO / "opendbc_repo/opendbc/safety/declarations.h").read_text()
    want = int(re.search(r"#define SAFETY_ELM327 (\d+)U", decl).group(1))
    assert mod.SAFETY_ELM327 == want,     f"safety mode is {mod.SAFETY_ELM327}, opendbc says elm327 is {want}"
    assert mod.ELM327_KEEP_NORMAL_CAN != 0
    src = FLASHER.read_text()
    assert "set_safety_mode(SAFETY_ELM327, ELM327_KEEP_NORMAL_CAN)" in src
    assert "cli=False" in src, "Panda(cli=True) prompts on stdin with several pandas attached"
    assert 'health().get("safety_mode")' in src,     "the safety mode is set but never read back, so a wrong one looks like a dead board"

  def test_commands_are_padded_to_eight_bytes(self):
    """elm327 forwards only DLC 8. Every length check in the bootloader is a
    minimum, so padding is free."""
    src = FLASHER.read_text()
    assert src.count('ljust(8, b"\\x00")') >= 2, "both transports must pad"

  def test_protocol_constants_match_the_firmware(self):
    mod = _module()
    assert (mod.CMD_ENTER, mod.CMD_INFO, mod.CMD_BEGIN) == (1, 2, 3)
    assert (mod.CMD_CHUNK, mod.CMD_DATA, mod.CMD_CEND) == (4, 5, 6)
    assert (mod.CMD_FINISH, mod.CMD_REBOOT, mod.CMD_ABORT) == (7, 8, 9)
    assert (mod.RSP_ACK, mod.RSP_NAK, mod.RSP_INFO, mod.RSP_HELLO) == (0x80, 0x81, 0x82, 0x83)
    assert mod.MAGIC == b"EPSBOOT"
    assert mod.CHUNK_BYTES == 256 and mod.DATA_PER_FRAME == 8
    assert mod.STATIONARY_CPH == 100
    assert mod.APP_ID_MAGIC == APP_ID_MAGIC and mod.APP_ORIGIN == APP_ORIGIN

  def test_silence_is_not_motion(self):
    """A car with no powertrain traffic is a car with the ignition off, which is
    the normal bench case. Reading silence as motion would make the bench path
    refuse to run at all."""
    mod = _module()

    class Quiet:
      def describe(self): return "quiet"
      def send(self, *a): pass
      def poll(self, timeout=0.0): return []
      def close(self): pass

    f = mod.Flasher(Quiet(), log=lambda s: None)
    assert f.moving(listen_s=0.05) is False

  def test_moving_is_detected_from_the_wire(self):
    mod = _module()

    class Moving:
      def describe(self): return "moving"
      def send(self, *a): pass
      def poll(self, timeout=0.0):
        return [(mod.ENGINE_DATA_ID, bytes([0x13, 0x88, 0, 0, 0, 0, 0, 0]), mod.RX)]
      def close(self): pass

    f = mod.Flasher(Moving(), log=lambda s: None)
    assert f.moving(listen_s=0.05) is True

    ok, msg = mod.run_flash(Moving(), IMAGE.read_bytes(), log=lambda s: None)
    assert not ok and "moving" in msg

  def test_run_flash_returns_rather_than_raising(self):
    """A transport that explodes must produce a string, not an exception."""
    mod = _module()

    class Broken:
      def describe(self): raise RuntimeError("usb fell over")
      def send(self, *a): raise RuntimeError("usb fell over")
      def poll(self, timeout=0.0): raise RuntimeError("usb fell over")
      def close(self): pass

    ok, msg = mod.run_flash(Broken(), IMAGE.read_bytes(), log=lambda s: None)
    assert not ok
    assert "RuntimeError" in msg and "usb fell over" in msg

  def test_the_steering_trace_captures_the_two_ids_that_answer_the_question(self):
    """The flash runs offroad with loggerd stopped, so nothing records it. A
    driver reported the wheel moving during an update, hands off, and the 47 s
    window had no data in it at all - while the panda was receiving the whole
    bus and _pump discarded it. These two IDs are the witness."""
    mod = _module()
    # angle, column torque, and - since the second update showed the "hum" is
    # engine firing vibration - engine rpm and the accessory-load bit; and
    # (push9) the board's own 0x70B, which says whether K2 was split
    assert mod.TRACE_IDS == (0x156, 0x18F, 0x17C, 0x1A6, 0x70B)

    f = _tracing_flasher(mod, [
      (0x156, bytes([0x12, 0x34, 0, 0, 0, 0, 0, 0]), mod.RX),   # STEERING_SENSORS
      (0x18F, bytes([0xAB, 0xCD, 0, 0, 0, 0, 0, 0]), mod.RX),   # STEER_STATUS
      (mod.ID_BOARD, bytes(8), mod.RX),
      (0x1FA, bytes(8), mod.RX),                                 # ordinary traffic
    ])
    assert len(f._trace) == 6, "both traced IDs, three pumps"
    # and the traced frames must NOT reach _rx, which is flow control and is
    # scanned linearly on every receive
    assert len(f._rx) == 3, "only the board's replies belong in _rx"

    with tempfile.TemporaryDirectory() as tmp_path:
      path = f.save_trace(tmp_path)
      assert path is not None
      txt = Path(path).read_text()
    assert chr(92) + "n" not in txt, "literal backslash-n in the output"
    assert "t,addr,data" in txt
    assert "0x156" in txt and "0x18f" in txt
    assert "1234000000000000" in txt and "abcd000000000000" in txt
    assert len([ln for ln in txt.splitlines() if ln and not ln.startswith("#")]) == 7

  def test_the_trace_is_bounded_and_never_costs_more_than_itself(self):
    """It runs inside pandad's wrapper. A full disk must lose the trace and
    nothing else, and a long session must not grow without limit."""
    mod = _module()
    assert mod.TRACE_MAX <= 30000, "an unbounded trace is a memory leak in pandad"

    f = _tracing_flasher(mod, [(0x156, bytes(8), mod.RX)])
    assert f._trace.maxlen == mod.TRACE_MAX

    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
      tmp_path = Path(tmp)
      # A directory that cannot be created on any OS, for any user: its parent
      # is a regular file. ("Z:/..." was unwritable only on Windows; on Linux it
      # is a relative path that makedirs happily creates in the cwd.)
      blocker = Path(other) / "a_file"
      blocker.write_bytes(b"")
      assert f.save_trace(str(blocker / "not_writable")) is None
      # nothing captured -> nothing written, and no empty file left behind
      empty = _tracing_flasher(mod, [(0x1FA, bytes(8), mod.RX)])
      assert empty.save_trace(str(tmp_path)) is None
      assert not list(tmp_path.iterdir())

  def test_run_flash_saves_the_trace_on_the_failure_paths_too(self):
    """A flash that went wrong is exactly when the trace is worth having, so the
    save has to be in a finally, not on the success path."""
    src = FLASHER.read_text()
    tree = ast.parse(src)
    run_flash = next(n for n in tree.body
                     if isinstance(n, ast.FunctionDef) and n.name == "run_flash")
    tries = [n for n in ast.walk(run_flash) if isinstance(n, ast.Try)]
    assert any(
      any("save_trace" in ast.dump(stmt) for stmt in t.finalbody)
      for t in tries
    ), "save_trace is not in a finally block"

  def test_the_steering_decoders_match_carstate(self):
    """Both are 16-bit big-endian signed in the first four bytes. These exact
    values were cross-checked against carState on route f1: the decode gives
    2.4-2.5 deg where carState.steeringAngleDeg gives 2.5, and -74..0 counts
    where carState.steeringTorque gives -74..0."""
    mod = _module()
    # STEER_ANGLE 7|16@0- scale -0.1  ->  raw -25 = 2.5 deg
    ang, rate = mod.decode_steering_sensors(bytes([0xFF, 0xE7, 0x00, 0x00, 0, 0]))
    assert abs(ang - 2.5) < 1e-9, ang
    assert rate == 0.0
    # STEER_TORQUE_SENSOR 7|16@0- scale -1  ->  raw 74 = -74 counts
    assert mod.decode_steer_status(bytes([0x00, 0x4A, 0, 0, 0, 0, 0])) == -74
    # sign both ways, and short frames refused rather than throwing
    assert mod.decode_steer_status(bytes([0xFF, 0xB6, 0, 0, 0, 0, 0])) == 74
    assert mod.decode_steering_sensors(b"") is None
    assert mod.decode_steer_status(b"") is None

  def test_the_verdict_separates_a_hand_from_something_driving_the_column(self):
    """The whole reason the trace exists. A driver reported the wheel moving
    during a flash with their hands off it; angle alone cannot tell the two
    apart, angle against column torque can."""
    mod = _module()
    assert _synth(mod, 0.1, 50)["verdict"] == "wheel did not move"
    assert "something drove the column" in _synth(mod, 3.0, 80)["verdict"]
    assert "hand on the wheel" in _synth(mod, 3.0, 5000)["verdict"]

  def test_the_summary_is_small_enough_to_log_and_empty_when_there_is_nothing(self):
    """It leaves the device inside cloudlog lines, so it has to stay small - and
    an empty summary must be falsy so the hook does not write an empty param."""
    mod = _module()
    assert _replay(mod, []).summarise_trace() == {}
    # a trace of nothing but untraced IDs is also nothing
    assert _replay(mod, [(0.0, 0x1FA, bytes(8))]).summarise_trace() == {}

    d = _synth(mod, 3.0, 80)
    assert d["angle_span"] == 3.0
    assert d["torque_absmax"] == 80
    series = d.pop("series")
    assert len(json.dumps(d)) < 400, "summary line is too big for a log"
    # decimated, not one entry per frame
    assert len(series) <= 20
    assert all(len(x) == 4 for x in series), "t, angle, column torque, rpm"

  def test_run_flash_reports_the_trace_even_when_it_fails(self):
    """A flash that went wrong is exactly when the trace matters, and the hook
    cannot read it from a return value that never comes."""
    mod = _module()
    seen = []

    class Broken:
      def describe(self): raise RuntimeError("usb fell over")
      def send(self, *a): pass
      def poll(self, timeout=0.0): return []
      def close(self): pass

    ok, msg = mod.run_flash(Broken(), IMAGE.read_bytes(), log=lambda s: None,
                            trace_out=seen.append)
    assert not ok and "usb fell over" in msg
    assert seen == [{}], "trace_out must still be called, with an empty summary"

    # and a trace_out that throws must not change the outcome
    ok, msg = mod.run_flash(Broken(), IMAGE.read_bytes(), log=lambda s: None,
                            trace_out=lambda d: (_ for _ in ()).throw(ValueError("boom")))
    assert not ok and "usb fell over" in msg, "trace_out must not mask the result"

  def test_engine_rpm_comes_from_0x17c_not_0x158(self):
    """0x158's ENGINE_RPM field reads ~8% low at idle in Park on this car - it is
    the torque converter - and using it once produced the wrong conclusion that
    the vibration could not be the engine. Real f6 frame: 0x17C 0000037500000005
    is 885 rpm, where 0x158 read 810 at the same instant."""
    mod = _module()
    assert mod.ENGINE_RPM_ID == 0x17C
    assert mod.decode_engine_rpm(bytes.fromhex("0000037500000005")) == 885
    assert mod.decode_load_bit(bytes([0, 0, 0x40])) == 1
    assert mod.decode_load_bit(bytes([0, 0, 0x00])) == 0
    assert mod.steer_status_counter(_f18f(0, 2)) == 2
    assert mod.decode_steer_status(_f18f(-74, 0)) == -74

  def test_the_eps_grid_ignores_usb_batching_and_keeps_dropped_frames_as_holes(self):
    """Receive times come in USB batches with ~10 ms of jitter, which scrambles a
    44 Hz fit. The grid is rebuilt from the frame counter at exactly 10 ms."""
    mod = _module()
    frames = []
    # five frames sent 10 ms apart but all RECEIVED in one USB batch - which
    # arrives when the last of them does, at 1.040 - then one lost (counter 1
    # never arrives), then two more in a later batch
    for k, c in enumerate((0, 1, 2, 3, 0)):
      frames.append((1.040, k, _f18f(k, c)))
    frames.append((1.070, 6, _f18f(6, 2)))        # counter 1 skipped: one frame lost
    frames.append((1.070, 7, _f18f(7, 3)))
    g = mod.eps_grid(frames)
    ts = [round(t - g[0][0], 3) for t, _ in g]
    assert ts == [0.0, 0.01, 0.02, 0.03, 0.04, 0.06, 0.07], ts

  def test_the_firing_order_fit_finds_the_order_and_only_the_order(self):
    """The measurement the next update rests on. A 44 Hz vibration whose
    frequency follows a wandering idle must come out at order 3 and not at the
    off-order reference."""
    import math
    mod = _module()
    rpm = [(i * 0.01, 870 + int(20 * math.sin(i / 90))) for i in range(600)]
    ph = 0.0
    samples = []
    for i in range(600):
      t = i * 0.01
      ph += 2 * math.pi * 3 * rpm[i][1] / 60 * 0.01
      samples.append((t, 5.0 * math.cos(ph) + 0.3 * math.sin(i * 1.7)))
    o3 = mod.order_amplitude(samples, rpm, 3.0)
    ref = mod.order_amplitude(samples, rpm, 2.6)
    assert abs(o3 - 5.0) < 0.3, o3
    assert ref < 0.8, ref
    assert mod.order_amplitude(samples[:20], rpm, 3.0) is None, "too short to mean anything"

  def test_the_phase_table_shows_which_step_the_vibration_starts_in(self):
    """End to end on a synthetic run: marks, rpm, column torque that only
    vibrates once the data stream starts. The table must put the step in the
    data phase and nowhere earlier - that is the whole point of the hold."""
    import math
    mod = _module()

    class T:
      def describe(self): return "replay"
      def send(self, *a): pass
      def poll(self, timeout=0.0): return []
      def close(self): pass

    f = mod.Flasher(T(), log=lambda s: None)
    marks = [(0.0, "start"), (5.0, "knock"), (5.3, "hello"), (5.5, "hold"),
             (13.5, "begin"), (14.8, "data"), (22.0, "finish"), (22.2, "reboot"),
             (23.0, "hello_after"), (29.0, "end")]
    f._marks = list(marks)
    f._health = [(t, {0: {"total_error_cnt": (7 if t >= 22.0 else 0)}}) for t, _ in marks]
    ph = 0.0
    for i in range(2900):
      t = i * 0.01
      ph += 2 * math.pi * 3 * 875 / 60 * 0.01
      amp = 5.0 if t >= 14.8 else 1.0
      f._trace.append((t, 0x18F, _f18f(int(round(amp * math.cos(ph))) * 1, i % 4)))
      f._trace.append((t, 0x17C, _f17c(875)))
      f._trace.append((t, 0x156, bytes([0xFF, 0xE7, 0, 0, 0, 0])))
    rows = {r["p"]: r for r in f.summarise_trace()["phases"]}
    assert list(rows) == ["pre", "reset", "enter", "hold", "erase", "data", "finish", "copy", "post"]
    assert rows["pre"]["o3"] < 2 and rows["hold"]["o3"] < 2
    assert rows["data"]["o3"] > 3.5
    assert rows["data"]["rpm"] == 875
    # errors counted between the data mark (14.8) and the finish mark (22.0)
    assert rows["data"].get("e0") == 7, "the error delta lands in the phase it happened in"
    assert rows["finish"].get("e0") == 0 and rows["pre"].get("e0") == 0

  def test_the_hold_keeps_the_bootloader_alive_and_sits_before_the_data(self):
    """The bootloader resets after 10 s without a command. The hold pings well
    inside that, and it must come after INFO and before program() - otherwise it
    separates nothing."""
    mod = _module()
    assert mod.HOLD_PING_S * 2 < 10.0
    # push9: the owner's countdown is five seconds, and the pings keep the
    # session well inside the bootloader's 10 s timer
    assert mod.HOLD_BEFORE_DATA_S == 5.0
    src = FLASHER.read_text()
    body = src[src.index("def run_flash"):]
    assert body.index("f.info()") < body.index("f.hold(") < body.index("f.program(image)")
    assert body.index("f.mark(\"knock\")") < body.index("f.knock()")
    assert body.index("f.wait_hello(25.0)") < body.index("f.listen(POST_CAPTURE_S)")

  def test_panda_health_is_best_effort(self):
    mod = _module()
    t = mod.PandaTransport.__new__(mod.PandaTransport)

    class P:
      def can_health(self, b):
        if b == 1:
          raise RuntimeError("no bus 1")
        return {"total_error_cnt": 3, "bus_off_cnt": 0, "error_passive": False,
                "total_rx_lost_cnt": 0, "total_tx_lost_cnt": 0, "ignored": 9}
    t.p = P()
    h = t.health()
    assert set(h) == {0, 2}
    assert h[0]["total_error_cnt"] == 3 and "ignored" not in h[0]

  def test_the_census_names_what_the_burst_starves_and_what_starts_answering(self):
    """ANC and the active mounts are both timed from engine speed. If the data
    burst corrupts or starves the frames they depend on, the census names them;
    if something starts answering our frames, it names that too. The board's
    own IDs are excluded - they change across the bootloader by design."""
    mod = _module()
    frames = []

    class T:
      def describe(self): return "replay"
      def send(self, *a): pass
      def poll(self, timeout=0.0):
        out, frames[:] = list(frames), []
        return out
      def close(self): pass

    f = mod.Flasher(T(), log=lambda s: None)

    def run(per_id):
      for addr, n in per_id.items():
        frames.extend([(addr, bytes(8), mod.RX)] * n)
      frames.append((0x17C, bytes(8), mod.ECHO))        # an echo: never counted
      f._pump()

    f.mark("start")
    run({0x17C: 500, 0x1A6: 250, 0x711: 50, 0x3FF: 2})     # 5 s before the knock
    f.mark("data")
    run({0x17C: 200, 0x1A6: 250, 0x711: 300, 0x7E8: 4})    # 5 s of data stream
    f.mark("end")
    # the marks are real monotonic times a few microseconds apart; give the
    # phases their nominal 5 s durations so the rates mean something
    (a, _), (b, _), (_c, _) = f._marks
    f._marks = [(0.0, "start"), (5.0, "data"), (10.0, "end")]
    f._census_phase = {0.0: f._census_phase[a], 5.0: f._census_phase[b]}

    row = {}
    f._census_row(row, 5.0, 5.0, 0.0)
    assert row.get("lost") == {"17c": 0.4}, row
    assert row.get("new") == ["7e8"], row
    assert "711" not in str(row), "the board's own IDs must not be reported"
    assert "3ff" not in str(row), "too slow to rate"
    assert f._census_phase[0.0][0x17C] == 500, "echoes are not traffic"


# ---------------------------------------------------------------------------
# push9: the update screen's phases, the countdown, Cancel and the engine gate,
# end to end against a simulated board on a fake clock.

class FakeTime:
  """The flasher's clock. Only the simulated board's poll() moves it."""
  def __init__(self):
    self.now = 1000.0

  def monotonic(self):
    return self.now

  def time(self):
    return 1.7e9 + self.now

  def sleep(self, s):
    self.now += s


class SimBoard:
  """A board's firmware and its bootloader, as the flasher sees them on the wire.

  Car traffic: 0x158 (speed) every 20 ms, 0x17C (engine rpm, or none) every
  10 ms, and the firmware's 0x70B every 100 ms while it runs. The firmware
  resets on the knock; the bootloader says HELLO 50 ms later, keeps an 800 ms
  window for ENTER, answers INFO/BEGIN/CEND/FINISH, goes back to the firmware
  on ABORT, and comes back on REBOOT with the new image's commit. Every frame
  sent is echoed (flow control) and logged with its time."""
  def __init__(self, mod, clock, image_git: int, rpm: int | None = 0, speed_cph: int = 0):
    self.mod, self.clock = mod, clock
    self.git_new = image_git
    self.rpm, self.speed = rpm, speed_cph
    self.state = "app"
    self.sent: list[tuple[float, int, bytes]] = []
    self.queue: list[tuple[float, int, bytes, str]] = []
    self.window_until = 0.0
    self.session = False
    self.info_at: list[float] = []
    self.grant = bytes([8, 16, 0, 0x40, 0, 0, 0, 0])
    self.next = {0x158: clock.now, 0x17C: clock.now, 0x70B: clock.now}
    self.period = {0x158: 0.02, 0x17C: 0.01, 0x70B: 0.1}

  def describe(self):
    return "sim"

  def close(self):
    pass

  def _reply(self, dt, data):
    self.queue.append((self.clock.now + dt, self.mod.ID_BOARD, bytes(data).ljust(8, b"\x00"), self.mod.RX))

  def send(self, can_id, data):
    m = self.mod
    data = bytes(data)
    self.sent.append((self.clock.now, can_id, data))
    self.queue.append((self.clock.now, can_id, data.ljust(8, b"\x00"), m.ECHO))
    if can_id != m.ID_HOST:
      return
    cmd = data[0]
    if self.state == "app":
      if cmd == m.CMD_ENTER and data[1:8] == m.MAGIC:      # the knock
        self.state = "boot"
        self._reply(0.05, bytes([m.RSP_HELLO, 1, 0x03]) + (0x5BB1216).to_bytes(4, "little"))
        self.window_until = self.clock.now + 0.05 + 0.8
      return
    if cmd == m.CMD_ENTER and (self.session or self.clock.now <= self.window_until):
      self.session = True
      self._reply(0.002, [m.RSP_ACK, m.CMD_ENTER, m.PROTO_VERSION])
    elif not self.session:
      return
    elif cmd == m.CMD_INFO:
      self.info_at.append(self.clock.now)
      self._reply(0.002, [m.RSP_INFO, 0, 112, 0, 1, 2, 3, 4])
    elif cmd == m.CMD_ABORT:
      self._reply(0.002, [m.RSP_ACK, m.CMD_ABORT])   # boot_main.c: ACK, then back to the app
      self.session = False
      self.state = "app"
    elif cmd == m.CMD_BEGIN:
      self._reply(1.5, [m.RSP_ACK, m.CMD_BEGIN])
    elif cmd == m.CMD_CEND:
      self._reply(0.003, [m.RSP_ACK, m.CMD_CEND])
    elif cmd == m.CMD_FINISH:
      self._reply(0.05, [m.RSP_ACK, m.CMD_FINISH])
    elif cmd == m.CMD_REBOOT:
      self.session = False
      self.state = "app"
      self._reply(2.0, bytes([m.RSP_HELLO, 1, 0x03]) + self.git_new.to_bytes(4, "little"))

  def _car(self, until):
    m = self.mod
    for addr in (0x158, 0x17C, 0x70B):
      while self.next[addr] <= until:
        t = self.next[addr]
        self.next[addr] += self.period[addr]
        if addr == 0x158:
          self.queue.append((t, addr, bytes([self.speed >> 8, self.speed & 0xFF, 0, 0, 0, 0, 0, 0]), m.RX))
        elif addr == 0x17C and self.rpm is not None:
          self.queue.append((t, addr, _f17c(self.rpm), m.RX))
        elif addr == 0x70B and self.state == "app":
          self.queue.append((t, addr, self.grant, m.RX))

  def poll(self, timeout=0.0):
    self._car(self.clock.now)
    due = [q for q in self.queue if q[0] <= self.clock.now]
    if not due:
      nxt = min([q[0] for q in self.queue] + list(self.next.values()))
      self.clock.now = max(self.clock.now + 1e-4, min(self.clock.now + max(timeout, 1e-4), nxt))
      self._car(self.clock.now)
      due = [q for q in self.queue if q[0] <= self.clock.now]
    self.queue = [q for q in self.queue if q[0] > self.clock.now]
    return [(a, d, k) for _, a, d, k in sorted(due, key=lambda q: q[0])]


def _sim_run(rpm=0, cancel_in=None, ignition=None, speed=0, trace_out=None, should_cancel=None, on_phase=None):
  """run_flash against a SimBoard on a fake clock: (ok, msg, board, phases, mod). should_cancel(phases, clock) and
  on_phase(phase, board, clock) replace the plain cancel_in for the races."""
  mod = _module()
  clock = FakeTime()
  mod.time = clock
  mod.Flasher.save_trace = lambda self, directory=None: None   # never /data from a test
  image = IMAGE.read_bytes()
  board = SimBoard(mod, clock, int(mod.image_identity(image)["git"], 16), rpm=rpm, speed_cph=speed)
  if ignition is not None:
    board.ignition = lambda: ignition
  phases: list[dict] = []

  def phase(d):
    phases.append(d)
    if on_phase is not None:
      on_phase(d, board, clock)

  if should_cancel is not None:
    cancel = lambda: should_cancel(phases, clock)   # noqa: E731
  else:
    cancel = lambda: bool(cancel_in) and bool(phases) and phases[-1]["p"] == cancel_in   # noqa: E731
  ok, msg = mod.run_flash(board, image, log=lambda s: None, phase=phase, trace_out=trace_out, should_cancel=cancel)
  return ok, msg, board, phases, mod


class TestFlashScreen(unittest.TestCase):
  """push9 (owner, 2026-10-13): 'relays to stock' -> a visible 5 s countdown with Cancel -> erasing -> writing x% ->
  installing -> restarting, and the update only with the ignition on and the engine off."""

  def test_the_phases_in_order_and_the_countdown_is_five_seconds_of_stock_wiring(self):
    ok, msg, board, phases, mod = _sim_run()
    assert ok, msg
    names = []
    for ph in phases:
      if not names or names[-1] != ph["p"]:
        names.append(ph["p"])
    assert names == ["check", "baseline", "click", "stock", "erase", "write", "install", "restart"], names
    stock = [ph for ph in phases if ph["p"] == "stock"]
    lefts = [ph["left"] for ph in stock]
    assert [x for i, x in enumerate(lefts) if i == 0 or lefts[i - 1] != x] == [5, 4, 3, 2, 1], lefts
    # Cancel goes off the screen for the countdown's last CANCEL_LAST_S, and only then
    assert [ph["cancel"] for ph in stock] == [True] * (len(stock) - 1) + [False], stock
    # Cancel is offered before the knock and in the countdown, and nowhere else
    assert {ph["p"] for ph in phases if ph["cancel"]} == {"check", "baseline", "stock"}
    pcts = [ph["pct"] for ph in phases if ph["p"] == "write"]
    assert pcts[0] == 0 and pcts[-1] == 100 and pcts == sorted(pcts)
    # the relays have been at stock (HELLO, then the INFO reply) for the whole countdown before the first data frame,
    # and the keep-alive kept the bootloader's 10 s session timer from running out
    first_data = min(t for t, a, _ in board.sent if a == mod.ID_DATA)
    assert first_data - board.info_at[0] >= mod.HOLD_BEFORE_DATA_S, first_data - board.info_at[0]
    gaps = [b - a for a, b in zip(board.info_at, board.info_at[1:], strict=False)]
    assert gaps and max(gaps) < 10.0

  def test_cancel_before_the_knock_sends_nothing(self):
    for where in ("check", "baseline"):
      ok, msg, board, phases, mod = _sim_run(cancel_in=where)
      assert not ok and msg == mod.CANCELLED, (where, msg)
      assert board.sent == [], f"cancel in {where}: {board.sent[:3]}"
      assert "click" not in [ph["p"] for ph in phases]

  def test_cancel_in_the_countdown_is_abort_before_anything_is_erased(self):
    ok, msg, board, _phases, mod = _sim_run(cancel_in="stock")
    assert not ok and msg == mod.CANCELLED, msg
    cmds = [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
    assert mod.CMD_ABORT in cmds, "the session was left to time out"
    assert mod.CMD_BEGIN not in cmds, "BEGIN was sent: bank 2 would have been erased"
    assert not any(a == mod.ID_DATA for _, a, _ in board.sent)
    assert board.state == "app", "the bootloader did not go back to the installed firmware"

  def test_a_cancel_in_the_countdowns_last_instant_is_still_honored(self):
    """push9 review: the Cancel used to be read at most every 0.2 s and not again before BEGIN, so one pressed at
    +4.95 s was ignored and the update ran while the screen said 'canceling'. Now Cancel leaves the screen
    CANCEL_LAST_S before the end and is read once more, unthrottled, right before BEGIN: a press the screen took at any
    moment of the countdown - here after the button has gone - is ABORT, never an erase."""
    for after_s in (4.90, 4.95, 4.99):
      hold: dict = {}

      def started(d, board, clock, hold=hold):
        if d["p"] == "stock":
          hold.setdefault("t", clock.now)     # the countdown's first report: its start

      def cancel(phases, clock, after_s=after_s, hold=hold):
        return "t" in hold and clock.now >= hold["t"] + after_s

      ok, msg, board, _phases, mod = _sim_run(should_cancel=cancel, on_phase=started)
      cmds = [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
      assert not ok and msg == mod.CANCELLED, (after_s, msg)
      assert mod.CMD_ABORT in cmds and mod.CMD_BEGIN not in cmds, after_s

  def test_the_engine_started_in_the_countdown_is_abort(self):
    """push9 review: the engine was checked only before the knock and over the baseline's last second; started during
    the click, the HELLO wait or the countdown the update ran to the end. Now it is ABORT before BEGIN."""
    def start_engine(d, board, clock):
      if d["p"] == "stock" and d["left"] == 3:
        board.rpm = 700
    ok, msg, board, _phases, mod = _sim_run(on_phase=start_engine)
    cmds = [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
    assert not ok and msg == mod.ENGINE_RUNNING, msg
    assert mod.CMD_ABORT in cmds and mod.CMD_BEGIN not in cmds
    assert board.state == "app", "the bootloader did not go back to the installed firmware"
    # started during the click / HELLO wait: caught at the countdown's first look
    ok, msg, board, _phases, mod = _sim_run(on_phase=lambda d, b, c: setattr(b, "rpm", 700) if d["p"] == "click" else None)
    cmds = [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
    assert not ok and msg == mod.ENGINE_RUNNING and mod.CMD_BEGIN not in cmds, msg
    # cranking (32-188 rpm) is not running: the countdown goes on
    ok, msg, board, _phases, mod = _sim_run(on_phase=lambda d, b, c: setattr(b, "rpm", 150) if d["p"] == "click" else None)
    assert ok, msg

  def test_the_gate_going_blind_in_the_countdown_is_abort(self):
    """push9 re-review (N2): the countdown watched only for the engine STARTING. 0x17C gone during it - the ignition
    switched off or to accessory under the update - read as 'no engine data, so not running' and the erase went ahead.
    0x17C seen at the gate and gone for ENGINE_LOST_S is now ABORT and NO_ENGINE_DATA, the panda's ignition reading off
    is ABORT and IGNITION_OFF: before BEGIN, the old image stays."""
    def at_3(change):
      return lambda d, b, c: change(b) if d["p"] == "stock" and d["left"] == 3 else None

    def stopped(msg, board, mod, why):
      cmds = [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
      assert msg == why, msg
      assert mod.CMD_ABORT in cmds and mod.CMD_BEGIN not in cmds, cmds
      assert not any(a == mod.ID_DATA for _, a, _ in board.sent)
      assert board.state == "app", "the bootloader did not go back to the installed firmware"

    # 0x17C gone, in the car (the panda reads the ignition) and on any transport whose gate saw it
    for ignition in (True, None):
      ok, msg, board, _phases, mod = _sim_run(ignition=ignition, on_phase=at_3(lambda b: setattr(b, "rpm", None)))
      assert not ok
      stopped(msg, board, mod, mod.NO_ENGINE_DATA)
    # the ignition reading off - before the 0x17C it takes with it has been gone ENGINE_LOST_S
    def ign_off(b):
      b.ignition = lambda: False
      b.rpm = None
    ok, msg, board, _phases, mod = _sim_run(ignition=True, on_phase=at_3(ign_off))
    assert not ok
    stopped(msg, board, mod, mod.IGNITION_OFF)
    # an ignition that cannot be read is not off (as at the gate): the countdown goes on
    ok, msg, board, _phases, mod = _sim_run(ignition=True, on_phase=at_3(lambda b: setattr(b, "ignition", lambda: None)))
    assert ok, msg

    def raises():
      raise OSError("usb")
    ok, msg, board, _phases, mod = _sim_run(ignition=True, on_phase=at_3(lambda b: setattr(b, "ignition", raises)))
    assert ok, msg

  def test_the_bench_and_a_short_gap_go_on(self):
    """The bench stays as it was: no 0x17C from the start is allowed at the gate and is not watched in the countdown -
    there is nothing there to lose. In the car a gap shorter than ENGINE_LOST_S (100 frames) is not a lost gate."""
    ok, msg, board, _phases, mod = _sim_run(rpm=None)
    assert ok, msg
    assert mod.CMD_BEGIN in [d[0] for _, a, d in board.sent if a == mod.ID_HOST]
    assert mod.ENGINE_LOST_S > 0.8 and mod.ENGINE_LOST_S < mod.HOLD_BEFORE_DATA_S
    gap: dict = {}

    def drop(d, b, c):
      if d["p"] == "stock" and d["left"] == 3 and "t" not in gap:
        b.rpm = None
        gap["b"], gap["t"] = b, c.now

    def back(phases, clock):            # polled every CANCEL_POLL_S: the 0x17C returns 0.6-0.8 s later
      if "t" in gap and clock.now >= gap["t"] + 0.6:
        gap["b"].rpm = 0
      return False

    ok, msg, board, _phases, mod = _sim_run(ignition=True, on_phase=drop, should_cancel=back)
    assert ok, msg
    assert "t" in gap and gap["b"].rpm == 0

  def test_abort_waits_for_its_echo_and_its_ack(self):
    """push9 review: ABORT was fire-and-forget, and the hook's close() clears the panda's queues right after. It is now
    sent with its echo awaited, then the bootloader's ACK - so it is on the wire before close()."""
    mod = _module()
    src = (Path(mod.__file__)).read_text()
    body = src[src.index("  def abort(self"):src.index("  def mark(self")]
    assert "self._send(ID_HOST, bytes([CMD_ABORT]))" in body and "_expect_ack(CMD_ABORT" in body
    assert "_send_raw" not in body.split('"""')[-1]
    logs: list[str] = []
    f = _replay(mod, [])
    f.log = logs.append
    f.abort()      # nothing echoes on a replay: said in the log, never raised
    assert any("ABORT" in x for x in logs), logs

  def test_no_cancel_once_the_erase_has_begun(self):
    ok, msg, _board, _phases, _mod = _sim_run(cancel_in="write")
    assert ok, f"a Cancel in the write phase must be ignored: {msg}"

  def test_the_engine_running_is_refused_before_a_single_frame(self):
    """0x17C at warm idle (695 rpm, route 134) refuses with the screen's words, and nothing reaches the board."""
    ok, msg, board, _phases, mod = _sim_run(rpm=695)
    assert not ok and msg == mod.ENGINE_RUNNING, msg
    assert board.sent == []
    assert msg == "Turn the engine off - leave the ignition on - then update"
    # routes 135/136/137: 0 with the engine off, 32-188 cranking, never under 637 running
    assert 188 < mod.ENGINE_OFF_MAX_RPM < 637

  def test_no_engine_frame_is_allowed_and_ignition_off_is_refused(self):
    ok, msg, board, _phases, mod = _sim_run(rpm=None)
    assert ok, msg   # the bench: no car, no 0x17C
    # in the car (a transport that reads the ignition: the panda) no 0x17C is a blind gate - refused, nothing sent
    ok, msg, board, _phases, mod = _sim_run(rpm=None, ignition=True)
    assert not ok and msg == mod.NO_ENGINE_DATA and board.sent == [], msg
    ok, msg, board, _phases, mod = _sim_run(ignition=False)
    assert not ok and msg == mod.IGNITION_OFF and board.sent == []
    ok, msg, board, _phases, mod = _sim_run(ignition=True)
    assert ok, msg

  def test_moving_is_still_refused_first(self):
    ok, msg, board, _phases, _mod = _sim_run(speed=500)
    assert not ok and "moving" in msg and board.sent == []

  def test_nothing_new_reaches_the_board(self):
    """Backward compatible by construction: every frame sent is one the bootloader protocol v1 already has, so an old
    board updates exactly as before."""
    ok, msg, board, _phases, mod = _sim_run()
    assert ok, msg
    known = {mod.CMD_ENTER, mod.CMD_INFO, mod.CMD_BEGIN, mod.CMD_CHUNK, mod.CMD_CEND, mod.CMD_FINISH,
             mod.CMD_REBOOT, mod.CMD_ABORT}
    assert {d[0] for _, a, d in board.sent if a == mod.ID_HOST} <= known
    assert {a for _, a, _ in board.sent} <= {mod.ID_HOST, mod.ID_DATA}

  def test_the_trace_says_what_the_board_was_doing_at_the_knock(self):
    """0x70B per phase: `st` - "0/7" split at a standstill, "8/16" waiting for the comma at stock - with the EPS error
    state and the camera's LKAS_ON. It is the firmware's frame, so it shows in `pre` and `post` only."""
    mod = _module()
    assert mod.decode_grant(bytes([8, 16, 0, 0x40 | (4 << 2) | 0x80])) == (8, 16, 4, 1)
    assert mod.decode_grant(b"\x00") is None
    f = _replay(mod, [])
    f._marks = [(0.0, "start"), (5.0, "knock"), (6.0, "hold"), (12.0, "hello_after"), (14.0, "end")]
    grant = [(t / 10, (0 if t < 40 else 8, 7 if t < 40 else 16, 0, 0)) for t in range(50)] + \
            [(12.0 + t / 10, (8, 16, 2, 1)) for t in range(20)]
    rows = {r["p"]: r for r in f._phase_table([], [], [], [], grant)}
    assert rows["pre"]["st"] == "8/16" and rows["pre"]["eer"] == 0 and rows["pre"]["cam"] == 0
    assert "st" not in rows["hold"], "the bootloader sends no 0x70B"
    assert rows["post"]["st"] == "8/16" and rows["post"]["eer"] == 2 and rows["post"]["cam"] == 1

  def test_the_census_now_sees_a_module_answering_on_0x71a(self):
    mod = _module()
    assert 0x711 in mod.CENSUS_OWN and 0x70B in mod.CENSUS_OWN
    assert 0x71A not in mod.CENSUS_OWN and 0x718 not in mod.CENSUS_OWN


# ---------------------------------------------------------------------------
# BLR-v1 (DESIGN E.1, commit H1): the EPS update path is proven in the car, and the flasher is about to be refactored to
# serve a second board. This pins what the EPS side puts on the wire, byte for byte and on the fake clock, BEFORE the
# refactor - captured on the unmodified code - so the refactor cannot change it without this test saying so.

def _golden_image() -> bytes:
  """An APL1 app-slot image built here, not the bundled .bin: the transcript pins the CODE, and must not change every
  time a new EPS image is bundled. 10 chunks and 4 bytes, so the last chunk is short and so is its last DATA frame -
  as in the real images (49,740 bytes)."""
  n = 10 * 256 + 4
  img = bytearray((i * 37 + 11) & 0xFF for i in range(n))
  struct.pack_into("<II", img, 0, 0x20024000, APP_ORIGIN + 0x201)
  struct.pack_into("<4I", img, APP_ID_OFFSET, APP_ID_MAGIC, APP_ORIGIN, 0x5EED1234, 0)
  return bytes(img)


def _wire_transcript(scenario: str) -> list[str]:
  """One run_flash against the SimBoard on the fake clock, as text: every frame the flasher hands the transport (with
  the fake time it was handed over, the id and the bytes), every phase_cb dict, every log line, every progress
  callback, the trace summary and the result - in the order they happened."""
  mod = _module()
  clock = FakeTime()
  mod.time = clock
  mod.Flasher.save_trace = lambda self, directory=None: None   # never /data from a test
  lines: list[str] = []

  class Board(SimBoard):
    def send(self, can_id, data):
      lines.append(f"tx {self.clock.now:.6f} {can_id:03x} {bytes(data).hex()}")
      super().send(can_id, data)

  sc: dict[str, Any] = {"rpm": 0, "speed": 0, "ignition": True, "dry_run": False, "knock": True, "cancel": None,
                        "at_stock_3": None}
  sc.update({
    "full": {},
    "bench": {"ignition": None, "rpm": None},
    "dry_run": {"dry_run": True},
    "no_knock": {"knock": False},
    "cancel_check": {"cancel": "check"},
    "cancel_baseline": {"cancel": "baseline"},
    "cancel_stock": {"cancel": "stock"},
    "cancel_last_instant": {"cancel": 4.95},
    "cancel_write_ignored": {"cancel": "write"},
    "engine_at_gate": {"rpm": 695},
    "engine_in_countdown": {"at_stock_3": lambda b: setattr(b, "rpm", 700)},
    "engine_lost_in_countdown": {"at_stock_3": lambda b: setattr(b, "rpm", None)},
    "ignition_off_in_countdown": {"at_stock_3": lambda b: (setattr(b, "ignition", lambda: False), setattr(b, "rpm", None))},
    "ignition_off_at_gate": {"ignition": False},
    "no_engine_data": {"rpm": None},
    "moving": {"speed": 500},
  }[scenario])

  board = Board(mod, clock, 0x5EED1234, rpm=sc["rpm"], speed_cph=sc["speed"])
  if sc["ignition"] is not None:
    board.ignition = lambda: sc["ignition"]
  phases: list[dict] = []
  stock_t: list[float] = []

  def phase(d):
    phases.append(d)
    lines.append("ph " + json.dumps(d, sort_keys=True))
    if d["p"] == "stock":
      stock_t.append(clock.now)
      if d.get("left") == 3 and sc["at_stock_3"] is not None and len([p for p in phases if p.get("left") == 3]) == 1:
        sc["at_stock_3"](board)

  def cancel():
    c = sc["cancel"]
    if isinstance(c, float):
      return bool(stock_t) and clock.now >= stock_t[0] + c
    return bool(c) and bool(phases) and phases[-1]["p"] == c

  ok, msg = mod.run_flash(board, _golden_image(), log=lambda s: lines.append("log " + s),
                          progress=lambda p: lines.append(f"pct {p}"), dry_run=sc["dry_run"], knock=sc["knock"],
                          trace_out=lambda d: lines.append("trace " + json.dumps(d, sort_keys=True)),
                          phase=phase, should_cancel=cancel)
  lines.append(f"= {ok} {msg}")
  return lines


# sha256 of each scenario's transcript, captured on the unmodified flasher (sunnypilot nsw-live 55d9562b6).
# cancel_write_ignored is the same run as full on purpose: a Cancel after BEGIN is never even read.
EPS_WIRE_GOLDEN = {
  "full": "b41a17f4d77cfc6d25609523596963239d9d7dc2fe07edda5cdfc0009842e1ef",                       # 351 frames
  "bench": "e93e66901dc43b6b974e216bb41f60885e9e5c3f65eb40551122404b6913d2fe",                      # 351 frames
  "dry_run": "41f39bebc53fba65c2b890f7d3b60d63db4772fb0179acecdab960facc692707",                    # 6, ends in ABORT
  "no_knock": "0079de1e39a01aff583d8f56917479b7040cc38f26103f3b05bf7c32e22b5ede",                   # 0, no HELLO
  "cancel_check": "75928f3b8ccc2ba347af88e734927ce5921a394847179817f13fb26a398500b0",               # 0
  "cancel_baseline": "60ff36cb09eea548e7e738a26b4573152e88298f0d13a6cd9d000a891f173a75",            # 0
  "cancel_stock": "e3d274bd7370f9a557dc6eeffb0998025d23d2074f55e719356503dea85661af",               # 4, ABORT
  "cancel_last_instant": "323864dfba08889dbc31ec31d8891cb313e3f65d27b574514d3d28252a1ca677",        # 6, ABORT
  "cancel_write_ignored": "b41a17f4d77cfc6d25609523596963239d9d7dc2fe07edda5cdfc0009842e1ef",       # = full
  "engine_at_gate": "7519ed11b625c35aad4553ea93187c86d111f1ec3054a5e67697e5ed05fa27b8",             # 0
  "engine_in_countdown": "79d42537baa8f35739b6e7f3fda3939ad37c36f005ab7c56d052524cf7e51a1b",        # 5, ABORT
  "engine_lost_in_countdown": "c060c95be8116e17420c799828d81a94d90b207c259e1297303eebb1804a2271",   # 5, ABORT
  "ignition_off_in_countdown": "9ff53134c575a1a096f5b3447223e378e24104569a5baaa2b127490acac11e55",  # 5, ABORT
  "ignition_off_at_gate": "56ca02824c93d048d9286605cfb10ceb38d55ec7572d07f3abf2239663df7a3d",       # 0
  "no_engine_data": "9f39ca94f7cab0ce6f3a5e71b2e36e4323b70fc1ebb5bd34c798d720970c7af2",             # 0
  "moving": "14030b9f62ea65d604b4c239dc3686e6f293cc414530efbd0e1a8a00059a1391",                     # 0
}


class TestEpsWireTranscript(unittest.TestCase):
  def test_eps_wire_transcript_is_frozen(self):
    """THE EPS UPDATE PATH IS PROVEN IN THE CAR. What it puts on the wire - which frames, which bytes, in which order,
    at which (fake) time - and what it tells the screen and the log must stay exactly as they were captured, through
    the BLR refactor and after it. A mismatch here is not a test to re-capture: it is the EPS update changing, which
    needs a bench run (spare board, candleLight, A to B to A) before it may reach the car."""
    import hashlib
    assert set(EPS_WIRE_GOLDEN) == {"full", "bench", "dry_run", "no_knock", "cancel_check", "cancel_baseline",
                                    "cancel_stock", "cancel_last_instant", "cancel_write_ignored", "engine_at_gate",
                                    "engine_in_countdown", "engine_lost_in_countdown", "ignition_off_in_countdown",
                                    "ignition_off_at_gate", "no_engine_data", "moving"}
    for name, want in EPS_WIRE_GOLDEN.items():
      lines = _wire_transcript(name)
      got = hashlib.sha256("\n".join(lines).encode()).hexdigest()
      tx = sum(1 for ln in lines if ln.startswith("tx "))
      assert got == want, f"{name}: the EPS wire transcript changed ({len(lines)} lines, {tx} frames, last: {lines[-1]!r})"
