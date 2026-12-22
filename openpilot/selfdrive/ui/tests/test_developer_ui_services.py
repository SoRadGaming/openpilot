"""
Every service the developer UI reads is one the UI subscribes to (a guard added at the sync1207 merge).

A SubMaster asked for a service it was not built with raises KeyError, and the onroad view draws the developer UI every
frame, so a dropped subscription takes the whole UI down. The sync's plan feared exactly that for
developer_ui/elements.py's GPS fallback when sunnypilot's UIStateSP dropped "gpsLocation" from its own list; upstream
subscribes it in the base UIState instead (4c362ca32, nav alpha #39066), so the element reads it unchanged. It stays on
the raw GPS services rather than gpsLocationSP, which has no altitude for the ALT. element.
"""
import re
import unittest
from pathlib import Path

DEV_UI = Path(__file__).parents[1] / "sunnypilot/onroad/developer_ui"
READ = re.compile(r"\bsm(?:\.valid|\.alive|\.updated)?\[['\"](\w+)['\"]\]")


class TestDeveloperUiServices(unittest.TestCase):
  def test_every_service_it_reads_is_subscribed(self):
    from openpilot.selfdrive.ui.ui_state import ui_state
    read = {name for f in sorted(DEV_UI.glob("*.py")) for name in READ.findall(f.read_text(encoding="utf-8"))}
    assert {"carState", "gpsLocation", "gpsLocationExternal"} <= read, "the scan found the GPS fallback"
    missing = sorted(read - set(ui_state.sm.data))
    assert not missing, f"the developer UI reads services the UI does not subscribe to: {missing}"


if __name__ == "__main__":
  unittest.main()
