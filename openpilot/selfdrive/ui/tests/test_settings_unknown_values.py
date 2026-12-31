"""FORK(UPSTREAM-FIX): a setting saved with a value this version does not know (another version's, a restored backup's) must
not take the comma 4's screen down: every settings page is built as the screen starts (sunnypilot pull request 2180).

The real pages with the real Params, in a headless raylib window in a child process (the test_software_update_button.py
pattern): no window at all is a skip, anything after the window opened is a real result."""
import json
import os
import subprocess
import sys
import unittest

CHILD = r'''
import json, os, socket, traceback


def no_network(*args, **kwargs):
  raise OSError("no network in this test")


socket.getaddrinfo = no_network

import raylib_nb as rl
from openpilot.common.params import Params, ParamKeyType
from openpilot.common.prefix import OpenpilotPrefix
from openpilot.system.ui.lib.application import gui_app

with OpenpilotPrefix():
  gui_app.init_window("unknown-values-test")
  print("INIT_OK", flush=True)
  params = Params()
  for key in params.all_keys():
    if (default := params.get_default_value(key)) is not None:
      params.put(key, default, block=True)

  read = set()
  params_get = Params.get

  def get(self, key, *args, **kwargs):
    read.add(key.decode() if isinstance(key, bytes) else key)
    return params_get(self, key, *args, **kwargs)

  Params.get = get

  from openpilot.selfdrive.ui.mici.layouts.settings.developer import DeveloperLayoutMici
  from openpilot.selfdrive.ui.mici.layouts.settings.device.device_layout import DeviceLayoutMici
  from openpilot.selfdrive.ui.mici.layouts.settings.driving import DrivingLayoutMici
  from openpilot.selfdrive.ui.mici.layouts.settings.software import SoftwareLayoutMici
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.board import BoardLayoutMici
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.home import MiciHomeLayoutSP
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.maps import MapsLayoutMici
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.models import ModelsLayoutMici
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.sunnylink import SunnylinkLayoutMici
  from openpilot.selfdrive.ui.sunnypilot.mici.layouts.vehicle import VehicleLayoutMici
  from openpilot.selfdrive.ui.ui_state import ui_state
  from openpilot.sunnypilot import get_sanitize_int_param

  RECT = rl.Rectangle(0, 0, gui_app.width, gui_app.height)

  def show(page):
    widget = page()
    widget.set_rect(RECT)
    widget.show_event()
    rl.begin_drawing()
    try:
      widget.render(RECT)
    finally:
      rl.end_drawing()
      widget.hide_event()
    return widget

  def show_all():
    raised = []
    for page in (DrivingLayoutMici, DeviceLayoutMici, DeveloperLayoutMici, SoftwareLayoutMici, SunnylinkLayoutMici,
                 ModelsLayoutMici, VehicleLayoutMici, BoardLayoutMici, MapsLayoutMici, MiciHomeLayoutSP):
      try:
        ui_state.update_params()
        show(page)
      except Exception as e:
        raised.append(f"{page.__name__}: {type(e).__name__}: {e} ({traceback.extract_tb(e.__traceback__)[-1].name})")
    return raised

  def saved(key):
    path = params.get_param_path(key)
    if not os.path.exists(path):
      return None
    with open(path, "rb") as f:
      return f.read()

  def save(key, raw):
    path = params.get_param_path(key)
    if os.path.lexists(path):
      os.unlink(path)
    if raw is not None:
      with open(path, "wb") as f:
        f.write(raw)

  out = {"defaults": show_all(), "raised": {}, "personality": {}}
  out["numbers"] = sorted(k for k in read if params.get_type(k) in (ParamKeyType.INT, ParamKeyType.FLOAT))
  for key in out["numbers"]:
    was = saved(key)
    for raw in (b"99", b"-1", b"x"):
      save(key, raw)
      if raised := show_all():
        out["raised"][f"{key}={raw.decode()}"] = raised
    save(key, was)

  for raw in (b"0", b"1", b"2", b"3", b"4", b"-1", b"x", None):
    save("LongitudinalPersonality", raw)
    try:
      shown = show(DrivingLayoutMici)._personality_toggle.value
    except IndexError as e:
      shown = repr(e)
    kept = saved("LongitudinalPersonality") == raw
    out["personality"][str(raw and raw.decode())] = [shown, kept, get_sanitize_int_param("LongitudinalPersonality", 0, 2, params)]
  print("RESULT " + json.dumps(out), flush=True)
os._exit(0)
'''


class TestUnknownSavedValues(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    env = {**os.environ, "RAYLIB_BACKEND": "headless", "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    p = subprocess.run([sys.executable, "-c", CHILD], env=env, capture_output=True, text=True, timeout=120)
    if "INIT_OK" not in p.stdout:
      raise unittest.SkipTest(f"no headless raylib window here: {p.stderr[-300:]}")
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    assert lines, p.stderr[-2000:]
    cls.r = json.loads(lines[-1][len("RESULT "):])

  def test_every_page_opens_with_any_number_saved(self):
    self.assertEqual(self.r["defaults"], [])
    self.assertIn("LongitudinalPersonality", self.r["numbers"])
    self.assertGreater(len(self.r["numbers"]), 10)
    self.assertEqual(self.r["raised"], {})

  def test_the_personality_shown_is_the_one_the_car_drives_with(self):
    options = ["aggressive", "standard", "relaxed"]
    for saved, (shown, kept, driven) in self.r["personality"].items():
      self.assertEqual(shown, options[driven], saved)
      self.assertTrue(kept, f"{saved}: showing the page changed the saved value")
    self.assertEqual({k: v[0] for k, v in self.r["personality"].items() if k in ("1", "4", "-1", "x", "None")},
                     {"1": "standard", "4": "relaxed", "-1": "aggressive", "x": "standard", "None": "standard"})


if __name__ == "__main__":
  unittest.main()
