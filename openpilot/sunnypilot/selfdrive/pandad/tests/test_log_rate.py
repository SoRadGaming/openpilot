"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(SWAGLOG): pandad's "sendcan too old to send" is logged once a second at most, with the count held back
(selfdrive/pandad/log_rate.h, sync1207 P20). The header that ships is compiled here with a small driver; a header that
does not compile FAILS, only a machine without a C++ compiler skips. pandad.cc's use of it is pinned on the source.

Route 145 (the KTuner bus-off) logged 699 of these lines, 320 KB, in 0.3 s: now one line, and one more with the other
698 once a fresh sendcan is sent again (or, in a flood that lasts, the count on each line a second apart). Since
sync1207 swaglog drops what does not fit in its datagram socket, and a burst like that crowded out the ERROR lines the
bus-off is diagnosed from.
"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from openpilot.common.test import OpenpilotTestCase

ROOT = Path(__file__).parents[4]   # openpilot/
HEADER = ROOT / "selfdrive/pandad/log_rate.h"
PANDAD = ROOT / "selfdrive/pandad/pandad.cc"
S = 1_000_000_000


def F(t: int) -> str:
  """A fresh sendcan sent at t."""
  return f"F{t}"

DRIVER = r"""
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include "log_rate.h"
int main(int argc, char **argv) {
  LogRate r(argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1000000000ULL);
  char tok[32];
  while (std::scanf("%31s", tok) == 1) {
    if (tok[0] == 'F') {  // F<t>: a fresh sendcan sent at t, which may take what is held
      std::printf("F %" PRIu64 "\n", r.take_held(std::strtoull(tok + 1, nullptr, 10)));
      continue;
    }
    const uint64_t t = std::strtoull(tok, nullptr, 10);
    if (r.allow(t)) std::printf("%" PRIu64 " %" PRIu64 "\n", t, r.suppressed());
  }
  return 0;
}
"""


class TestLogRate(OpenpilotTestCase):
  @classmethod
  def setup_class(cls):
    cls._tmp = tempfile.TemporaryDirectory()
    cxx = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    cls.drv = None
    if cxx is None:
      return
    d = Path(cls._tmp.name)
    (d / "drv.cc").write_text(DRIVER)
    r = subprocess.run([cxx, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{HEADER.parent}", str(d / "drv.cc"),
                        "-o", str(d / "drv")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    cls.drv = d / "drv"

  @classmethod
  def teardown_class(cls):
    cls._tmp.cleanup()

  def lines(self, times, interval=S) -> list[tuple]:
    """A number is a sendcan too old at that time, F(t) a fresh one sent. A logged line is (t, suppressed); a fresh
    send is ("F", the count it logs, 0 for no line)."""
    if self.drv is None:
      self.skipTest("no C++ compiler")
    out = subprocess.check_output([str(self.drv), str(interval)], input="\n".join(map(str, times)) + "\n", text=True)
    return [(a if a == "F" else int(a), int(b)) for a, b in (line.split() for line in out.splitlines())]

  def test_the_first_line_is_logged(self):
    assert self.lines([5 * S]) == [(5 * S, 0)]

  def test_a_burst_is_one_line_and_its_count_goes_on_the_next(self):
    # route 145's shape: 699 lines in 0.3 s, then the next one a while later
    burst = [10 * S + i * (3 * S // 10) // 699 for i in range(699)]
    assert self.lines(burst + [20 * S]) == [(10 * S, 0), (20 * S, 698)]

  def test_the_rest_of_a_burst_is_counted_once_sending_resumes(self):
    # route 145 had one burst and no second: without this, the other 698 would never be counted. The line waits for
    # the interval like any other, so it comes with the first fresh send a second after the burst's line
    burst = [10 * S + i * (3 * S // 10) // 699 for i in range(699)]
    got = self.lines(burst + [F(10 * S + 4 * S // 10), F(11 * S), F(11 * S + 1), 11 * S + S // 2, 12 * S])
    assert got == [(10 * S, 0), ("F", 0), ("F", 698), ("F", 0), (12 * S, 1)], got

  def test_a_fresh_send_with_nothing_held_logs_nothing(self):
    assert self.lines([F(S), F(5 * S), 6 * S]) == [("F", 0), ("F", 0), (6 * S, 0)]

  def test_interleaved_fresh_and_old_is_still_one_line_a_second(self):
    # sendcan ages hovering around the 1 s cut-off: old and fresh alternate at 100 Hz for 10 s
    seq = [S + i * S // 100 if i % 2 == 0 else F(S + i * S // 100) for i in range(1000)]
    got = self.lines(seq + [F(20 * S)])   # and a fresh send long after, which takes the last second's
    logged = [g for g in got if g[0] != "F" or g[1]]
    assert len(logged) <= 12, logged
    old = sum(1 for s in seq if isinstance(s, int))
    counted = len([g for g in got if g[0] != "F"]) + sum(n for _, n in got)
    assert counted == old, (old, counted)   # each old one is a line or in exactly one count

  def test_once_per_interval_under_a_steady_flood(self):
    flood = [S + i * S // 100 for i in range(1000)]   # 100 Hz for 10 s, the sendcan rate
    got = self.lines(flood)
    assert [t for t, _ in got] == [S + k * S for k in range(10)], got
    assert [n for _, n in got] == [0] + [99] * 9

  def test_the_interval_boundary(self):
    assert self.lines([S, 2 * S - 1, 2 * S]) == [(S, 0), (2 * S, 1)]

  def test_nothing_is_lost_from_the_count(self):
    times = sorted({S + (i * 7919 * 1000) % (5 * S) for i in range(3000)})
    got = self.lines(times)
    # every call up to the last line logged is that line, an earlier one, or in a count; later ones wait for a line
    assert len(got) + sum(n for _, n in got) == sum(1 for t in times if t <= got[-1][0])
    assert len(got) == 5, got


class TestPandadWiring(OpenpilotTestCase):
  def test_pandad_logs_the_line_through_the_rate(self):
    src = PANDAD.read_text(encoding="utf-8")
    assert '#include "selfdrive/pandad/log_rate.h"' in src
    body = src[src.index("void can_send_thread("):src.index("void can_recv(")]
    assert "LogRate too_old_log(1000000000ULL);" in body
    assert body.index("LogRate too_old_log") < body.index("while (!do_exit)"), "one limiter for the thread, not per message"
    m = re.search(r"if \(too_old_log\.allow\(now\)\) \{\s*LOGE\(\"sendcan too old to send: ", body)
    assert m, "the line is logged only when the limiter allows it"
    assert "too_old_log.suppressed()" in body[m.end():]
    # the rest of a burst: one line when a fresh sendcan is sent again, before the send
    t = re.search(r"if \(const uint64_t held = too_old_log\.take_held\(now\)\) \{[^}]*\n\s*LOGE\(\"sendcan too old to send: ", body)
    assert t, "the count held back is logged once sending resumes"
    assert t.start() < body.index("panda->can_send(event.getSendcan());") < m.start()
    # one clock read, taken before the age check that both branches hang off
    clock = body.index("const uint64_t now = nanos_since_boot();")
    assert clock < body.index("if ((now - event.getLogMonoTime() < 1e9) && !fake_send) {") < t.start()
    assert body.count('"sendcan too old to send: ') == 2, "no other unthrottled copy of the line"
    assert src.count('"sendcan too old to send: ') == 2

  def test_the_header_needs_only_cstdint(self):
    h = HEADER.read_text(encoding="utf-8")
    assert re.findall(r"#include <([\w/.]+)>", h) == ["cstdint"] and '#include "' not in h
