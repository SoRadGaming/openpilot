"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(UPDATER): since openpilot 1.0 AGNOS_VERSION carries a suffix ("20.8-sunnypilot.1") and its images come from another
host. The updater and the launcher compare the whole string, and nothing parses it as a number.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from openpilot.common.basedir import BASEDIR
from openpilot.common.test import OpenpilotTestCase
from openpilot.common.hardware.comma import agnos
from openpilot.system.updated import updated

ROOT = Path(BASEDIR)


def pinned() -> str:
  m = re.search(r'export AGNOS_VERSION="([^"]+)"', (ROOT / "launch_env.sh").read_text())
  assert m is not None
  return m.group(1)


class TestUpdaterCompare(OpenpilotTestCase):
  def _flashes(self, installed: str) -> bool:
    """handle_agnos_update() against the real launch_env.sh, with `installed` as the device's /VERSION."""
    with tempfile.TemporaryDirectory() as merged, \
         mock.patch.dict(os.environ, {"AGNOS_VERSION": installed}), \
         mock.patch.object(updated, "OVERLAY_MERGED", merged), \
         mock.patch.object(updated, "set_consistent_flag") as flag, \
         mock.patch.object(updated.HARDWARE, "get_os_version", return_value=installed), \
         mock.patch.object(agnos, "get_target_slot_number", return_value=1), \
         mock.patch.object(agnos, "flash_agnos_update") as flash:
      shutil.copy(ROOT / "launch_env.sh", merged)
      updated.handle_agnos_update()
      assert flash.called == flag.called, "the update is held back exactly while the OS is being flashed"
      return flash.called

  def test_the_suffix_is_part_of_the_version(self):
    want = pinned()
    assert not self._flashes(want)
    for installed in ("19.7", want.split("-")[0], want + "1"):
      if installed != want:
        assert self._flashes(installed), installed


class TestLauncherCompare(OpenpilotTestCase):
  def test_the_launcher_compares_the_whole_string(self):
    src = (ROOT / "launch_chffrplus.sh").read_text()
    line = 'if [ "$(< /VERSION)" != "$AGNOS_VERSION" ]; then'
    assert src.count(line) == 1
    with tempfile.TemporaryDirectory() as d:
      version = Path(d) / "VERSION"
      script = f'source "{ROOT}/launch_env.sh"\n{line.replace("/VERSION", str(version))} echo flash; else echo ok; fi'
      env = {k: v for k, v in os.environ.items() if k != "AGNOS_VERSION"}
      for installed, want in ((pinned(), "ok"), (pinned().split("-")[0] + "-other", "flash"), ("19.7", "flash")):
        version.write_text(installed + "\n")
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, check=True)
        assert out.stdout.strip() == want, installed

  def test_the_manifest_is_where_the_updater_and_the_launcher_look(self):
    manifest = json.loads((ROOT / "openpilot/system/hardware/comma/agnos.json").read_text())
    assert {p["name"] for p in manifest} >= {"boot", "system"}
    assert all(p["url"].startswith("https://") and p["url"].endswith(".img.xz") for p in manifest)
