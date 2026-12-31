"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(SPEED-LIMIT): limit-1227 - a drive past speed signs through the real code of every process that has a part in it, for
the tests. Only sockets, hardware, the driving models and the clock are replaced:

  mapd (stand-in)  liveMapDataSP once a second: the limit here and the next one
  card             card.Car.state_update: the set speed, the presses it takes, carStateSP
  selfdrived       ButtonStateTracker, onto selfdriveStateSP
  controlsd        ControlsExt.state_control_ext: CarControlSP.speedLimitNowFlash
  the car          the honda CarController: the CRUISE_SPEED byte of every ACC_HUD frame, the number on the dash
  plannerd         plannerd.main's own loop round LongitudinalPlannerSP: the resolver, the 1 s change hold, the 'now'
                   window, Speed Limit Assist, longitudinalPlanSP

One tick is 10 ms: card, selfdrived, controlsd and the car run every tick, plannerd every fifth. A plan reaches the
others `plan_lag` ticks after it was sent.
"""
from dataclasses import dataclass
import itertools
import math
from types import SimpleNamespace
from typing import Any, Self
from unittest import mock

import openpilot.cereal.messaging as messaging
from openpilot.cereal.messaging import log_from_bytes
from openpilot.cereal import custom
from opendbc.car import structs
from opendbc.car.honda.interface import CarInterface
from opendbc.car.structs import car
from openpilot.common.constants import CV
from openpilot.common.realtime import DT_CTRL
from openpilot.selfdrive.car import card as card_mod
from openpilot.selfdrive.car.cruise import VCruiseHelper
from openpilot.selfdrive.controls import plannerd
from openpilot.sunnypilot.mapd.nsw_zones import MODE_LIVE
from openpilot.sunnypilot.selfdrive.car.diag_tool_guard import DiagToolGuard
from openpilot.sunnypilot.selfdrive.controls.lib import longitudinal_planner as planner_mod
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit import speed_limit_assist as sla_mod
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit import speed_limit_resolver as resolver_mod
from openpilot.sunnypilot.selfdrive.controls.lib.speed_limit.speed_limit_resolver import NSW_STATE_MATCHED
from openpilot.sunnypilot.selfdrive.controls.lib.tests.test_steer_saturated import _ext, _sm
from openpilot.sunnypilot.selfdrive.selfdrived.button_state_tracker import ButtonStateTracker

ButtonEvent = car.CarState.ButtonEvent
ButtonType = car.CarState.ButtonEvent.Type
AssistState = custom.LongitudinalPlanSP.SpeedLimit.AssistState
KEYS = {'+': ButtonType.accelCruise, '-': ButtonType.decelCruise}
PLANNER_TICKS = 5       # plannerd's 20 Hz
PLAN_DEAD_TICKS = 50    # SubMaster: no plan for ten of its periods, and it is dead until the next one comes
HOLD_LEAD_S = 1.0       # a map message this long before a limit counts: the change hold takes it on its 20th frame
DASH_BLANK = 255        # CRUISE_SPEED with nothing shown


class Done(Exception):
  pass


@dataclass(frozen=True)
class Tick:
  t: float
  set_kph: float | None      # card's set speed; None with cruise off
  dash: int                  # the last CRUISE_SPEED byte sent, 255 blank
  flash: int                 # CarControlSP.speedLimitNowFlash, km/h
  ask: tuple[int, int]       # the plan the others see: askKey, askTarget
  now_key: int
  armed: int
  state: int
  limit: int                 # the limit in force, km/h
  key: str                   # the key held down, '' none
  quiet: int                 # the plan's flashQuiet


def owners_car():
  """The owner's car as get_car() builds it: openpilot longitudinal, not PCM cruise, the comma pedal."""
  from opendbc.car.honda.tests.test_elesys import _now_params
  CP, CP_SP = _now_params()
  assert CP.openpilotLongitudinalControl and not CP.pcmCruise and CP_SP.pcmCruiseSpeed
  return CP, CP_SP


class _SM(dict):
  """A SubMaster stand-in: services by name with the bookkeeping their readers use."""
  def __init__(self, **services):
    super().__init__(**services)
    self.alive = dict.fromkeys(services, True)
    self.seen = dict(self.alive)
    self.valid = dict(self.alive)
    self.updated = dict.fromkeys(services, False)
    self.recv_frame = dict.fromkeys(services, 0)
    self.logMonoTime = dict.fromkeys(services, 0)
    self.frame = 0

  def update(self, *_a, **_k):
    pass

  def all_alive(self, services) -> bool:
    return all(self.alive.get(s, False) for s in services)

  def all_checks(self, *_a, **_k) -> bool:
    return True


