import time

from openpilot.cereal import log
from opendbc.car.honda.values import HONDA_ELESYS  # FORK(CLOSE-FOLLOW)

from openpilot.system.ui.widgets.scroller import NavScroller
from openpilot.selfdrive.ui.mici.widgets.button import BigParamControl, BigMultiParamToggle
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.selfdrive.ui.layouts.settings.common import restart_needed_callback
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.mici.layouts.settings.initial_cruise_speed import InitialCruiseSpeedButton
# FORK(CLOSE-FOLLOW): sync1207 D10, the 1-bar mode on this page - the rule and the name distance_bars.py gives it
from openpilot.sunnypilot.selfdrive.controls.lib.close_follow_gate import close_follow_applies, read_switch
from openpilot.selfdrive.ui.mici.widgets.dialog import SettingDescriptionDialog  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.selfdrive.ui.sunnypilot.personality_text import elesys_personality_description  # FORK(HONDA_ACCORD_9G_AU)
from openpilot.sunnypilot.selfdrive.controls.lib.distance_bars import AGGRESSIVE, ONE_BAR_NAME, PERSONALITY_PARAM, read_one_bar_param

PERSONALITY_TO_INT = log.LongitudinalPersonality.schema.enumerants
# FORK(CLOSE-FOLLOW): params are files - offroad, the 1-bar mode is re-read on a tick, not every frame
ONE_BAR_REFRESH_S = 1.0


def close_follow_one_bar(params, CP, CP_SP) -> bool:
  """FORK(CLOSE-FOLLOW): sync1207 D10. The 1-bar mode in effect as selfdrived decides it (DistanceBars.one_bar(),
  distance_bars.py), read from params for the offroad page, where selfdrived does not run: the car where close follow
  runs, its switch on, CloseFollowOneBar set and the personality aggressive. Never raises: anything unreadable is off."""
  try:
    return (CP is not None and close_follow_applies(CP, CP_SP) and read_switch(params) and read_one_bar_param(params)
            and int(params.get(PERSONALITY_PARAM, return_default=True)) == AGGRESSIVE)
  except Exception:
    return False


def personality_shown(value: str, one_bar: bool) -> str:
  """FORK(CLOSE-FOLLOW): sync1207 D10. The personality as the page names it: bar 1 - aggressive with the 1-bar mode in
  effect - is "close follow", as the dash shows it (one bar) and the driving-personality popup names it; anything else
  is the option itself, as upstream."""
  return ONE_BAR_NAME if one_bar and value == "aggressive" else value


