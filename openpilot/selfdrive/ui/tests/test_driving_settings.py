"""
FORK(CLOSE-FOLLOW): the comma 4's Settings > driving page (mici driving.py) with the fork's lines that lived in its
toggles.py before upstream renamed the page (ef9a8d4a6, sync1207):

  close follow   the "close follow at 1 bar" switch (CloseFollow), shown on the Elesys Accord with openpilot
                 longitudinal only
  speed hold     the "hold set speed" switch (ElesysSpeedHold), next to it and shown on the same car
  radar dots     the "radar dots" switch (HudRadarDots), on every car
  distance bars  the "car and distance bars" switch (HudDistanceBars), next to it: the black side panel's, off by default
  a pick leaves  a personality picked here clears CloseFollowOneBar, on the toggle's own Params handle, before the
                 toggle writes the personality (distance_bars.py "ONLY THE BUTTON ENTERS IT")
  description    the personality's long-press description is the Elesys Accord's own there (personality_text.py: relaxed
                 has a longer gap, the gas follows the speed hold), upstream's on every other car
  D10            bar 1 - aggressive with the 1-bar mode in effect - reads "close follow" under the personality, as the
                 dash (one bar) and the driving-personality popup show it

The rule and the name are tested in-process (driving.py imports without a window). The page itself is driven in a
headless raylib window in a child process (the test_software_update_button.py pattern): no window at all is a skip,
anything after the window opened is a real result.
"""
import json
import os
import subprocess
import sys
import unittest

from openpilot.cereal import custom
from opendbc.car.structs import car
from opendbc.car.honda.values import HONDA_ELESYS
from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP

ELESYS = sorted(HONDA_ELESYS)[0]


def _cp(fingerprint=ELESYS, brand="honda", op_long=True):
  return car.CarParams.new_message(brand=brand, carFingerprint=fingerprint, openpilotLongitudinalControl=op_long).as_reader()


def _cp_sp(stock_acc=False):
  return custom.CarParamsSP.new_message(flags=HondaFlagsSP.ELESYS_STOCK_ACC.value if stock_acc else 0).as_reader()


class _Params:
  def __init__(self, **v):
    self.v = v

  def get(self, key, block=False, return_default=False):
    if key not in self.v and return_default:
      return {"CloseFollow": True, "CloseFollowOneBar": False, "LongitudinalPersonality": 1}.get(key)
    return self.v.get(key)


class _Broken:
  def get(self, *a, **k):
    raise OSError("no params")


class TestTheOneBarRule(unittest.TestCase):
  """close_follow_one_bar(): DistanceBars.one_bar() read from params, for the offroad page."""

  def test_in_effect(self):
    from openpilot.selfdrive.ui.mici.layouts.settings.driving import close_follow_one_bar as rule
    on = {"CloseFollow": True, "CloseFollowOneBar": True, "LongitudinalPersonality": 0}
    assert rule(_Params(**on), _cp(), _cp_sp())
    assert rule(_Params(CloseFollowOneBar=True, LongitudinalPersonality=0), _cp(), _cp_sp()), "the switch's default is on"

  def test_not_in_effect(self):
    from openpilot.selfdrive.ui.mici.layouts.settings.driving import close_follow_one_bar as rule
    on = {"CloseFollow": True, "CloseFollowOneBar": True, "LongitudinalPersonality": 0}
    assert not rule(_Params(**{**on, "CloseFollow": False}), _cp(), _cp_sp()), "the switch is the master"
    assert not rule(_Params(**{**on, "CloseFollowOneBar": False}), _cp(), _cp_sp())
    assert not rule(_Params(**{k: v for k, v in on.items() if k != "CloseFollowOneBar"}), _cp(), _cp_sp()), "default off"
    for p in (1, 2):
      assert not rule(_Params(**{**on, "LongitudinalPersonality": p}), _cp(), _cp_sp()), "only aggressive is bar 1"
    assert not rule(_Params(**on), _cp(op_long=False), _cp_sp()), "stock longitudinal"
    assert not rule(_Params(**on), _cp(), _cp_sp(stock_acc=True)), "stock ACC mode"
    assert not rule(_Params(**on), _cp("TOYOTA_RAV4", brand="toyota"), _cp_sp()), "another car"
    assert not rule(_Params(**on), None, None), "no CarParams yet"
    assert not rule(_Broken(), _cp(), _cp_sp()), "unreadable is off"

  def test_the_name(self):
    from openpilot.selfdrive.ui.mici.layouts.settings.driving import personality_shown
    from openpilot.sunnypilot.selfdrive.controls.lib.distance_bars import ONE_BAR_NAME
    assert ONE_BAR_NAME == "close follow"
    assert personality_shown("aggressive", True) == "close follow"
    assert personality_shown("aggressive", False) == "aggressive"
    for v in ("standard", "relaxed"):
      assert personality_shown(v, True) == v and personality_shown(v, False) == v


