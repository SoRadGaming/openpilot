"""FORK: the exposure half of commaai/openpilot#39809 (sensors/os04c10.cc), held on the source.

camerad writes a new exposure to the os04c10 once per frame, high byte then low byte, with no group hold. Since the 1.0
base that is often about 50 ms after the frame's start (8 to 27 % of the road frames within 2 ms of it on three drives,
none on the base before), when the sensor starts its next frame. Cut in two there, 2303 -> 2304 lines (0x08ff -> 0x0900)
reads 0x09ff, 2559 lines: longer than the 50 ms between two sync pulses, so the sensor would miss one and that camera be
a frame behind."""
import re
from pathlib import Path

from openpilot.common.basedir import BASEDIR
from openpilot.common.test import OpenpilotTestCase

SENSORS = Path(BASEDIR) / "openpilot/system/camerad/sensors"
EXPOSURE_MARGIN = 8  # lines: a longer exposure than the frame's length minus this stretches the frame (#39809)
SYNC_LINES = 2360  # the longest frame known to end before the next sync pulse: upstream's own frame length


def number(pattern: str, text: str) -> int:
  found = re.findall(pattern, text, re.M)
  assert len(found) == 1, (pattern, found)
  return int(found[0], 0)


class TestOs04c10Exposure(OpenpilotTestCase):
  def test_a_write_cut_in_two_never_outlasts_the_frame(self):
    source, registers = (SENSORS / "os04c10.cc").read_text(), (SENSORS / "os04c10_registers.h").read_text()
    shortest, longest = (number(rf"^  exposure_time_{end} = (\d+);", source) for end in ("min", "max"))
    frame = number(r"\{0x380e, (0x\w+)\}", registers) << 8 | number(r"\{0x380f, (0x\w+)\}", registers)
    self.assertIn("{0x3501, long_time>>8}, {0x3502, long_time&0xFF},", source)

    exposures = range(shortest, longest + 1)
    cut = max(max(e >> 8 for e in exposures) << 8 | max(e & 0xff for e in exposures if e >> 8 == high) for high in {e >> 8 for e in exposures})
    self.assertLessEqual(longest + EXPOSURE_MARGIN, frame)
    self.assertLessEqual(max(frame, cut + EXPOSURE_MARGIN), SYNC_LINES, f"up to {longest} lines, a cut write can read {cut}")