class DrivingLayoutMici(NavScroller):
  def __init__(self):
    super().__init__()

    # FORK(CLOSE-FOLLOW): a personality picked here leaves the four dash bars' 1-bar mode (distance_bars.py)
    self._personality_toggle = BigMultiParamToggle("driving personality", "LongitudinalPersonality", ["aggressive", "standard", "relaxed"],
                                                   description="Standard is recommended.\n" +
                                                               "Aggressive follows closer, with firmer gas and braking.\n" +
                                                               "Relaxed follows at the same distance as Standard, with gentler acceleration.\n" +
                                                               "Use the steering wheel distance button on supported cars.",
                                                   select_callback=self._on_personality)
    # FORK(HONDA_ACCORD_9G_AU): the Elesys Accord's own description (personality_text.py), picked when it is opened
    self._upstream_personality_description = self._personality_toggle._long_press_callback
    self._personality_toggle.set_long_press_callback(self._show_personality_description)
    # FORK(CLOSE-FOLLOW): close follow in queues (close_follow.py), the master: on, the steering wheel's distance button
    # steps 4 -> 3 -> 2 -> 1 bar and at 1 bar it follows closer below ~20 km/h; off, the button steps 4 -> 3 -> 2 and
    # close follow only logs what it would do (push14, distance_bars.py). The Elesys Accord with openpilot longitudinal
    # only (_update_toggles). Also in sunnylink Vehicle > Honda. Read within a fraction of a second (selfdrived every
    # 0.1 s, plannerd on the plan the 1-bar mode comes on), so it may change while driving.
    self._close_follow_toggle = BigParamControl("close follow at 1 bar", "CloseFollow")
    # FORK(HONDA_ACCORD_9G_AU): keep the set speed on a free road (speed_hold.py), on by default. The Elesys Accord with
    # openpilot longitudinal only, also in sunnylink Vehicle > Honda. plannerd re-reads it every 3 s, so it may change
    # while driving.
    self._speed_hold_toggle = BigParamControl("hold set speed", "ElesysSpeedHold",
                                              description="Gives more gas when the car is under the set speed.\n" +
                                                          "Raise the set speed and the car drives up to it by itself.\n" +
                                                          "It does the same when it takes over a higher limit by itself.\n" +
                                                          "Starts at 38 km/h, full from 45. Never past the set speed.\n" +
                                                          "Lets go before openpilot brakes, so braking starts as usual.\n" +
                                                          "Closes up to about 2 s behind a car, or 3 s at 50 km/h and less.\n" +
                                                          "Up to about 10 km/h faster at lights, at slow cars sometimes more.\n" +
                                                          "Be ready to brake, most of all after a big raise of the set speed.")
    self._one_bar = False        # FORK(CLOSE-FOLLOW): sync1207 D10, the 1-bar mode in effect as last seen
    self._one_bar_next = 0.0     # FORK(CLOSE-FOLLOW): when the offroad page next reads it from params
    self._initial_cruise_speed = InitialCruiseSpeedButton()
    self._initial_cruise_speed.set_visible(lambda: ui_state.CP is not None and ui_state.has_longitudinal_control and not ui_state.CP.pcmCruise)
    ldw_toggle = BigParamControl("lane departure warnings", "IsLdwEnabled",
                                 description="Warn when you drift across a detected lane line.\n" +
                                             "Only above 31 mph (50 km/h), with no turn signal.")
    always_on_dm_toggle = BigParamControl("always-on driver monitor", "AlwaysOnDM", description="Monitor the driver even when sunnypilot is not engaged.")
    # FORK(HUD): every radar track as a dot on the road view, a diagnostic, off by default (radar_dots.py); also in
    # sunnylink Visuals > HUD. The road view re-reads it within a second, so it may change while driving.
    radar_dots_toggle = BigParamControl("radar dots", "HudRadarDots")
    # FORK(HUD): upstream's car and distance bars in the black side panel, hidden unless on (mici long_indicator.py)
    distance_bars_toggle = BigParamControl("car and distance bars", "HudDistanceBars",
                                           description="Show the car ahead and your following distance in the black panel, left of the road.\n" +
                                                       "Off by default: the dash shows the same.")
    enable_openpilot = BigParamControl("enable sunnypilot", "OpenpilotEnabledToggle", toggle_callback=restart_needed_callback,
                                       description="Enable to use sunnypilot driver assistance.\n" +
                                                   "Disable to use your car's stock driver assistance.")


    self._scroller.add_widgets([
      self._personality_toggle,
      self._close_follow_toggle,  # FORK(CLOSE-FOLLOW)
      self._speed_hold_toggle,  # FORK(HONDA_ACCORD_9G_AU)
      self._initial_cruise_speed,
      always_on_dm_toggle,
      ldw_toggle,
      radar_dots_toggle,  # FORK(HUD)
      distance_bars_toggle,  # FORK(HUD)
      enable_openpilot,
    ])

    # Toggle lists
    self._refresh_toggles = (
      ("CloseFollow", self._close_follow_toggle),  # FORK(CLOSE-FOLLOW)
      ("ElesysSpeedHold", self._speed_hold_toggle),  # FORK(HONDA_ACCORD_9G_AU)
      ("IsLdwEnabled", ldw_toggle),
      ("AlwaysOnDM", always_on_dm_toggle),
      ("HudRadarDots", radar_dots_toggle),  # FORK(HUD)
      ("HudDistanceBars", distance_bars_toggle),  # FORK(HUD)
      ("OpenpilotEnabledToggle", enable_openpilot),
    )

    enable_openpilot.set_enabled(lambda: not ui_state.engaged)
    always_on_dm_toggle.set_enabled(not ui_state.params.get_bool("AlwaysOnDMLock"))

    if ui_state.params.get_bool("ShowDebugInfo"):
      gui_app.set_show_touches(True)
      gui_app.set_show_fps(True)

    ui_state.add_engaged_transition_callback(self._update_toggles)

  def _update_state(self):
    super()._update_state()

    if ui_state.sm.updated["selfdriveState"]:
      personality = PERSONALITY_TO_INT[ui_state.sm["selfdriveState"].personality]
      if personality != ui_state.personality and ui_state.started:
        self._personality_toggle.set_value(self._personality_toggle._options[personality])
      ui_state.personality = personality

    self._update_one_bar()  # FORK(CLOSE-FOLLOW)

  def _update_one_bar(self, read_now: bool = False):
    """FORK(CLOSE-FOLLOW): sync1207 D10. Onroad, the 1-bar mode as selfdrived publishes it (selfdriveStateSP
    .closeFollowOneBar, what the dash shows); offroad, where selfdrived does not run, close_follow_one_bar() on a tick.
    Then the personality's sub-label: "close follow" for bar 1, the option otherwise. Every frame, because the toggle's
    own set_value() (a tap, the onroad sync above) puts the option back."""
    if ui_state.started:
      if ui_state.sm.updated["selfdriveStateSP"]:
        self._one_bar = bool(ui_state.sm["selfdriveStateSP"].closeFollowOneBar)
    elif read_now or time.monotonic() >= self._one_bar_next:
      self._one_bar_next = time.monotonic() + ONE_BAR_REFRESH_S
      self._one_bar = close_follow_one_bar(ui_state.params, ui_state.CP, ui_state.CP_SP)
    shown = personality_shown(self._personality_toggle.value, self._one_bar)
    if self._personality_toggle._sub_label.text != shown:
      self._personality_toggle._sub_label.set_text(shown)

  def show_event(self):
    super().show_event()
    self._update_toggles()

  def _update_toggles(self):
    ui_state.update_params()
    self._initial_cruise_speed.refresh()

    if ui_state.CP is not None:
      self._personality_toggle.set_visible(ui_state.has_longitudinal_control)

    # FORK(CLOSE-FOLLOW): only where close follow and the speed hold run - the Elesys Accord with openpilot longitudinal
    # (not stock ACC)
    elesys_long = ui_state.CP is not None and ui_state.CP.carFingerprint in HONDA_ELESYS and ui_state.has_longitudinal_control
    self._close_follow_toggle.set_visible(elesys_long)
    self._speed_hold_toggle.set_visible(elesys_long)

    # Refresh toggles from params to mirror external changes
    for key, item in self._refresh_toggles:
      item.set_checked(ui_state.params.get_bool(key))

    self._update_one_bar(read_now=True)  # FORK(CLOSE-FOLLOW)

  def _show_personality_description(self):  # FORK(HONDA_ACCORD_9G_AU)
    text = elesys_personality_description(ui_state.CP)
    if text is None:
      if self._upstream_personality_description is not None:
        self._upstream_personality_description()
    else:
      gui_app.push_widget(SettingDescriptionDialog("driving personality", tr(text)))

  def _on_personality(self, value: str):
    # FORK(CLOSE-FOLLOW): a tap here picks one of the three personalities, so it leaves the 1-bar mode (a settings change;
    # sunnylink's app and a backup restore do the same through personality_picked(); distance_bars.py). Written only when
    # it is set, on the toggle's own Params handle: queued there before the toggle's write of the personality, so it lands
    # first (each handle has its own queue). selfdrived leaves the mode too if the personality lands alone.
    if ui_state.params.get_bool("CloseFollowOneBar"):
      self._personality_toggle._params.put_bool("CloseFollowOneBar", False)
    self._one_bar = False  # sync1207 D10: the label shows the option picked, not "close follow"
