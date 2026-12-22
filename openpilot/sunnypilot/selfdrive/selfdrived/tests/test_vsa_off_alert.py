"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(HONDA_ACCORD_9G_AU) push20: the driver's confirmed VSA OFF switch, said calmly (vsa_off_alert.py).

What it must do, through selfdrived's own state machine, the real MADS, the AlertManager and the real event tables:
  * upstream's semantics stay: openpilot soft-disables over 3 s and refuses entry while VSA is off, and comes back if
    VSA is switched on inside the 3 s;
  * the presentation changes: never "TAKE CONTROL IMMEDIATELY", never warningSoft or either warningImmediate (System,
    User), never a visual (so the CarController's 0x500 STEERING_REQUIRED, and the EPS-LKAS board's lamp and chime, stay off); one prompt per
    switch episode, a disengage chime when openpilot's soft disable runs out, a silent "VSA Off" banner while it lasts;
  * MADS pauses instead of disabling and resumes by itself when VSA is on - with only MADS engaged (route 191), and when
    openpilot's soft disable over the switch ends; an LKAS press while VSA is off turns a paused MADS off, and arms a
    disabled one (paused) with one refuse and the calm text;
  * without carStateSP.vsaOffSwitch (an unconfirmed ESP_DISABLED) every frame is push19's, alert for alert;
  * a fault during an episode (the flag drops with ESP_DISABLED still set) gives push19's end state: a paused MADS is
    disabled with push19's alarm and never resumes, openpilot's soft disable carries on as push19's, the calm texts go;
  * carStateSP a frame ahead of carState at the episode's end is not taken for a fault (at most 0.5 s);
  * one prompt: the AlertManager does not bring the prompt (or a press's refuse) back after an LKAS press's alert, and
    a second episode gets its own; no announcement while openpilot is engaged;
  * unified engagement mode: a refused SET while VSA is off does not arm MADS.
"""
import re
from pathlib import Path
from types import SimpleNamespace

from openpilot.cereal import log, custom
from opendbc.car import structs
from opendbc.car.honda.carcontroller import process_hud_alert
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.selfdrived.alertmanager import AlertManager
from openpilot.selfdrive.selfdrived.events import Events
from openpilot.selfdrive.selfdrived.state import StateMachine
from openpilot.sunnypilot.mads.helpers import MadsSteeringModeOnBrake
from openpilot.sunnypilot.mads.mads import ModularAssistiveDrivingSystem
from openpilot.sunnypilot.mads.state import GEARS_ALLOW_PAUSED_SILENT
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP, EVENTS_SP, ET, Alert, VisualAlert, Priority, \
  AlertStatus
from openpilot.sunnypilot.selfdrive.selfdrived.vsa_off_alert import VsaOffAlert, REPLACES, ANNOUNCE_FRAMES, \
  AHEAD_HOLD_FRAMES, ONE_SHOT, sp_ahead

EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName
State = log.SelfdriveState.OpenpilotState
MadsState = custom.ModularAssistiveDrivingSystem.ModularAssistiveDrivingSystemState
SafetyModel = structs.CarParams.SafetyModel
ButtonType = structs.CarState.ButtonEvent.Type
# upstream's sound names (#39337): ordinal 5 is warningImmediateSystem, and the driver's own is warningImmediateUser.
# The sunnypilot events.py's AudibleAlert (car.capnp) still calls ordinal 5 warningImmediate; the values are the same.
AudibleAlert = log.SelfdriveState.AudibleAlert

ROOT = Path(__file__).parents[4]   # openpilot/
REPO = Path(__file__).parents[5]
SELFDRIVED = ROOT / "selfdrive/selfdrived/selfdrived.py"
CUSTOM_CAPNP = ROOT / "cereal/custom.capnp"
STRUCTS = REPO / "opendbc_repo/opendbc/car/structs.py"
ALERT_RENDERER = ROOT / "selfdrive/ui/mici/onroad/alert_renderer.py"
FONTS = ROOT / "selfdrive/assets/fonts"

OURS = (EventNameSP.vsaOffSwitch, EventNameSP.silentVsaOff, EventNameSP.vsaOffAnnounce, EventNameSP.vsaOffDisengaged)
HARSH_SOUNDS = (AudibleAlert.warningSoft, AudibleAlert.warningImmediateSystem, AudibleAlert.warningImmediateUser)
NO_GW = SimpleNamespace(present=False, grantValid=False, granted=False, grantSeq=0, grantReason=0)
FAULT_ALERT = ("TAKE CONTROL IMMEDIATELY", "Electronic Stability Control Disabled", AudibleAlert.warningImmediateSystem,
               VisualAlert.steerRequired)
# collection imports every test module before any test runs, so this is the table as shipped. test_mads_state_machine's
# make_event() overwrites EVENTS_SP[0] (lkasEnable) and never puts it back; test_runner.py reuses its worker processes,
# so a Drive built after it in the same worker saw a broken lkasEnable (push20 suite: an order-dependent failure)
PRISTINE_EVENTS_SP = dict(EVENTS_SP)


def car_state(lkas=False):
  cs = structs.CarState()
  cs.vEgo = 5.0
  cs.cruiseState.available = True
  cs.buttonEvents = [structs.CarState.ButtonEvent(type=ButtonType.lkas, pressed=True)] if lkas else []
  return cs


class Drive:
  """selfdrived's per-frame path for this: car events -> the helper -> selfdrived's state machine -> MADS -> alerts ->
  helper.adjust_alerts -> AlertManager. helper=None is push19 (no helper at all)."""

  def __init__(self, mocker, op=False, mads=False, mads_toggle=True, helper=True, uem=False):
    EVENTS_SP.update(PRISTINE_EVENTS_SP)
    sd = mocker.MagicMock()
    sd.CP = structs.CarParams()
    sd.CP.brand = "honda"
    sd.CP_SP = structs.CarParamsSP()
    values = {"Mads": mads_toggle, "MadsSteeringMode": MadsSteeringModeOnBrake.PAUSE, "MadsUnifiedEngagementMode": uem}
    sd.params = mocker.MagicMock()
    sd.params.get_bool = mocker.MagicMock(side_effect=lambda k, *a, **kw: bool(values.get(k, False)))
    sd.params.get = mocker.MagicMock(side_effect=lambda k, *a, **kw: values.get(k))
    sd.events = Events()
    sd.events_sp = EventsSP()
    sd.state_machine = StateMachine()
    sd.enabled = sd.active = op
    sd.enabled_prev = op
    sd.initialized = True
    sd.CS_prev = car_state()
    ps = mocker.MagicMock()
    ps.controlsAllowedLateral = True
    ps.safetyModel = SafetyModel.hondaNidec
    sd.sm = {'pandaStates': [ps], 'carStateSP': SimpleNamespace(linbusGateway=NO_GW, vsaOffSwitch=False)}
    if op:
      sd.state_machine.state = State.enabled
    self.mads = ModularAssistiveDrivingSystem(sd)
    self.mads.enabled_toggle = mads_toggle
    self.mads.steering_mode_on_brake = MadsSteeringModeOnBrake.PAUSE
    self.mads.unified_engagement_mode = uem
    if mads:
      self.mads.state_machine.state = MadsState.enabled
      self.mads.enabled = self.mads.active = True
    self.sd = sd
    self.ssm = sd.state_machine
    self.helper = VsaOffAlert() if helper else None
    self.am = AlertManager()
    self.frame = 0
    self.rows: list[tuple] = []   # (text1, text2, sound, visual, alert type, openpilot state, MADS state)
    self.out: list[list] = []     # the helper's EventNameSP per frame

  def step(self, esp=False, switch=False, lkas=False, set_btn=False, n=1, extra=(), ahead=False):
    for _ in range(n):
      sd = self.sd
      sd.events.clear()
      sd.events_sp.clear()
      if esp:
        sd.events.add(EventName.espDisabled)   # car_events.py, from carState.espDisabled
      for e in extra:
        sd.events.add(e)
      if set_btn:
        sd.events.add(EventName.buttonEnable)
      cs_sp = SimpleNamespace(linbusGateway=NO_GW, vsaOffSwitch=switch)
      sd.sm['carStateSP'] = cs_sp
      out = []
      if self.helper is not None:
        out = self.helper.update(sd.events, cs_sp, self.ssm.state, self.ssm.soft_disable_timer, sd.enabled,
                                 self.mads.enabled, sp_ahead=ahead)
        for e in out:
          sd.events_sp.add(e)
      self.out.append(out)
      sd.enabled, sd.active = self.ssm.update(sd.events)
      cs = car_state(lkas)
      self.mads.update(cs)
      sd.CS_prev = cs
      clear = set()
      if ET.WARNING not in self.ssm.current_alert_types:
        clear.add(ET.WARNING)
      if sd.enabled:
        clear.add(ET.NO_ENTRY)
      args = [sd.CP, cs, {}, True, self.ssm.soft_disable_timer, None]
      alerts = sd.events.create_alerts(self.ssm.current_alert_types, args)
      alerts_sp = sd.events_sp.create_alerts(self.ssm.current_alert_types, args)
      if self.helper is not None:
        alerts, alerts_sp = self.helper.adjust_alerts(alerts, alerts_sp, self.am, self.frame)
      self.am.add_many(self.frame, alerts + alerts_sp)
      self.am.process_alerts(self.frame, clear)
      a = self.am.current_alert
      self.rows.append((a.alert_text_1, a.alert_text_2, a.audible_alert, a.visual_alert, a.alert_type, self.ssm.state,
                        self.mads.state_machine.state))
      self.frame += 1
    return self.rows[-1]

  def sounds(self, a=0, b=None) -> list:
    out, prev = [], AudibleAlert.none
    for r in self.rows[a:b]:
      if r[2] != prev and r[2] != AudibleAlert.none:
        out.append(r[2])
      prev = r[2]
    return out

  def assert_calm(self, tc, a=0, b=None):
    for i, r in enumerate(self.rows[a:b], a):
      tc.assertNotIn("TAKE CONTROL", r[0], i)
      tc.assertNotIn(r[2], HARSH_SOUNDS, i)
      tc.assertEqual(r[3], VisualAlert.none, f"frame {i}: {r}")
      tc.assertEqual(process_hud_alert(r[3]), (False, False), "0x500 STEERING_REQUIRED and FCW stay 0")
      tc.assertFalse(r[4].startswith("espDisabled/"), f"frame {i}: {r[4]}")


class TestRoute191MadsOnly(OpenpilotTestCase):
  """Route 191: openpilot off (the brake had disengaged it), MADS on, VSA OFF pressed at a red light."""

  def test_mads_pauses_calmly_and_resumes_by_itself(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=2500)   # route 191: 24.7 s off
    d.step(n=300)
    self.assertEqual({r[6] for r in d.rows[100:2600]}, {MadsState.paused}, "paused from the edge frame, never disabled")
    self.assertEqual({r[5] for r in d.rows}, {State.disabled})
    self.assertEqual(d.rows[2605][6], MadsState.enabled, "resumed by itself once VSA is on")
    d.assert_calm(self)
    self.assertEqual(d.sounds(), [AudibleAlert.prompt], "one prompt for the whole episode, no sound at the resume")
    self.assertEqual(d.rows[200][:2], ("VSA Off", "Lane keeping paused until VSA is on"))
    self.assertTrue(all(r[:2] == ("VSA Off", "Turn VSA back on to use openpilot") for r in d.rows[500:2600]), "the banner")
    self.assertTrue(all(r[2] == AudibleAlert.none for r in d.rows[500:2600]), "silent")
    self.assertFalse(any(r[0] == "VSA Off" for r in d.rows[2610:]), "gone once VSA is on")

  def test_push19_without_the_flag_frame_for_frame(self, mocker):
    # unconfirmed ESP_DISABLED (no button seen, or a VSA fault): the helper changes nothing, and that is route 191's
    # push18/19 behaviour - TAKE CONTROL IMMEDIATELY with warningSoft and steerRequired, then MADS disabled
    runs = []
    for helper in (False, True):
      d = Drive(mocker, mads=True, helper=helper)
      d.step(n=100)
      d.step(esp=True, switch=False, n=800)
      d.step(n=200)
      runs.append(d.rows)
    self.assertEqual(runs[0], runs[1])
    rows = runs[1]
    self.assertEqual(rows[150][:2], ("TAKE CONTROL IMMEDIATELY", "Electronic Stability Control Disabled"))
    self.assertEqual((rows[150][2], rows[150][3]), (AudibleAlert.warningSoft, VisualAlert.steerRequired))
    self.assertEqual(rows[-1][6], MadsState.disabled)

  def test_lkas_while_vsa_is_off(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=500)
    self.assertEqual(d.step(esp=True, switch=True, lkas=True)[6], MadsState.disabled, "a press turns a paused MADS off")
    d.step(esp=True, switch=True, n=300)
    a = len(d.rows)
    r = d.step(esp=True, switch=True, lkas=True)
    self.assertEqual(r[6], MadsState.paused, "a press arms a disabled MADS, paused")
    d.step(esp=True, switch=True, n=50)
    self.assertIn(("openpilot Unavailable", "VSA Off: Turn VSA On to Engage", AudibleAlert.refuse),
                  {x[:3] for x in d.rows[a:]})
    self.assertEqual(d.sounds(a), [AudibleAlert.refuse], "one refuse, for the press")
    d.step(esp=True, switch=True, n=500)
    self.assertEqual(d.rows[-1][6], MadsState.paused, "and it stays paused - no silent resume against NO_ENTRY")
    d.step(n=10)
    self.assertEqual(d.rows[-1][6], MadsState.enabled, "until VSA is on")
    d.assert_calm(self)


class TestOpenpilotEngaged(OpenpilotTestCase):
  def test_soft_disable_calmly_then_one_disengage_chime(self, mocker):
    for mads in (False, True):
      d = Drive(mocker, op=True, mads=mads, mads_toggle=mads)
      d.step(n=100)
      d.step(esp=True, switch=True, n=1000)
      states = [r[5] for r in d.rows]
      self.assertEqual(states[100], State.softDisabling)
      off = states.index(State.disabled)
      self.assertAlmostEqual(off - 100, 300, delta=2, msg="upstream's 3 s soft disable, unchanged")
      self.assertTrue(all(r[:2] == ("openpilot will disengage", "VSA switched off") for r in d.rows[100:off]))
      self.assertEqual(d.sounds(), [AudibleAlert.prompt, AudibleAlert.disengage], f"mads {mads}")
      self.assertIn(("VSA Off", "openpilot disengaged", AudibleAlert.disengage), {r[:3] for r in d.rows[off:off + 100]})
      self.assertEqual(d.rows[-1][:2], ("VSA Off", "Turn VSA back on to use openpilot"))
      d.assert_calm(self)
      if mads:
        self.assertEqual(d.rows[off - 1][6], MadsState.softDisabling, "MADS follows openpilot's soft disable")
        self.assertEqual({r[6] for r in d.rows[off:]}, {MadsState.paused}, "and lands paused, not disabled")
        d.step(n=5)
        self.assertEqual(d.rows[-1][6], MadsState.enabled, "MADS resumes when VSA is on")
        self.assertEqual(d.rows[-1][5], State.disabled, "openpilot needs SET/RES, as always")

  def test_vsa_back_on_inside_the_3_s(self, mocker):
    d = Drive(mocker, op=True, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=150)
    d.step(n=200)
    self.assertEqual((d.rows[-1][5], d.rows[-1][6]), (State.enabled, MadsState.enabled))
    self.assertEqual(d.sounds(), [AudibleAlert.prompt], "no disengage chime")
    self.assertFalse(any(r[0] == "openpilot will disengage" for r in d.rows[275:]), "not left on screen")
    d.assert_calm(self)

  def test_push19_without_the_flag(self, mocker):
    runs = []
    for helper in (False, True):
      d = Drive(mocker, op=True, mads=True, helper=helper)
      d.step(n=100)
      d.step(esp=True, switch=False, n=600)
      runs.append(d.rows)
    self.assertEqual(runs[0], runs[1])
    texts = {r[:4] for r in runs[1]}
    self.assertIn(("TAKE CONTROL IMMEDIATELY", "Electronic Stability Control Disabled", AudibleAlert.warningImmediateSystem,
                   VisualAlert.steerRequired), texts, "upstream's last half second")
    self.assertEqual(runs[1][-1][6], MadsState.disabled)


class TestNoEntry(OpenpilotTestCase):
  def test_set_is_refused_with_the_calm_text(self, mocker):
    d = Drive(mocker)
    d.step(n=100)
    d.step(esp=True, switch=True, n=100)
    a = len(d.rows)
    d.step(esp=True, switch=True, set_btn=True)
    d.step(esp=True, switch=True, n=50)
    self.assertEqual({r[5] for r in d.rows}, {State.disabled}, "refused, as upstream")
    self.assertEqual(d.rows[a + 5][:3], ("openpilot Unavailable", "VSA Off: Turn VSA On to Engage", AudibleAlert.refuse))
    self.assertEqual(d.sounds(a), [AudibleAlert.refuse])
    d.assert_calm(self)

  def test_nothing_engaged_is_silent(self, mocker):
    d = Drive(mocker)
    d.step(n=100)
    d.step(esp=True, switch=True, n=500)
    self.assertEqual(d.sounds(), [])
    self.assertEqual(d.rows[-1][:2], ("VSA Off", "Turn VSA back on to use openpilot"))


class TestEdges(OpenpilotTestCase):
  def test_a_flag_one_frame_late_leaves_no_harsh_alert_behind(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=False)   # espDisabled a frame before carStateSP's flag
    self.assertEqual(d.rows[-1][0], "TAKE CONTROL IMMEDIATELY")
    d.step(esp=True, switch=True, n=400)
    d.assert_calm(self, 101)
    self.assertEqual(d.rows[-1][6], MadsState.paused)

  def test_a_fault_drops_the_flag_and_push19_takes_over(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=300)
    a = len(d.rows)
    d.step(esp=True, switch=False, n=300)   # vsa_switch.py: a fault indication -> unconfirmed for the drive
    self.assertTrue(any(r[1] == "Electronic Stability Control Disabled" for r in d.rows[a:]), "upstream's text again")
    self.assertEqual(d.rows[-1][6], MadsState.disabled, "push19's end state, not paused")
    self.assertEqual(d.helper.update(d.sd.events, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, False), [],
                     "nothing more once MADS is off")

  def test_the_helper_alone(self):
    h = VsaOffAlert()
    ev = Events()
    ev.add(EventName.espDisabled)
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, False), [])
    self.assertEqual(h.update(ev, SimpleNamespace(), State.disabled, 0, False, False), [], "a struct without the field")
    self.assertEqual(h.update(ev, None, State.disabled, 0, False, False), [])
    self.assertEqual(h.update(Events(), SimpleNamespace(vsaOffSwitch=True), State.disabled, 0, False, False), [],
                     "the flag without upstream's espDisabled (CAN invalid: no car events) does nothing")
    out = h.update(ev, SimpleNamespace(vsaOffSwitch=True), State.disabled, 0, False, True)
    self.assertEqual(out, [EventNameSP.vsaOffSwitch, EventNameSP.silentVsaOff, EventNameSP.vsaOffAnnounce])
    for _ in range(ANNOUNCE_FRAMES + 5):
      out = h.update(ev, SimpleNamespace(vsaOffSwitch=True), State.disabled, 0, False, True)
    self.assertEqual(out, [EventNameSP.vsaOffSwitch, EventNameSP.silentVsaOff], "the announcement once per episode")
    alerts = [SimpleNamespace(alert_type=t) for t in REPLACES + ("doorOpen/noEntry",)]
    self.assertEqual([a.alert_type for a in h.adjust_alerts(alerts, [], AlertManager(), 0)[0]], ["doorOpen/noEntry"])
    # the flag gone with espDisabled still raised: a fault ending - vsaOffFault while MADS is on and openpilot off
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, True),
                     [EventNameSP.vsaOffFault])
    self.assertTrue(h.fault_end)
    self.assertEqual(h.adjust_alerts(alerts, [], AlertManager(), 0)[0], alerts, "unconfirmed: untouched")
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, True, True), [],
                     "not with openpilot engaged: its soft disable carries on")
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, False), [],
                     "not with MADS off")
    acc = Events()
    acc.add(EventName.espDisabled)
    acc.add(EventName.accFaulted)
    self.assertEqual(h.update(acc, SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, True), [],
                     "not beside another IMMEDIATE_DISABLE: accFaulted disables MADS with the VSA's own text")
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=True), State.disabled, 0, False, True),
                     [EventNameSP.vsaOffFault], "and no calm presentation again until ESP_DISABLED has cleared")
    self.assertEqual(h.update(Events(), SimpleNamespace(vsaOffSwitch=False), State.disabled, 0, False, True), [])
    self.assertFalse(h.fault_end)
    self.assertEqual(h.update(ev, SimpleNamespace(vsaOffSwitch=True), State.disabled, 0, False, True)[:2],
                     [EventNameSP.vsaOffSwitch, EventNameSP.silentVsaOff], "a new episode after a clear")

  def test_sp_ahead(self):
    class SM:
      logMonoTime = {'carStateSP': 2000}
    self.assertTrue(sp_ahead(SM(), 1000))
    self.assertFalse(sp_ahead(SM(), 2000))
    self.assertFalse(sp_ahead(SM(), 3000))
    self.assertFalse(sp_ahead({}, 1000), "never raises")
    self.assertFalse(sp_ahead(None, 1000))


class TestFaultDuringAnEpisode(OpenpilotTestCase):
  """push20 review F1: a fault indication during a confirmed episode left MADS paused, refusing silent resumes against
  espDisabled's NO_ENTRY, and resuming lateral by itself once VSA was on. push19's end state is MADS disabled."""

  def test_mads_only_ends_disabled_with_push19s_alarm_and_never_resumes(self, mocker):
    ends = {}
    for helper in (True, False):
      d = Drive(mocker, mads=True, helper=helper)
      d.step(n=100)
      d.step(esp=True, switch=True, n=300)
      a = len(d.rows)
      d.step(esp=True, switch=False, n=300)   # a guard bit: the flag drops, ESP_DISABLED still set
      d.step(n=100)                           # VSA back on
      ends[helper] = d.rows[-1][6]
      if not helper:
        continue
      self.assertEqual(d.out[a], [EventNameSP.vsaOffFault])
      self.assertEqual(d.rows[a][6], MadsState.disabled, "on the fault frame itself")
      self.assertEqual(d.rows[a][:4], FAULT_ALERT, "push19's words, sound and visual")
      self.assertEqual(d.rows[a][4], "vsaOffFault/immediateDisable")
      self.assertEqual(process_hud_alert(d.rows[a][3]), (False, True), "0x500 STEERING_REQUIRED, as push19")
      self.assertEqual({r[6] for r in d.rows[a:]}, {MadsState.disabled}, "and it never resumes, not even with VSA on")
      self.assertEqual(d.sounds(a), [AudibleAlert.warningImmediateSystem], "no refuse without a press")
      self.assertFalse(any(r[0] == "VSA Off" for r in d.rows[a:]), "the calm texts are gone")
      self.assertEqual(sum(EventNameSP.vsaOffFault in o for o in d.out), 1, "raised once")
    self.assertEqual(ends, {True: MadsState.disabled, False: MadsState.disabled}, "push19's end state")

  def test_a_held_fault_that_clears_leaves_mads_off(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=300)
    a = len(d.rows)
    d.step(esp=True, switch=False, n=300, extra=(EventName.carNotReady,))   # vsaStoredFault's carNotReady (NO_ENTRY)
    d.step(esp=True, switch=False, n=200)                                   # the fault clears, VSA still off
    d.step(n=100)                                                           # VSA on
    self.assertEqual({r[6] for r in d.rows[a:]}, {MadsState.disabled})

  def test_a_flag_of_two_frames(self, mocker):
    # 0x1EA b6.2 one batch after the edge: the flag is True for two frames only
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=2)
    d.step(esp=True, switch=False, n=600)
    d.step(n=100)
    self.assertEqual(d.rows[101][6], MadsState.paused)
    self.assertEqual(d.rows[102][6], MadsState.disabled)
    self.assertEqual({r[6] for r in d.rows[102:]}, {MadsState.disabled}, "no resume")
    self.assertEqual(d.rows[102][:4], FAULT_ALERT)

  def test_beside_accfaulted_its_own_disable(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=300)
    a = len(d.rows)
    d.step(esp=True, switch=False, n=50, extra=(EventName.accFaulted,))
    self.assertEqual(d.out[a], [], "accFaulted's IMMEDIATE_DISABLE does it (vsa_fault_alert.py names the VSA)")
    self.assertEqual(d.rows[a][6], MadsState.disabled)
    self.assertEqual(d.rows[a][4], "accFaulted/immediateDisable")

  def test_openpilot_soft_disabling_carries_on_as_push19(self, mocker):
    runs = {}
    for helper in (True, False):
      d = Drive(mocker, op=True, mads=True, helper=helper)
      d.step(n=100)
      d.step(esp=True, switch=True, n=100)
      d.step(esp=True, switch=False, n=500)
      d.step(n=100)
      runs[helper] = d
    d, p19 = runs[True], runs[False]
    off = [r[5] for r in d.rows].index(State.disabled)
    self.assertEqual(off, [r[5] for r in p19.rows].index(State.disabled), "upstream's 3 s, unchanged")
    self.assertTrue(all(r[0] == "TAKE CONTROL IMMEDIATELY" for r in d.rows[200:off]), "push19's alert from the fault on")
    self.assertEqual(d.rows[off - 1][2:4], (AudibleAlert.warningImmediateSystem, VisualAlert.steerRequired))
    self.assertFalse(any(EventNameSP.vsaOffFault in o or EventNameSP.vsaOffDisengaged in o for o in d.out))
    self.assertEqual({r[6] for r in d.rows[off:]}, {MadsState.disabled}, "MADS ends with it, as push19")
    self.assertEqual([r[5:] for r in d.rows[200:]], [r[5:] for r in p19.rows[200:]], "states frame for frame")


class TestCarStateSPAhead(OpenpilotTestCase):
  """push20 review F2: selfdrived reads carState oldest-first and carStateSP newest-first; behind by 3 frames at VSA ON it
  saw the flag gone beside espDisabled."""

  def test_vsa_on_while_ahead_is_calm(self, mocker):
    d = Drive(mocker, op=True, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=150)
    d.step(esp=True, switch=False, ahead=True, n=3)   # carStateSP already says VSA on, carState not yet
    d.step(n=50)
    d.assert_calm(self)
    self.assertEqual(d.sounds(), [AudibleAlert.prompt])
    self.assertEqual((d.rows[-1][5], d.rows[-1][6]), (State.enabled, MadsState.enabled))
    m = Drive(mocker, mads=True)
    m.step(n=100)
    m.step(esp=True, switch=True, n=500)
    m.step(esp=True, switch=False, ahead=True, n=3)
    m.step(n=10)
    m.assert_calm(self)
    self.assertEqual(m.sounds(), [AudibleAlert.prompt], "no refuse, no alarm")
    self.assertEqual(m.rows[-1][6], MadsState.enabled, "resumed")

  def test_a_fault_while_ahead_waits_half_a_second_at_most(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=300)
    a = len(d.rows)
    d.step(esp=True, switch=False, ahead=True, n=AHEAD_HOLD_FRAMES + 20)
    first = next(i for i, o in enumerate(d.out) if EventNameSP.vsaOffFault in o)
    self.assertEqual(first, a + AHEAD_HOLD_FRAMES)
    self.assertEqual(d.rows[-1][6], MadsState.disabled)
    # not ahead: at once
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=300)
    d.step(esp=True, switch=False)
    self.assertEqual(d.out[-1], [EventNameSP.vsaOffFault])


class TestOnePrompt(OpenpilotTestCase):
  def test_lkas_presses_do_not_bring_the_prompt_or_a_refuse_back(self, mocker):
    # route 191's real order: the prompt, then a press inside its 3 s (disengage), a press that arms it (refuse), a press
    # that turns it off (disengage). push20 as built played the prompt again after the first and the refuse again after
    # the last, as the AlertManager re-showed them
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=140)
    d.step(esp=True, switch=True, lkas=True)
    d.step(esp=True, switch=True, n=110)
    d.step(esp=True, switch=True, lkas=True)
    d.step(esp=True, switch=True, n=100)
    d.step(esp=True, switch=True, lkas=True)
    d.step(esp=True, switch=True, n=400)
    self.assertEqual(d.sounds(), [AudibleAlert.prompt, AudibleAlert.disengage, AudibleAlert.refuse, AudibleAlert.disengage])
    types = [r[4] for r in d.rows]
    for t in ("vsaOffAnnounce/permanent", "vsaOffSwitch/noEntry"):
      shown = [i for i, x in enumerate(types) if x == t]
      self.assertEqual(shown, list(range(shown[0], shown[-1] + 1)), f"{t} shown in one stretch")
    d.assert_calm(self)

  def test_a_second_episode_gets_its_own_prompt(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=500)
    d.step(n=300)
    d.step(esp=True, switch=True, n=500)
    d.step(n=100)
    self.assertEqual(d.sounds(), [AudibleAlert.prompt, AudibleAlert.prompt])
    self.assertEqual([i for i, o in enumerate(d.out) if EventNameSP.vsaOffAnnounce in o],
                     list(range(100, 100 + ANNOUNCE_FRAMES)) + list(range(900, 900 + ANNOUNCE_FRAMES)))
    self.assertEqual([r[6] for r in (d.rows[500], d.rows[850], d.rows[1300], d.rows[-1])],
                     [MadsState.paused, MadsState.enabled, MadsState.paused, MadsState.enabled])
    d.assert_calm(self)

  def test_no_announcement_while_openpilot_is_engaged(self, mocker):
    d = Drive(mocker, op=True, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=1000)
    self.assertFalse(any(EventNameSP.vsaOffAnnounce in o for o in d.out), "openpilot's soft disable carries the prompt")
    self.assertEqual(d.rows[100][4], "vsaOffSwitch/softDisable")
    self.assertEqual(d.sounds(), [AudibleAlert.prompt, AudibleAlert.disengage])

  def test_the_announcement_goes_when_vsa_is_back_on(self, mocker):
    d = Drive(mocker, mads=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=100)
    d.step(n=100)
    self.assertFalse(any(r[0] == "VSA Off" for r in d.rows[201:]), "not left up for the rest of its 3 s")
    self.assertEqual(d.rows[-1][6], MadsState.enabled)


class TestUnifiedEngagementMode(OpenpilotTestCase):
  def test_a_refused_set_does_not_arm_mads(self, mocker):
    # push20 review F4: with UEM (sunnypilot's default) SET while VSA was off armed MADS paused, and lateral came on by
    # itself when VSA was back on. Now it stays off, as with UEM off; an LKAS press still arms it (test_lkas_while_vsa_is_off)
    d = Drive(mocker, uem=True)
    d.step(n=100)
    d.step(esp=True, switch=True, n=100)
    a = len(d.rows)
    d.step(esp=True, switch=True, set_btn=True)
    d.step(esp=True, switch=True, n=100)
    d.step(n=100)
    self.assertEqual({r[6] for r in d.rows}, {MadsState.disabled})
    self.assertEqual({r[5] for r in d.rows}, {State.disabled})
    self.assertEqual(d.sounds(a), [AudibleAlert.refuse])

  def test_uem_otherwise_unchanged(self, mocker):
    d = Drive(mocker, uem=True)
    d.step(n=10)
    d.step(set_btn=True)
    self.assertEqual((d.rows[-1][5], d.rows[-1][6]), (State.enabled, MadsState.enabled))


class TestTables(OpenpilotTestCase):
  def test_the_alerts(self):
    for e in OURS:
      for et, a in EVENTS_SP[e].items():
        self.assertIsInstance(a, Alert, "static, so the comma 4's alert walk checks them")
        self.assertEqual(a.visual_alert, VisualAlert.none, f"{e}/{et}")
        self.assertNotIn(a.audible_alert, HARSH_SOUNDS)
        self.assertNotEqual(a.alert_status, AlertStatus.critical)
        self.assertNotIn("TAKE CONTROL", a.alert_text_1)
    self.assertEqual(set(EVENTS_SP[EventNameSP.vsaOffSwitch]), {ET.SOFT_DISABLE, ET.NO_ENTRY, ET.PERMANENT})
    for e in (EventNameSP.silentVsaOff, EventNameSP.vsaOffAnnounce, EventNameSP.vsaOffDisengaged):
      self.assertFalse(set(EVENTS_SP[e]) & {ET.SOFT_DISABLE, ET.IMMEDIATE_DISABLE, ET.USER_DISABLE, ET.NO_ENTRY,
                                            ET.ENABLE}, "nothing that moves a state machine")
    self.assertEqual(EVENTS_SP[EventNameSP.vsaOffSwitch][ET.PERMANENT].audible_alert, AudibleAlert.none)
    self.assertEqual(EVENTS_SP[EventNameSP.vsaOffSwitch][ET.PERMANENT].priority, Priority.LOWER)
    self.assertIn(EventNameSP.silentVsaOff, GEARS_ALLOW_PAUSED_SILENT)
    # the fault ending is push19's own alert: upstream's espDisabled ends its soft disable on it
    self.assertEqual(set(EVENTS_SP[EventNameSP.vsaOffFault]), {ET.IMMEDIATE_DISABLE})
    a = EVENTS_SP[EventNameSP.vsaOffFault][ET.IMMEDIATE_DISABLE]
    self.assertEqual((a.alert_text_1, a.alert_text_2, a.audible_alert, a.visual_alert), FAULT_ALERT)
    self.assertEqual((a.alert_status, a.priority), (AlertStatus.critical, Priority.HIGHEST))
    self.assertEqual(ONE_SHOT, ("vsaOffAnnounce/permanent", "vsaOffDisengaged/permanent", "vsaOffSwitch/noEntry"))

  def test_texts_fit_the_mici_alert_renderer(self):
    try:
      from PIL import ImageFont
      for name in ("Inter-Bold.ttf", "Inter-Regular.ttf"):
        ImageFont.truetype(str(FONTS / name), 32)
    except Exception as e:  # no Pillow, or the fonts are LFS pointers in this checkout
      self.skipTest(f"cannot load the UI fonts: {e}")
    src = ALERT_RENDERER.read_text(encoding="utf-8")
    # sync1207: the text rect is the camera view - the screen less upstream's 72 px side panel (#39317) - less ALERT_MARGIN
    # on both sides, and a one-line title steps its font down 2 px at a time, to ALERT_TITLE_MIN_FONT, to stay on one line.
    # Both labels wrap with their letter spacing (UnifiedLabel): the title's -0.02, the second line's +0.025.
    assert "ALERT_MARGIN = 20" in src and "text_width = self._rect.width - 2 * ALERT_MARGIN" in src
    assert "ALERT_TITLE_MIN_FONT = 64" in src and "ALERT_TITLE_LETTER_SPACING = -0.02" in src and "letter_spacing=0.025)" in src
    assert "SIDE_PANEL_WIDTH = 72" in (ALERT_RENDERER.parent / "__init__.py").read_text(encoding="utf-8")
    width = 536 - 72 - 2 * 20

    def lines(text, font, spacing):
      n, cur = 1, ""
      for w in text.split(" "):
        cand = f"{cur} {w}".strip()
        if font.getlength(cand) + spacing * (len(cand) - 1) <= width:
          cur = cand
        else:
          assert font.getlength(w) + spacing * (len(w) - 1) <= width, f"{w!r} alone is wider than the screen"
          n, cur = n + 1, w
      return n

    def title_size(t1: str) -> int:
      size = 82 if len(t1) <= 12 else 70 if len(t1) <= 16 else 54
      if "\n" not in t1 and " " in t1:   # measured as the renderer does, with the title's letter spacing
        while size > 64 and ImageFont.truetype(str(FONTS / "Inter-Bold.ttf"), size).getlength(t1) - 0.02 * size * (len(t1) - 1) > width:
          size -= 2
      return size

    for e in OURS:
      for et, a in EVENTS_SP[e].items():
        t1, t2 = (a.alert_text_2, a.alert_text_1) if et == ET.NO_ENTRY else (a.alert_text_1, a.alert_text_2)
        t1, t2 = t1.lower(), t2.lower()
        if not t1:
          continue
        size1 = title_size(t1)
        n1 = lines(t1, ImageFont.truetype(str(FONTS / "Inter-Bold.ttf"), size1), -0.02 * size1)
        assert n1 <= 2, f"{t1!r} wraps to {n1} lines"
        height = n1 * size1 * 0.86
        if t2:
          size2 = 32 if len(t2) > 24 else 36 if len(t2) > 18 else 40
          n2 = lines(t2, ImageFont.truetype(str(FONTS / "Inter-Regular.ttf"), size2), 0.025 * size2)
          assert n2 <= 2, f"{t2!r} wraps to {n2} lines"
          height += n2 * size2 * 0.86
        assert height <= 240 - 20, f"{t1!r}/{t2!r} is {height:.0f} px tall"


class TestCereal(OpenpilotTestCase):
  def test_capnp_and_the_dataclass(self):
    src = CUSTOM_CAPNP.read_text()
    block = src[src.index("struct CarStateSP "):]
    block = block[:block.index("\n  struct LinbusGateway")]
    self.assertRegex(block, r"\n  vsaOffSwitch @7 :Bool;")
    self.assertIn("  vsaOffSwitch: bool = auto_field()", STRUCTS.read_text())
    enum = custom.OnroadEventSP.EventName.schema.enumerants
    self.assertEqual([enum[n] for n in ("vsaOffSwitch", "silentVsaOff", "vsaOffAnnounce", "vsaOffDisengaged",
                                        "vsaOffFault")], [42, 43, 44, 45, 46])

  def test_round_trip(self):
    from openpilot.selfdrive.car.helpers import convert_to_capnp
    for v in (True, False):
      c = structs.CarStateSP()
      c.vsaOffSwitch = v
      self.assertEqual(convert_to_capnp(c).as_reader().vsaOffSwitch, v)
    self.assertFalse(custom.CarStateSP.new_message().vsaOffSwitch, "old logs read False")


class TestSelfdrivedWiring(OpenpilotTestCase):
  def test_wired_after_the_car_events_and_before_the_alertmanager(self):
    src = SELFDRIVED.read_text(encoding="utf-8")
    self.assertIn("self.vsa_off_alert = VsaOffAlert()", src)
    call = re.search(r"self\.vsa_off_alert\.update\(self\.events, self\.sm\['carStateSP'\], self\.state_machine\.state,\s*" +
                     r"self\.state_machine\.soft_disable_timer, self\.enabled, self\.mads\.enabled,\s*" +
                     r"sp_ahead=vsa_off_sp_ahead\(self\.sm, self\.car_state_mono_time\)\)", src)
    self.assertTrue(call)
    # the carState's logMonoTime is taken where it is received
    sample = src[src.index("def data_sample("):src.index("def update_alerts(")]
    self.assertIn("_car_state = messaging.recv_one(self.car_state_sock)", sample)
    self.assertIn("self.car_state_mono_time = _car_state.logMonoTime", sample)
    self.assertIn("self.car_state_mono_time = 0", src)
    self.assertLess(src.index("car_events = self.car_events.update("), call.start())
    self.assertLess(src.index("self.vsa_fault_alert.update("), call.start())
    self.assertLess(call.start(), src.index("def step("))
    adj = src.index("alerts, alerts_sp = self.vsa_off_alert.adjust_alerts(alerts, alerts_sp, self.AM, self.sm.frame)")
    self.assertLess(src.index("alerts_sp = self.events_sp.create_alerts("), adj)
    self.assertLess(adj, src.index("self.AM.add_many(self.sm.frame, alerts + alerts_sp)"))
    # selfdrived's state machine runs before MADS, which may pause on silentVsaOff; espDisabled is never removed
    step = src[src.index("def step("):]
    self.assertLess(step.index("self.state_machine.update(self.events)"), step.index("self.mads.update(CS)"))
    self.assertNotIn("remove(EventName.espDisabled", src)