CHILD = r'''
import json
from types import SimpleNamespace
import raylib_nb as rl
from openpilot.system.ui.lib.application import gui_app, MousePos
gui_app.init_window("driving-settings-test")
print("INIT_OK", flush=True)

# A checkout without git-lfs objects has pointer files for some of upstream's icons (the cruise speed dial): such an
# icon draws as a blank of its size here. Only a pointer: any other image that fails to load still fails the test.
_texture = gui_app.texture
def texture(path, width, height, *a, **k):
  try:
    return _texture(path, width, height, *a, **k)
  except ZeroDivisionError:
    from openpilot.system.ui.lib.application import ASSETS_DIR
    if ASSETS_DIR.joinpath(path).read_bytes()[:24] == b"version https://git-lfs.":
      return rl.Texture(0, round(width), round(height), 1, 7)
    raise
gui_app.texture = texture

from openpilot.cereal import custom, log
from opendbc.car.structs import car
from opendbc.car.honda.values import HONDA_ELESYS
from opendbc.sunnypilot.car.honda.values_ext import HondaFlagsSP
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.mici.widgets import button
from openpilot.selfdrive.ui.mici.layouts.settings import driving


class FakeParams:
  def __init__(self):
    self.v = {}
    self.log = []
  def get(self, key, block=False, return_default=False):
    if key not in self.v and return_default:
      return {"CloseFollow": True, "LongitudinalPersonality": 1, "InitialCruiseSpeedKph": 0}.get(key)
    return self.v.get(key)
  def get_bool(self, key, block=False, default=False):
    return bool(self.v.get(key, default))
  def put(self, key, value, block=False):
    self.log.append(["put", key, value])
    self.v[key] = value
  def put_bool(self, key, value, block=False):
    self.log.append(["put_bool", key, bool(value)])
    self.v[key] = bool(value)
  def remove(self, key):
    self.v.pop(key, None)


class FakeSM:
  def __init__(self):
    self.updated = {"selfdriveState": False, "selfdriveStateSP": False}
    self.sd = log.SelfdriveState.new_message(personality="aggressive")
    self.sp = custom.SelfdriveStateSP.new_message()
  def __getitem__(self, key):
    return {"selfdriveState": self.sd, "selfdriveStateSP": self.sp}[key]


P = FakeParams()
button.Params = lambda: P          # every toggle's own handle is the page's params
ui_state.params = P
ui_state.update_params = lambda: None
ui_state.started = False
ui_state.has_longitudinal_control = True
ELESYS = sorted(HONDA_ELESYS)[0]


def cp(fingerprint=ELESYS, brand="honda", op_long=True):
  return car.CarParams.new_message(brand=brand, carFingerprint=fingerprint, openpilotLongitudinalControl=op_long).as_reader()


ui_state.CP = cp()
ui_state.CP_SP = custom.CarParamsSP.new_message().as_reader()
P.v.update({"CloseFollow": True, "CloseFollowOneBar": True, "LongitudinalPersonality": 0, "HudRadarDots": True,
            "ElesysSpeedHold": True})
out = {}

page = driving.DrivingLayoutMici()
page.show_event()


def frame():
  rl.begin_drawing()
  page.render(rl.Rectangle(0, 0, 536, 240))
  rl.end_drawing()


def view():
  t = page._personality_toggle
  return {"value": t.value, "shown": t._sub_label.text, "close_follow": bool(page._close_follow_toggle.is_visible),
          "speed_hold": bool(page._speed_hold_toggle.is_visible)}


for _ in range(3):
  frame()
items = page._scroller._items
names = [getattr(w, "param", getattr(w, "_param", type(w).__name__)) for w in items]
out["page"] = {"items": names, "radar_checked": bool(items[names.index("HudRadarDots")]._checked),
               "radar_visible": bool(items[names.index("HudRadarDots")].is_visible),
               "close_follow_checked": bool(page._close_follow_toggle._checked), **view()}
bars = items[names.index("HudDistanceBars")]
P.log.clear()
out["bars"] = {"checked": bool(bars._checked), "visible": bool(bars.is_visible), "text": bars.text}
bars._handle_mouse_release(MousePos(10, 10))
out["bars"]["tap"] = [list(P.log), bool(bars._checked)]
P.log.clear()

hold = items[names.index("ElesysSpeedHold")]
out["hold"] = {"text": hold.text, "checked": bool(hold._checked)}
hold._handle_mouse_release(MousePos(10, 10))
out["hold"]["tap"] = [list(P.log), bool(hold._checked)]
P.log.clear()
push, gui_app.push_widget = gui_app.push_widget, lambda w: cards.extend(w._scroller._items[1:])
cards = []
hold._long_press_callback()
gui_app.push_widget = push
out["hold"]["cards"] = [c._sub_label.text for c in cards]

# the switch off: no 1-bar mode, bar 2 is aggressive again
P.v["CloseFollow"] = False
page._update_one_bar(read_now=True)
frame()
out["switch_off"] = view()
P.v["CloseFollow"] = True
page._update_one_bar(read_now=True)
out["switch_on"] = view()

# the description a long press opens: this car's own, upstream's on every other car
shown = []
from openpilot.selfdrive.ui.mici.widgets import dialog


def description(CP):
  shown.clear()
  ui_state.CP, was = CP, ui_state.CP
  page._personality_toggle._long_press_callback()
  ui_state.CP = was
  return list(shown)


# (the class the toggle took when it was built)
dialog.SettingDescriptionDialog.__init__ = lambda self, title, text, icon=None: shown.extend([title, text])
push, gui_app.push_widget = gui_app.push_widget, lambda w: None
out["description"] = {"elesys": description(cp()), "other": description(cp("TOYOTA_RAV4", brand="toyota")), "none": description(None)}
gui_app.push_widget = push

# a tap: the 1-bar mode is left, on the toggle's own handle, before the personality
P.log.clear()
page._personality_toggle._handle_mouse_release(MousePos(10, 10))
frame()
out["tap"] = {"log": list(P.log), "same_handle": page._personality_toggle._params is P, **view()}
P.log.clear()
page._personality_toggle._handle_mouse_release(MousePos(10, 10))
out["tap_again"] = {"log": list(P.log), **view()}
page._personality_toggle._handle_mouse_release(MousePos(10, 10))
page._update_one_bar(read_now=True)
out["back_to_aggressive"] = {"disk": [P.v["LongitudinalPersonality"], P.v["CloseFollowOneBar"]], **view()}

# every other car: no switch, no 1-bar mode on the page
P.v["CloseFollowOneBar"] = True
ui_state.CP = cp("TOYOTA_RAV4", brand="toyota")
page._update_toggles()
frame()
out["other_car"] = view()
ui_state.CP = cp(op_long=False)
ui_state.has_longitudinal_control = False
page._update_toggles()
out["stock_long"] = view()
ui_state.CP = cp()
ui_state.has_longitudinal_control = True
ui_state.CP_SP = custom.CarParamsSP.new_message(flags=HondaFlagsSP.ELESYS_STOCK_ACC.value).as_reader()
page._update_toggles()
out["stock_acc"] = view()
ui_state.CP_SP = custom.CarParamsSP.new_message().as_reader()
page._update_toggles()
out["elesys_again"] = view()

# onroad: what selfdrived publishes, not the disk
sm = FakeSM()
ui_state.sm = sm
ui_state.started = True
P.v["CloseFollowOneBar"] = False
sm.updated["selfdriveStateSP"] = True
sm.sp.closeFollowOneBar = True
frame()
out["onroad_one_bar"] = view()
sm.sp.closeFollowOneBar = False
frame()
out["onroad_two_bars"] = view()
sm.updated["selfdriveStateSP"] = False
P.v["CloseFollowOneBar"] = True
frame()
out["onroad_disk_ignored"] = view()
print("RESULT " + json.dumps(out), flush=True)
'''