class _Planner:
  """LongitudinalPlanner as plannerd.main calls it, with only sunnypilot's half (the part the speed limit is in)."""
  def __init__(self, CP, CP_SP):
    self.sp = planner_mod.LongitudinalPlannerSP(CP, CP_SP, mock.MagicMock())
    self.sla = self.sp.sla
    self.sp.scc.update = lambda *_a, **_k: None                       # needs the driving model
    self.sp.bend_ease.update = lambda *_a, **_k: None
    self.sp.bend_ease.apply = lambda source, v_target: (source, v_target)
    self.sp.bend_ease.publish = lambda pm: None

  def update(self, sm) -> None:
    CS = sm['carState']
    self.sp.events_sp.clear()
    self.sp.update_targets(sm, CS.vEgo, 0., CS.vCruise * CV.KPH_TO_MS)

  def publish(self, sm, pm) -> None:
    self.sp.publish_longitudinal_plan_sp(sm, pm)

  def publish_deferred(self, _pm) -> None:
    pass


class Chain:
  """The drive. Override the inputs: engaged(t), v_ego(t), events(t), map_message(t)."""
  CAR_CONTROLLER = True      # run the honda CarController too (off: `dash` is the set speed or the flash, unblinked)

  def __init__(self, mocker, set_kph: float, plan_lag: int = 1, t0: float = 1000.):
    self.mocker = mocker
    self.CP, self.CP_SP = owners_car()
    self.t0, self.tick, self.plan_lag = t0, 0, plan_lag
    self.log: list[Tick] = []
    self.planner: _Planner | None = None
    self.plan_dead_from: float | None = None        # plannerd stops here: its last plan stays, alive goes False
    self.plan_back_at = math.inf                    # ... and goes on here
    self.plannerd_stuck = False                     # ... its whole loop stops, not only the driving model it waits for
    clock = SimpleNamespace(monotonic=lambda: self.t0 + self.tick * DT_CTRL, time=lambda: 0.)
    for mod in (planner_mod, sla_mod, resolver_mod):
      mocker.patch.object(mod, 'time', clock)

    self._held: dict = {}
    self.car_cs: Any = None
    blank = messaging.new_message('longitudinalPlanSP')
    self._plans = [(-1000, blank, blank.longitudinalPlanSP)]
    self.cc = messaging.new_message('carControl').carControl
    self.cs = car.CarState(cruiseState={'available': True})
    self.ss_sp = messaging.new_message('selfdriveStateSP').selfdriveStateSP
    self.lmd = messaging.new_message('liveMapDataSP').liveMapDataSP

    # card, as test_speed_limit_now_wiring builds it
    c: Any = card_mod.Car.__new__(card_mod.Car)
    c.can_sock, c.can_rcv_cum_timeout_counter, c.is_metric = None, 0, True
    c.v_cruise_helper = VCruiseHelper(self.CP, self.CP_SP)
    c.v_cruise_helper.v_cruise_kph = c.v_cruise_helper.v_cruise_cluster_kph = set_kph
    c.initial_cruise_speed = 40
    c.CC_prev, c.CS_prev = self.cc, self.cs
    c.diag_guard, c.initialized_prev = DiagToolGuard(self.CP), True
    c.sm = _SM(longitudinalPlanSP=blank.longitudinalPlanSP, carControl=self.cc)
    c.CI = SimpleNamespace(update=lambda _can: (self._car_state(), structs.CarStateSP()))
    c.RI = SimpleNamespace(update=lambda _can: None)
    mocker.patch.object(card_mod.messaging, 'drain_sock_raw', lambda *_a, **_k: [])
    self.card = c
    self.tracker = ButtonStateTracker()

    # controlsd
    self.controls = _ext()
    self.controls_sm = _SM(longitudinalPlanSP=blank.longitudinalPlanSP, **_sm(20., False, 0.))

    # the car
    self.dash = DASH_BLANK
    if self.CAR_CONTROLLER:
      from opendbc.car.honda.tests.test_elesys import _NowCS
      self.ci = CarInterface(self.CP, self.CP_SP)
      self.car_cs = _NowCS(CV.KPH_TO_MS)

    # plannerd
    self.plan_sm = _SM(carState=self.cs, carControl=self.cc, liveMapDataSP=self.lmd, selfdriveStateSP=self.ss_sp,
                       carStateSP=messaging.new_message('carStateSP').carStateSP, modelV2=None,
                       gpsLocation=SimpleNamespace(unixTimestampMillis=0.))

  # ---- the drive's inputs
  def engaged(self, t: float) -> bool:
    return True

  def v_ego(self, t: float) -> float:
    return 20.

  def events(self, t: float) -> list[tuple[str, bool]]:
    return []

  def map_message(self, t: float) -> tuple[float, float, float] | None:
    """mapd's message this tick (the limit here, the next one, the distance to it; km/h, m) or None: no message."""
    return None

  def gas(self, t: float) -> bool:
    return False

  # ---- one tick
  @property
  def t(self) -> float:
    return self.tick * DT_CTRL

  def _car_state(self):
    t = self.t
    cs = car.CarState(cruiseState={'available': True}, vEgo=self.v_ego(t), gasPressed=self.gas(t), canValid=True)
    ev = self.events(t)
    for k, down in ev:
      self._held[k] = down
    cs.buttonEvents = [ButtonEvent(type=KEYS[k], pressed=down) for k, down in ev]
    return cs

  def _map(self) -> None:
    m = self.map_message(self.t)
    if m is None:
      return
    here, ahead, dist = m
    lmd = messaging.new_message('liveMapDataSP').liveMapDataSP
    lmd.speedLimit, lmd.speedLimitValid = here * CV.KPH_TO_MS, here > 0
    lmd.speedLimitAhead, lmd.speedLimitAheadValid, lmd.speedLimitAheadDistance = ahead * CV.KPH_TO_MS, ahead > 0, dist
    lmd.nswZone.state, lmd.nswZone.mode = NSW_STATE_MATCHED, MODE_LIVE
    self.plan_sm['liveMapDataSP'] = lmd
    self.plan_sm.recv_frame['liveMapDataSP'] += 1
    self.plan_sm.logMonoTime['liveMapDataSP'] = int((self.t0 + self.t) * 1e9)

  def _plan_stopped(self) -> bool:
    return self.plan_dead_from is not None and self.plan_dead_from <= self.t < self.plan_back_at

  def _one(self) -> None:
    t = self.t
    self._map()
    sent, plan = next((f, p) for f, _, p in reversed(self._plans) if f + self.plan_lag <= self.tick)
    alive = self.tick - sent - self.plan_lag < PLAN_DEAD_TICKS

    # card, then what selfdrived makes of the buttons
    c = self.card
    c.sm['longitudinalPlanSP'], c.sm.alive['longitudinalPlanSP'], c.sm['carControl'] = plan, alive, self.cc
    CS, CS_SP, _ = c.state_update()
    c.CS_prev, c.CC_prev = CS, self.cc
    self.cs = CS
    self.tracker.update(CS)
    self.ss_sp = messaging.new_message('selfdriveStateSP').selfdriveStateSP
    self.tracker.publish(self.ss_sp)
    cc = messaging.new_message('carControl').carControl
    cc.enabled = self.engaged(t)
    self.cc = cc

    # controlsd
    sm = self.controls_sm
    sm['longitudinalPlanSP'], sm.alive['longitudinalPlanSP'], sm['carState'] = plan, alive, CS
    flash = float(self.controls.state_control_ext(sm, None).speedLimitNowFlash)

    # the car
    if self.CAR_CONTROLLER:
      cc.longActive, cc.latActive = cc.enabled, cc.enabled
      cc.hudControl.speedVisible = cc.enabled
      cc.hudControl.setSpeed = float(CS.vCruiseCluster * CV.KPH_TO_MS)
      cc_sp = structs.CarControlSP()
      cc_sp.speedLimitNowFlash = flash
      _, sends = self.ci.CC.update(cc.as_reader(), cc_sp, self.car_cs, self.tick * int(1e7))
      for addr, dat, bus in sends:
        if addr == 0x30C and bus == 0:
          self.dash = dat[3]
    else:
      self.dash = DASH_BLANK if not cc.enabled else round(flash * CV.MS_TO_KPH) or round(CS.vCruiseCluster)

    a, r = plan.speedLimit.assist, plan.speedLimit.resolver
    self.log.append(Tick(t=t, set_kph=float(CS.vCruiseCluster) if cc.enabled else None, dash=self.dash,
                         flash=round(flash * CV.MS_TO_KPH), ask=(int(a.askKey), int(a.askTarget)), now_key=int(a.nowKey),
                         armed=int(a.armedLimit), state=a.state.raw,
                         limit=round(r.speedLimitLast * CV.MS_TO_KPH), key=''.join(k for k, d in self._held.items() if d),
                         quiet=int(a.flashQuiet)))

    # what plannerd reads next
    p = self.plan_sm
    p['carState'], p['carStateSP'], p['selfdriveStateSP'], p['carControl'] = CS, CS_SP.as_reader(), self.ss_sp, cc
    self.tick += 1

  def run(self, seconds: float) -> Self:
    """The whole drive: plannerd.main's loop, whose SubMaster runs the other processes between its frames."""
    end = round(seconds / DT_CTRL)
    drive = self

    class PlannerdSM:
      def __init__(self, *_a, **_k):
        self.updated = {'modelV2': True}

      def update(self, *_a) -> None:
        for i in itertools.count():
          if i >= PLANNER_TICKS and not (drive.plannerd_stuck and drive._plan_stopped()):
            break
          if drive.tick >= end:
            raise Done
          drive._one()
        self.updated['modelV2'] = not drive._plan_stopped()

      def __getattr__(self, name):
        return getattr(drive.plan_sm, name)

      def __getitem__(self, name):
        return drive.plan_sm[name]

    def send(name, msg) -> None:
      if name == 'longitudinalPlanSP':
        # over the wire: what a reader of the published bytes sees
        reader = log_from_bytes(msg.to_bytes())
        drive._plans.append((drive.tick - 1, reader, reader.longitudinalPlanSP))
        del drive._plans[:-8]

    def make(_CP, _CP_SP):
      drive.planner = _Planner(drive.CP, drive.CP_SP)
      return drive.planner

    patch = self.mocker.patch.object
    patch(plannerd, 'config_realtime_process')
    patch(plannerd, 'Params', lambda: SimpleNamespace(get=lambda *_a, **_k: b''))
    patch(plannerd, 'get_gps_location_service', lambda _p: 'gpsLocation')
    patch(resolver_mod, 'get_gps_location_service', lambda _p: 'gpsLocation')
    patch(plannerd, 'LongitudinalPlanner', make)
    patch(plannerd, 'LaneDepartureWarning', lambda: SimpleNamespace(update=lambda *_a: None, left=False, right=False))
    patch(plannerd.messaging, 'log_from_bytes', lambda *_a: SimpleNamespace(brand='honda'))   # CarParams, CarParamsSP
    patch(plannerd.messaging, 'SubMaster', PlannerdSM)
    patch(plannerd.messaging, 'PubMaster', lambda *_a, **_k: SimpleNamespace(send=send))
    try:
      plannerd.main()
    except Done:
      return self
    raise AssertionError("plannerd's loop ended by itself")

  # ---- what the tests read
  def set_speeds(self) -> list:
    """Every set speed there was, in order (None: cruise off), whole km/h."""
    out: list = []
    for x in self.log:
      v = None if x.set_kph is None else round(x.set_kph)
      if not out or out[-1] != v:
        out.append(v)
    return out

  def at(self, t: float) -> Tick:
    return self.log[round(t / DT_CTRL)]

  def between(self, a: float, b: float) -> list[Tick]:
    return self.log[round(a / DT_CTRL):round(b / DT_CTRL)]


