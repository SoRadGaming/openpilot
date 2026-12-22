#pragma once

#include <cstdint>

// FORK(SWAGLOG): one log line per interval for a line that can flood, with the count of the ones held back.
//
// pandad's "sendcan too old to send" fires once per queued sendcan message when the send thread was held up for over
// a second: route 145 (the KTuner bus-off) logged 699 of them, 320 KB, in 0.3 s. Since sync1207 swaglog goes over a
// Unix datagram socket that drops whatever does not fit (P20), and a burst like that crowds out the ERROR lines the
// bus-off is diagnosed from. With this, that burst is one line, and one more with the other 698 on the first fresh
// sendcan sent a second or more after it (none if sending never resumes). Test:
// sunnypilot/selfdrive/pandad/tests/test_log_rate.py.
class LogRate {
public:
  explicit LogRate(uint64_t interval_ns) : interval_ns_(interval_ns) {}

  // true when a line may be logged at now_ns: the first call, or interval_ns since the last line allowed.
  // After a true, suppressed() is how many calls were held back since the line before it.
  bool allow(uint64_t now_ns) {
    if (allowed_once_ && now_ns - last_ns_ < interval_ns_) {
      held_++;
      return false;
    }
    suppressed_ = held_;
    held_ = 0;
    last_ns_ = now_ns;
    allowed_once_ = true;
    return true;
  }

  uint64_t suppressed() const { return suppressed_; }

  // for a line once the flood is over: the count of the calls held back, when there are any and the interval allows a
  // line at now_ns, else 0. A non-zero count is a line: it restarts the interval and is not counted again.
  uint64_t take_held(uint64_t now_ns) {
    if (held_ == 0 || (allowed_once_ && now_ns - last_ns_ < interval_ns_)) {
      return 0;
    }
    const uint64_t n = held_;
    held_ = 0;
    suppressed_ = 0;
    last_ns_ = now_ns;
    return n;
  }

private:
  uint64_t interval_ns_;
  uint64_t last_ns_ = 0;
  uint64_t held_ = 0;
  uint64_t suppressed_ = 0;
  bool allowed_once_ = false;
};