class TestTheDrivingPage(unittest.TestCase):
  r: dict = {}
  stdout = stderr = ""
  returncode = -1

  @classmethod
  def setUpClass(cls):
    env = {**os.environ, "RAYLIB_BACKEND": "headless", "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    p = subprocess.run([sys.executable, "-c", CHILD], env=env, capture_output=True, text=True, timeout=120)
    cls.stdout, cls.stderr, cls.returncode = p.stdout, p.stderr, p.returncode
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    cls.r = json.loads(lines[-1][len("RESULT "):]) if lines else {}

  def setUp(self):
    if "INIT_OK" not in self.stdout:
      self.skipTest(f"no headless raylib window here: {self.stderr[-300:]}")
    assert self.returncode == 0 and self.r, self.stderr[-2000:]

  def test_the_fork_switches_are_on_the_page(self):
    p = self.r["page"]
    assert p["items"][:3] == ["LongitudinalPersonality", "CloseFollow", "ElesysSpeedHold"], p["items"]
    assert p["items"][-3:] == ["HudRadarDots", "HudDistanceBars", "OpenpilotEnabledToggle"], p["items"]
    assert p["radar_checked"] and p["radar_visible"], "radar dots: refreshed from params, on every car"
    assert p["close_follow_checked"] and p["close_follow"], "close follow: shown on the Elesys Accord with op long"

  def test_the_distance_bars_switch(self):
    b = self.r["bars"]
    assert b["text"] == "car and distance bars" and b["visible"] and not b["checked"], f"no value stored: off {b}"
    assert b["tap"] == [[["put_bool", "HudDistanceBars", True]], True], b

  def test_the_speed_hold_switch(self):
    h = self.r["hold"]
    assert h["text"] == "hold set speed" and h["checked"], f"refreshed from params {h}"
    assert h["tap"] == [[["put_bool", "ElesysSpeedHold", False]], False], h

  def test_the_speed_hold_texts_say_what_the_rule_does(self):
    # the numbers on the comma 4 and in sunnylink are the rule's own, and every sentence has a card of its own
    from openpilot.cereal import log
    from openpilot.common.constants import CV
    from openpilot.sunnypilot import sunnylink
    from openpilot.sunnypilot.selfdrive.controls.lib import speed_hold as sh

    def find(node):
      if isinstance(node, dict) and node.get("key") == "ElesysSpeedHold":
        return node
      children = node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
      return next((hit for hit in map(find, children) if hit), None)

    cards = self.r["hold"]["cards"]
    assert len(cards) == 8 and all(c.endswith(".") for c in cards), cards
    with open(os.path.join(os.path.dirname(sunnylink.__file__), "settings_ui.json"), encoding="utf-8") as f:
      app = find(json.load(f))
    assert app is not None
    starts, full = (round(v * CV.MS_TO_KPH) for v in sh.SPEED_BP)
    near = round(sh.LEAD_SPEED_BP[0] * CV.MS_TO_KPH)
    assert f"Starts at {starts} km/h, full from {full}." in cards[3], cards
    assert f"starts at {starts} km/h and is in full from {full}" in app["description"], app
    assert f"or {sh.LEAD_NEAR:.0f} s at {near} km/h and less" in cards[5], cards
    assert f"or {sh.LEAD_NEAR:.0f} seconds at {near} km/h and under" in app["description"], app
    for v_kph in (60, 80, 100, 110):   # "about 2 seconds"
      assert abs(sh.LEAD_TIME + sh.LEAD_ROOM / (v_kph * CV.KPH_TO_MS) - 2) < 0.3, v_kph
    assert f"less than {sh.ASKED_CLEAR:.0f} seconds ahead" in app["description"], app
    assert "Raise the set speed" in cards[1] and "a higher limit by itself" in cards[2] and "a higher limit by itself" in app["description"], "a raise"
    assert f"with about {round(sh.RAISE_LOST * CV.MS_TO_KPH)} km/h lost" in app["description"], app   # and when it is over
    assert "a touch of the gas" in app["description"] and "a lower speed limit" in app["description"], app
    P = log.LongitudinalPersonality
    for p, name in ((P.aggressive, "on aggressive"), (P.standard, "on standard"), (P.relaxed, "on relaxed")):
      assert f"{sh.HOLD_ACCEL[p]:.2f} {'m/s^2 ' if p == P.aggressive else ''}{name}" in app["details"], app
    assert f"for {sh.LEAD_LOST_WAIT:.0f} seconds after a near car is gone" in app["details"], app
    assert f"more than {round(sh.MISSING_BP[0] * CV.MS_TO_KPH)} km/h under the set speed" in app["details"], app
    assert "about 10 km/h faster at lights" in cards[6] and "at worst by about 10" in app["description"], "the price is on both"
    # after a big raise the car meets slower traffic at the new set speed, so more than 10 faster: no number for that
    assert "slow cars sometimes more" in cards[6] and "slower traffic faster" in app["description"], cards
    assert "Be ready to brake" in cards[7] and "ready to brake" in " ".join(app["description"].split()), cards

  def test_close_follow_and_the_speed_hold_only_where_they_run(self):
    for key in ("close_follow", "speed_hold"):
      assert self.r["page"][key] is True, key
      assert self.r["other_car"][key] is False, key
      assert self.r["stock_long"][key] is False, key
      assert self.r["elesys_again"][key] is True, key

  def test_bar_1_reads_close_follow(self):
    assert self.r["page"]["value"] == "aggressive" and self.r["page"]["shown"] == "close follow"
    assert self.r["switch_off"]["shown"] == "aggressive", "the switch is the master"
    assert self.r["switch_on"]["shown"] == "close follow"
    for case in ("other_car", "stock_long", "stock_acc"):
      assert self.r[case]["shown"] == "aggressive", case
    assert self.r["elesys_again"]["shown"] == "close follow"

  def test_a_pick_leaves_the_one_bar_mode_first(self):
    t = self.r["tap"]
    assert t["same_handle"], "the clear and the personality go through one Params handle"
    assert t["log"] == [["put_bool", "CloseFollowOneBar", False], ["put", "LongitudinalPersonality", 1]], t["log"]
    assert t["value"] == "standard" and t["shown"] == "standard"
    assert self.r["tap_again"]["log"] == [["put", "LongitudinalPersonality", 2]], "nothing to clear: the pick alone"
    b = self.r["back_to_aggressive"]
    assert b["disk"] == [0, False] and b["shown"] == "aggressive", "a pick never enters the 1-bar mode"

  def test_the_description_is_true_on_this_car(self):
    d = self.r["description"]
    assert d["elesys"][0] == d["other"][0] == "driving personality", d
    here, other = d["elesys"][1], d["other"][1]
    assert "Relaxed keeps a longer gap than Standard" in here and "aggressive gives the most gas to hold it and relaxed the least" in here, here
    assert "same distance as Standard" not in here and "firmer gas and braking" not in here, here
    # upstream's words, and no CarParams yet is upstream's too: if they change, read personality_text.py's again
    assert "Aggressive follows closer, with firmer gas and braking." in other, other
    assert "Relaxed follows at the same distance as Standard, with gentler acceleration." in other, other
    assert d["none"] == d["other"]

  def test_the_description_follows_what_the_planner_does(self):
    from openpilot.cereal import log
    from openpilot.selfdrive.controls.lib.longitudinal_planner import elesys_accel_boost_off
    from openpilot.sunnypilot.selfdrive.controls.lib.follow_time import elesys_follow_time, get_t_follow
    P = log.LongitudinalPersonality
    assert elesys_follow_time(_cp()) and elesys_accel_boost_off(_cp()), "the default: a longer relaxed gap, no boost"
    assert get_t_follow(P.relaxed, True) > get_t_follow(P.standard, True) > get_t_follow(P.aggressive, True)
    from openpilot.sunnypilot.selfdrive.controls.lib.speed_hold import HOLD_ACCEL
    assert HOLD_ACCEL[P.relaxed] < HOLD_ACCEL[P.standard] < HOLD_ACCEL[P.aggressive]

  def test_onroad_follows_selfdrived(self):
    assert self.r["onroad_one_bar"]["shown"] == "close follow"
    assert self.r["onroad_two_bars"]["shown"] == "aggressive"
    assert self.r["onroad_disk_ignored"]["shown"] == "aggressive", "onroad the dash's mode, not the disk's"


if __name__ == "__main__":
  unittest.main()