class Signs(Chain):
  """A straight road at a constant speed. `limits`: (t, km/h), each counting from exactly that whole second on. `ahead`:
  (from, to, km/h): the map announces that limit in every message of [from, to), 40 m off - 'now'. `keys`:
  (down, up, '+' or '-'). `engage_at`: cruise is switched on there (at the speed driven). `v_kph`: the speed driven, the
  set speed if not given, or ((t, km/h), ...)."""
  def __init__(self, mocker, set_kph: float, limits, ahead=(), keys=(), v_kph=None, engage_at: float = 0., **kw):
    super().__init__(mocker, set_kph, **kw)
    self.limits, self.ahead, self.keys = limits, ahead, keys
    self._speeds = v_kph if isinstance(v_kph, tuple) else ((0., v_kph or set_kph),)
    self.engage_at = engage_at
    self._events = {}
    for down, up, k in keys:
      self._events.setdefault(round(down / DT_CTRL), []).append((k, True))
      self._events.setdefault(round(up / DT_CTRL), []).append((k, False))

  def engaged(self, t: float) -> bool:
    return t >= self.engage_at

  def v_ego(self, t: float) -> float:
    return next(kph for at, kph in reversed(self._speeds) if at <= t) * CV.KPH_TO_MS

  def events(self, t: float):
    return self._events.get(round(t / DT_CTRL), [])

  def map_message(self, t: float):
    # one a second, on the whole second; the limit in it counts HOLD_LEAD_S later
    if round(t / DT_CTRL) % round(1. / DT_CTRL) != 0:
      return None
    here = next(kph for at, kph in reversed(self.limits) if at <= t + HOLD_LEAD_S or at == 0)
    ahead = next((kph for a, b, kph in self.ahead if a <= t < b), 0.)
    return here, ahead, 40. if ahead else 0.
