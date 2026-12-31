using Cxx = import "/include/c++.capnp";
$Cxx.namespace("cereal");

@0xb526ba661d550a59;

# custom.capnp: a home for empty structs reserved for custom forks
# These structs are guaranteed to remain reserved and empty in mainline
# cereal, so use these if you want custom events in your fork.

# DO rename the structs
# DON'T change the identifier (e.g. @0x81c2f05a394cf4af)

struct ModularAssistiveDrivingSystem {
  state @0 :ModularAssistiveDrivingSystemState;
  enabled @1 :Bool;
  active @2 :Bool;
  available @3 :Bool;

  enum ModularAssistiveDrivingSystemState {
    disabled @0;
    paused @1;
    enabled @2;
    softDisabling @3;
    overriding @4;
  }
}

struct IntelligentCruiseButtonManagement {
  state @0 :IntelligentCruiseButtonManagementState;
  sendButton @1 :SendButtonState;
  vTarget @2 :Float32;

  enum IntelligentCruiseButtonManagementState {
    inactive @0;      # No button press or default state
    preActive @1;     # Pre-active state before transitioning to increasing or decreasing
    increasing @2;    # Increasing speed
    decreasing @3;    # Decreasing speed
    holding @4;       # Holding steady speed
  }

  enum SendButtonState {
    none @0;
    increase @1;
    decrease @2;
  }
}

# Same struct as Log.RadarState.LeadData
struct LeadData {
  dRel @0 :Float32;
  yRel @1 :Float32;
  vRel @2 :Float32;
  aRel @3 :Float32;
  vLead @4 :Float32;
  dPath @6 :Float32;
  vLat @7 :Float32;
  vLeadK @8 :Float32;
  aLeadK @9 :Float32;
  fcw @10 :Bool;
  status @11 :Bool;
  aLeadTau @12 :Float32;
  modelProb @13 :Float32;
  radar @14 :Bool;
  radarTrackId @15 :Int32 = -1;

  aLeadDEPRECATED @5 :Float32;
}

struct SelfdriveStateSP @0x81c2f05a394cf4af {
  mads @0 :ModularAssistiveDrivingSystem;
  intelligentCruiseButtonManagement @1 :IntelligentCruiseButtonManagement;
  buttonsPressed @2 :UInt16;
  buttonsReleaseToggle @3 :UInt16;
  # FORK(CLOSE-FOLLOW) push14: the Elesys Accord's four dash bars (distance_bars.py) - the 1-bar mode in effect: the
  # CloseFollow switch on, CloseFollowOneBar set by the distance button, the personality aggressive, the car where close
  # follow runs. controlsd shows 1 bar for it, plannerd's close follow is live only while it is set. False everywhere else.
  closeFollowOneBar @4 :Bool;

  enum AudibleAlert {
    none @0;

    engage @1;
    disengage @2;
    refuse @3;

    warningSoft @4;
    warningImmediate @5;

    prompt @6;
    promptRepeat @7;
    promptDistracted @8;

    # unused, these are reserved for upstream events so we don't collide
    reserved9 @9;
    reserved10 @10;
    reserved11 @11;
    reserved12 @12;
    reserved13 @13;
    reserved14 @14;
    reserved15 @15;
    reserved16 @16;
    reserved17 @17;
    reserved18 @18;
    reserved19 @19;
    reserved20 @20;
    reserved21 @21;
    reserved22 @22;
    reserved23 @23;
    reserved24 @24;
    reserved25 @25;
    reserved26 @26;
    reserved27 @27;
    reserved28 @28;
    reserved29 @29;
    reserved30 @30;

    promptSingleLow @31;
    promptSingleHigh @32;
  }
}

struct ModelManagerSP @0xaedffd8f31e7b55d {
  activeBundle @0 :ModelBundle;
  selectedBundle @1 :ModelBundle;
  availableBundles @2 :List(ModelBundle);

  struct DownloadUri {
    uri @0 :Text;
    sha256 @1 :Text;
  }

  enum DownloadStatus {
    notDownloading @0;
    downloading @1;
    downloaded @2;
    cached @3;
    failed @4;
    verifying @5;
  }

  struct DownloadProgress {
    status @0 :DownloadStatus;
    progress @1 :Float32;
    eta @2 :UInt32;
    speed @3 :Float32;
    canceling @4 :Bool;
    resuming @5 :Bool;
  }

  struct Chunk {
    fileName @0 :Text;
    sha256 @1 :Text;
  }

  struct Artifact {
    fileName @0 :Text;
    downloadUri @1 :DownloadUri;
    downloadProgress @2 :DownloadProgress;
    chunks @3 :List(Chunk);
  }

  struct Model {
    type @0 :Type;
    artifact @1 :Artifact;  # Main artifact
    metadata @2 :Artifact;  # Metadata artifact

    enum Type {
      supercombo @0;
      navigation @1;
      vision @2;
      policy @3;
      offPolicy @4;
      onPolicy @5;
      chunked @6;
    }
  }

  enum Runner {
    snpe @0;
    tinygrad @1;
    stock @2;
  }

  struct Override {
    key @0 :Text;
    value @1 :Text;
  }

  struct ModelBundle {
    index @0 :UInt32;
    internalName @1 :Text;
    displayName @2 :Text;
    models @3 :List(Model);
    status @4 :DownloadStatus;
    generation @5 :UInt32;
    environment @6 :Text;
    runner @7 :Runner;
    is20hz @8 :Bool;
    ref @9 :Text;
    minimumSelectorVersion @10 :UInt32;
    overrides @11 :List(Override);
  }
}

struct LongitudinalPlanSP @0xf35cc4560bbf6ec2 {
  longitudinalPlanSource @1 :LongitudinalPlanSource;
  smartCruiseControl @2 :SmartCruiseControl;
  speedLimit @3 :SpeedLimit;
  vTarget @4 :Float32;
  aTarget @5 :Float32;
  events @6 :List(OnroadEventSP.Event);
  e2eAlerts @7 :E2eAlerts;

  deprecated :group {
    dec @0 :DynamicExperimentalControlDEPRECATED;
  }

  struct DynamicExperimentalControlDEPRECATED {
    state @0 :DynamicExperimentalControlState;
    enabled @1 :Bool;
    active @2 :Bool;

    enum DynamicExperimentalControlState {
      acc @0;
      blended @1;
    }
  }

  struct SmartCruiseControl {
    vision @0 :Vision;
    map @1 :Map;

    struct Vision {
      state @0 :VisionState;
      vTarget @1 :Float32;
      aTarget @2 :Float32;
      currentLateralAccel @3 :Float32;
      maxPredictedLateralAccel @4 :Float32;
      enabled @5 :Bool;
      active @6 :Bool;
    }

    struct Map {
      state @0 :MapState;
      vTarget @1 :Float32;
      aTarget @2 :Float32;
      enabled @3 :Bool;
      active @4 :Bool;
    }

    enum VisionState {
      disabled @0; # System disabled or inactive.
      enabled @1; # No predicted substantial turn on vision range.
      entering @2; # A substantial turn is predicted ahead, adapting speed to turn comfort levels.
      turning @3; # Actively turning. Managing acceleration to provide a roll on turn feeling.
      leaving @4; # Road ahead straightens. Start to allow positive acceleration.
      overriding @5; # System overriding with manual control.
    }

    enum MapState {
      disabled @0; # System disabled or inactive.
      enabled @1; # No predicted substantial turn on map range.
      turning @2; # Actively turning. Managing acceleration to provide a roll on turn feeling.
      overriding @3; # System overriding with manual control.
    }
  }

  struct SpeedLimit {
    resolver @0 :Resolver;
    assist @1 :Assist;

    struct Resolver {
      speedLimit @0 :Float32;
      distToSpeedLimit @1 :Float32;
      source @2 :Source;
      speedLimitOffset @3 :Float32;
      speedLimitLast @4 :Float32;
      speedLimitFinal @5 :Float32;
      speedLimitFinalLast @6 :Float32;
      speedLimitValid @7 :Bool;
      speedLimitLastValid @8 :Bool;
    }

    struct Assist {
      state @0 :AssistState;
      enabled @1 :Bool;
      active @2 :Bool;
      vTarget @3 :Float32;
      aTarget @4 :Float32;

      # FORK(SPEED-LIMIT): sla-flash - a '+'/'-' press in the last 50 m before a coming limit ('now') arms that limit
      # without moving the set speed (card.py swallows it); the limit is set once, when it comes into force
      # (speed_limit/now_confirm.py). Every field 0 = nothing: no window, no press, today's values.
      nowKey @5 :Int8;         # the key card would take as that press now: +1 '+', -1 '-', 0 none; while armed, its key
      nowLimit @6 :UInt16;     # the limit that press arms (display units)
      nowTarget @7 :UInt16;    # the set speed it gives (display units), offset included
      armedLimit @8 :UInt16;   # the armed limit (display units), 0 none
      armedTarget @9 :UInt16;  # ... and the set speed it gives (display units)
      armedSpeed @10 :Float32; # ... in m/s (armedTarget in display units), 0 none (the cluster flashes flashSpeed)
      armSeq @11 :UInt16;      # arms so far this drive (wraps): counts an arm shorter than a qlog sample
      armEnd @12 :UInt8;       # how the last arm ended (now_confirm.END_*): 0 none, 1 taken, 2 lapsed, 3 otherKey,
                               # 4 walkedPast, 5 off, 6 cardOff, 7 otherLimit, 8 selfRaised, 9 capped. Persists.

      # FORK(SPEED-LIMIT): limit-1227 - what is being asked right now, before the sign ('now') and after it (the prompt)
      # alike: one press of askKey takes askTarget. The number is the one that press really sets, offset included.
      askKey @13 :Int8;        # the key asked for: +1 '+', -1 '-', 0 nothing is asked (also while a press is held)
      askTarget @14 :UInt16;   # the set speed that key gives (display units), 0 none: with askKey set, the question's number
                               # is out of date (another limit is in its 1 s hold), no box shows and askKey does nothing

      # FORK(SPEED-LIMIT): limit-1227 - the dash, and the comma 4's side panel with it: a steady number is the set speed, a
      # flashing one is not set yet
      flashSpeed @15 :Float32; # the number the cluster flashes, m/s: the held press's, or the question's; 0 steady
      flashQuiet @16 :UInt8;   # why an open question does not flash (speed_limit_assist.QUIET_*): 0 it does, or no
                               # question, 1 first limit since cruise on, 2 far above it, 3 just cancelled, 4 switched off
    }

    enum Source {
      none @0;
      car @1;
      map @2;
    }

    enum AssistState {
      disabled @0;
      inactive @1; # No speed limit set or not enabled by parameter.
      preActive @2;
      pending @3; # Awaiting new speed limit.
      adapting @4; # Reducing speed to match new speed limit.
      active @5; # Cruising at speed limit.
    }
  }

  enum LongitudinalPlanSource {
    cruise @0;
    sccVision @1;
    sccMap @2;
    speedLimitAssist @3;
  }

  struct E2eAlerts {
    greenLightAlert @0 :Bool;
    leadDepartAlert @1 :Bool;
  }
}

struct OnroadEventSP @0xda96579883444c35 {
  events @0 :List(Event);

  struct Event {
    name @0 :EventName;

    # event types
    enable @1 :Bool;
    noEntry @2 :Bool;
    warning @3 :Bool;   # alerts presented only when  enabled or soft disabling
    userDisable @4 :Bool;
    softDisable @5 :Bool;
    immediateDisable @6 :Bool;
    preEnable @7 :Bool;
    permanent @8 :Bool; # alerts presented regardless of openpilot state
    overrideLateral @10 :Bool;
    overrideLongitudinal @9 :Bool;
  }

  enum EventName {
    lkasEnable @0;
    lkasDisable @1;
    manualSteeringRequired @2;
    manualLongitudinalRequired @3;
    silentLkasEnable @4;
    silentLkasDisable @5;
    silentBrakeHold @6;
    silentWrongGear @7;
    silentReverseGear @8;
    silentDoorOpen @9;
    silentSeatbeltNotLatched @10;
    silentParkBrake @11;
    controlsMismatchLateral @12;
    hyundaiRadarTracksConfirmed @13;
    experimentalModeSwitchedDEPRECATED @14;
    wrongCarModeAlertOnly @15;
    pedalPressedAlertOnly @16;
    laneTurnLeft @17;
    laneTurnRight @18;
    speedLimitPreActive @19;
    speedLimitActive @20;
    speedLimitChanged @21;
    speedLimitPending @22;
    e2eChime @23;
    laneChangeRoadEdge @24;
    bigModelReady @25;
    # FORK(LKAS-GATEWAY): the EPS latched until key-off (carStateSP.linbusGateway.latchedUntilKeyOff).
    # Warnings only, see sunnypilot/selfdrive/selfdrived/eps_latch_alert.py. If upstream takes @26/@27,
    # give it the ordinals and move these two to the next free ones.
    lkasGatewayEpsLatched @26;
    lkasGatewayEpsLatchedReminder @27;
    # FORK(HONDA_ACCORD_9G_AU): the VSA's own fault (carStateSP.vsaFault / vsaStoredFault), see
    # sunnypilot/selfdrive/selfdrived/vsa_fault_alert.py. Same rule as above if upstream takes these ordinals.
    vsaFault @28;
    vsaStoredFault @29;
    vsaFaultAnnounce @30;
    # FORK(HONDA_ACCORD_9G_AU): stock ACC mode (HondaElesysStockAcc), shown for a few seconds at the start of a drive.
    # Same rule as above if upstream takes this ordinal.
    hondaElesysStockAcc @31;
    # FORK(HUD): one prompt chime for a lane-change nudge refused by a block, with the comma 4's lane-block tile on
    # (HudLaneBlock, lane_block_alert.py). Same rule as above if upstream takes this ordinal.
    laneChangeNudgeRefused @32;
    # FORK(HONDA_ACCORD_9G_AU): the car is left stock on purpose (KTuner, 2026-10-19) - a diagnostic tool talking on the
    # car bus while parked (diagnosticToolStock, card's diag_tool_guard.py), or the car bus went bus-off and openpilot
    # stays off until the ignition is switched off (carBusOffStock; carBusOffAnnounce = its one chime; carBusOffDisengage
    # = the disengagement text, raised only while something is engaged). See
    # sunnypilot/selfdrive/selfdrived/car_stock_alert.py. Same rule as above if upstream takes these ordinals.
    diagnosticToolStock @33;
    carBusOffStock @34;
    carBusOffAnnounce @35;
    carBusOffDisengage @36;
    # FORK(BRAKE-LAMP-RELAY): the BLR-v1 brake-lamp board offline, latched until key-off, not lighting the lamps for
    # openpilot's braking, or the lamps stuck on (brake_lamp_alert.py; warnings only), and their one silent reminder.
    # Same rule as above if upstream takes these ordinals.
    brakeLampBoardOffline @37;
    brakeLampBoardLatched @38;
    brakeLampsNotLighting @39;
    brakeLampsStuckOn @40;
    brakeLampBoardReminder @41;
    # FORK(HONDA_ACCORD_9G_AU) push20: the driver's confirmed VSA OFF switch (carStateSP.vsaOffSwitch), see
    # sunnypilot/selfdrive/selfdrived/vsa_off_alert.py: the calm texts that replace upstream's espDisabled alerts
    # (vsaOffSwitch), MADS's pause while VSA is off (silentVsaOff), the one prompt when only MADS was engaged
    # (vsaOffAnnounce), the disengage chime when openpilot's soft disable ends (vsaOffDisengaged), and push19's end
    # state when a VSA fault indication ends an episode with VSA still off: a paused MADS disabled (vsaOffFault).
    # Same rule as above if upstream takes these ordinals.
    vsaOffSwitch @42;
    silentVsaOff @43;
    vsaOffAnnounce @44;
    vsaOffDisengaged @45;
    vsaOffFault @46;
  }
}

struct CarParamsSP @0x80ae746ee2596b11 {
  flags @0 :UInt32;        # flags for car specific quirks in sunnypilot
  safetyParam @1 : Int16;  # flags for sunnypilot's custom safety flags
  pcmCruiseSpeed @3 :Bool;
  intelligentCruiseButtonManagementAvailable @4 :Bool;
  enableGasInterceptor @5 :Bool;

  neuralNetworkLateralControl @2 :NeuralNetworkLateralControl;

  struct NeuralNetworkLateralControl {
    model @0 :Model;
    fuzzyFingerprint @1 :Bool;

    struct Model {
      path @0 :Text;
      name @1 :Text;
    }
  }
}

struct CarControlSP @0xa5cd762cd951a455 {
  mads @0 :ModularAssistiveDrivingSystem;
  params @1 :List(Param);
  leadOne @2 :LeadData;
  leadTwo @3 :LeadData;
  intelligentCruiseButtonManagement @4 :IntelligentCruiseButtonManagement;
  lateralControl @5 :LateralControl;
  # FORK(SPEED-LIMIT): sla-flash - the set speed the cluster flashes (openpilot's own ACC_HUD CRUISE_SPEED, 4 sends
  # it, 2 blank) while Speed Limit Assist holds a press made at 'now' and (limit-1227) while it asks for a new limit,
  # m/s; 0 = no flash. controlsd_ext.py from longitudinalPlanSP.speedLimit.assist.flashSpeed (armedSpeed before
  # limit-1227), held 2 cycles (now_confirm.NowFlashHold). Flat on purpose: it
  # crosses convert_carControlSP by the top-level splat.
  speedLimitNowFlash @6 :Float32;

  # Lateral controller state the car layer needs but cannot see: it lives in
  # controlsState, which the CarController does not subscribe to. Carried here so the
  # LIN-bus gateway can be told the integrator value over SP_HUD_STATUS v2.
  struct LateralControl {
    integrator @0 :Float32;        # torqueState.i
    saturated @1 :Bool;            # torqueState.saturated
    integratorFrozen @2 :Bool;     # the integrator is being held, e.g. gateway not actuating
    # FORK(LKAS-GATEWAY): saturated AND selfdrived's other steerSaturated conditions (no steeringPressed in 2 s,
    # |desired lat accel| > 1.0, undershooting) - steer_saturated.py. What 0x500 OP_SATURATED carries.
    steerSaturated @3 :Bool;
  }

  struct Param {
    key @0 :Text;
    type @2 :ParamType;
    value @3 :Data;

    valueDEPRECATED @1 :Text; # The data type change may cause issues with backwards compatibility.
  }

  enum ParamType {
    string @0;
    bool @1;
    int @2;
    float @3;
    time @4;
    json @5;
    bytes @6;
  }
}

struct BackupManagerSP @0xf98d843bfd7004a3 {
  backupStatus @0 :Status;
  restoreStatus @1 :Status;
  backupProgress @2 :Float32;
  restoreProgress @3 :Float32;
  lastError @4 :Text;
  currentBackup @5 :BackupInfo;
  backupHistory @6 :List(BackupInfo);

  enum Status {
    idle @0;
    inProgress @1;
    completed @2;
    failed @3;
  }

  struct Version {
    major @0 :UInt16;
    minor @1 :UInt16;
    patch @2 :UInt16;
    build @3 :UInt16;
    branch @4 :Text;
  }

  struct MetadataEntry {
    key @0 :Text;
    value @1 :Text;
    tags @2 :List(Text);
  }

  struct BackupInfo {
    deviceId @0 :Text;
    version @1 :UInt32;
    config @2 :Text;
    isEncrypted @3 :Bool;
    createdAt @4 :Text;  # ISO timestamp
    updatedAt @5 :Text;  # ISO timestamp
    sunnypilotVersion @6 :Version;
    backupMetadata @7 :List(MetadataEntry);
  }
}

struct CarStateSP @0xb86e6369214c01c8 {
  speedLimit @0 :Float32;
  linbusGateway @1 :LinbusGateway;

  # HONDA_ELESYS: the EPS stops updating STEER_TORQUE_SENSOR (0x18F) for as long as it is
  # under LKAS control, so carState.steeringTorque is a LATCH of whatever the driver was
  # doing at the instant the gateway engaged. Measured on routes dd/de/df: frozen for up to
  # 946 s at a time while the wheel was actively moving, on 41-69 % of the drive, with the
  # frame still arriving at 100 Hz and canValid true throughout. See docs/SP_GATEWAY_FIRMWARE.md.
  # True means: nothing may infer driver intent from steeringTorque this frame.
  driverTorqueStale @2 :Bool;

  # FORK(HONDA_ACCORD_9G_AU): the VSA's own fault (the ABS / stability-control unit that carries out
  # openpilot's brake requests), from PROVISIONAL bits named by timing alone - incident 2026-10-01, Honda
  # DTC 32-11. opendbc/sunnypilot/car/honda/vsa_fault.py; False on every other car.
  # vsaFault: faulting now - 0x1A4 byte 2 bits 2-3, or 0x1EA's inertial-invalid bit with BRAKE_ERROR.
  # vsaStoredFault: its fault lamps are on outside the start-up bulb check, debounced 0.5 s - a fault held
  # from an earlier key cycle (cleared on route 113 once the car passed 35 km/h), or a live one's lamps.
  vsaFault @3 :Bool;
  vsaStoredFault @4 :Bool;

  # FORK(SPEED-LIMIT): sla-flash - the '+'/'-' presses card took as a 'now' arm (swallowed: no set-speed change),
  # for plannerd to arm exactly those (speed_limit/now_confirm.py). card writes it on the builder after
  # convert_to_capnp; opendbc's CarStateSP mirrors it with zeros.
  speedLimitNow @5 :SpeedLimitNow;

  struct SpeedLimitNow {
    consumedSeq @0 :UInt32;    # presses card has taken so far (wraps); a new value = a new press
    consumedLimit @1 :UInt16;  # the latest one's limit (display units)
    consumedPlus @2 :Bool;     # ... and its key: '+' (true) or '-'
  }

  # FORK(BRAKE-LAMP-RELAY): the BLR-v1 brake-lamp board, which lights the brake lamps from openpilot's own 0x1FA
  # BRAKE_LIGHTS bit. Decoded from its 0x620-0x62F telemetry (opendbc _sunnypilot_blr.dbc) by carstate_ext.py
  # _update_blr(). DIAGNOSTICS ONLY: nothing may read this to decide anything about braking, the lamps or control.
  brakeLampRelay @6 :BrakeLampRelay;

  # FORK(HONDA_ACCORD_9G_AU) push20: the driver's VSA OFF switch, confirmed - ESP_DISABLED (0x1A4 b3.4) rose while the
  # SCM's VSA button (0x1A6 b0.4) was held 0.25-1.5 s, with no VSA fault indication this drive
  # (opendbc/sunnypilot/car/honda/vsa_switch.py). carState.espDisabled stays the raw lamp; this says why it is set.
  # False on every other car and for any other ESP_DISABLED. opendbc's CarStateSP mirrors it (structs.py).
  vsaOffSwitch @7 :Bool;

  # State of the aftermarket LIN-bus gateway that translates openpilot's steering
  # request to the EPS. Decoded from GW_ACTIVE (0x704). See docs/SP_HUD_STATUS.md.
  struct LinbusGateway {
    engaged @0 :Bool;          # the board is commanding non-zero torque on the LIN line
    dryRun @1 :Bool;           # the board is NOT actuating -- logging only
    valid @2 :Bool;            # a GW_ACTIVE frame arrived within the staleness window
    # engaged AND NOT dryRun AND valid. The one flag every consumer should read: on a dry
    # run the board still sets engaged (it reports what it *would* do), so engaged alone
    # would tell openpilot it is in control when it is not.
    actuating @3 :Bool;
    # This platform has a gateway at all. False on every other car, which is what keeps
    # the integrator hold from ever engaging where there is no board to wait for.
    present @4 :Bool;

    # --- GW_STEER_GRANT (0x70B), SP-PROTOCOL v3 section 1.4 ------------------------------
    # Why the board is or is not steering. 0x704 has no room left to say it, and "openpilot
    # is asking and the car is not turning" is the one thing the driver cannot diagnose.
    # The board only started sending this in firmware 75aa91ee, so it can be ABSENT --
    # grantValid false. Absence is NOT permission: granted is false whenever grantValid is.
    grantValid @5 :Bool;
    # 0 idle, 1 ready, 2 requested, 3 intro, 4 active, 5 limited, 6 refused, 7 boardFault
    grantState @6 :UInt8;
    # 0 none, 1 no request, 2 openpilot stale/malformed, 3 speed too low, 4 driver override,
    # 5 blinker, 6 brake, 7 standstill, 8 EPS refused (latched), 9 EPS not acknowledging,
    # 10 serial checksum errors, 11 integrator too large, 12 camera fault, 13 board fault,
    # 14 dry run, 15 soft start in progress (not a refusal).
    # 6 "brake" is defined in the protocol and NOT emitted by firmware 875ba124: GW_RSN_BRAKE
    # exists (gw_active.c:234) but the reason ladder has no brake branch, so a brake-time
    # withdrawal arrives as 1 "no request". Do not build a UI that waits for 6.
    grantReason @7 :UInt8;
    # grantState is intro, active or limited, and the frame is fresh.
    granted @8 :Bool;
    # The board's ceiling in serial counts. REPORTED ONLY: firmware 875ba124 reads
    # SP_HUD_STATUS.MAX_TORQUE solely to compute this byte (gw_active.c:1348) and commands
    # against its compile-time GW_LIN_AUTHORITY regardless (gw_active.c:1104,1108), so this
    # number is what the board SAYS its ceiling is, not a ceiling openpilot can set.
    authority @9 :UInt8;
    epsAck @10 :Bool;           # the EPS is acknowledging LKAS on
    # The board is inside its refusal hold -- RECOVERABLE, not a key-cycle latch. It is the
    # board's `refusing` flag (gw_active.c:1391): 60 s for an EPS error state, but only 3 s
    # for a missing acknowledgment. retryIn == 255 is the key-cycle latch; see below.
    epsLatched @11 :Bool;
    epsErrorState @12 :UInt8;   # 4 is this EPS's refusal code
    epsFresh @13 :Bool;         # the board is hearing the EPS at all
    camLkasOn @14 :Bool;        # the stock camera is asking for LKAS
    # Serial counts actually put on the wire, QUANTISED TO 2: the board packs (int8)(cmd / 2)
    # with C truncation (gw_active.c:1394), so a commanded +/-1 -- which every engage onset is,
    # by SP-PROTOCOL-V3 rule 3 -- reports as 0. Never use this as an "is anything on the wire"
    # test; use grantState, or CMD_APPLY_STEER on 0x704, which is a full int16.
    applied @15 :Int16;
    motorTorque @16 :Int16;     # the EPS's own motor torque
    retryIn @17 :UInt8;         # seconds until a new request is considered; 255 = key cycle
    # retryIn == 255, and nothing else: the EPS has given up for this key cycle. Say so rather
    # than retrying into a dead EPS for the rest of the drive. epsLatched is deliberately NOT
    # ORed in -- it is a timed hold, see above. Not sticky on this side either -- it is
    # whatever the board's latest fresh frame says, so the board clearing it clears this.
    latchedUntilKeyOff @18 :Bool;

    # GW_VERSION (0x707) + GW_BUILD (0x70F) -- WHICH FIRMWARE AND WHICH BOARD.
    #
    # Sent once at mode entry and once a minute, so these are the slowest fields in this
    # struct by three orders of magnitude. GW_BUILD does not exist at all on firmware older
    # than 625b782a, and NEITHER frame is sent by a board sitting in its CAN bootloader --
    # that one answers on 0x711 HELLO instead. fwValid is the only honest "have we ever
    # heard this"; `present` above means "this platform can have a board", not that one
    # answered.
    fwValid @19 :Bool;
    fwGitHash @20 :UInt32;      # first 8 hex digits of the commit, as %08x
    fwDirty @21 :Bool;          # built from an edited tree: fwGitHash names a commit it is NOT
    fwAppSlot @22 :Bool;        # linked for 0x08004000, i.e. runs under the bootloader
    fwBootloader @23 :Bool;     # a bootloader IS at 0x08000000 -- gates any CAN update
    fwReadOnly @24 :Bool;       # the INCAR_READONLY stand-down image
    boardUid @25 :UInt32;       # 24-bit folded MCU UID: which physical board
    # 0x70F was actually received. WITHOUT THIS, "the board said it has no
    # bootloader" and "the board is too old to have 0x70F at all" are the same
    # reading, because every field above defaults to false/0 - and the screen
    # showed a board id of 000000 for a real board on a real car.
    fwBuildValid @26 :Bool;

    # GW_STEER_GRANT (0x70B) again: one step for every frame that actually ARRIVED (carstate's
    # count, wrapping at 2^32; 0 until the first). grantValid stays true for 500 ms after the
    # last frame, so it cannot say whether this cycle carries anything new - and a decision
    # that must wait for the board to SAY something (MADS ending its driver-override pause)
    # has to tell a new frame from a held one. A consumer keeps the last value it saw; a
    # different value means at least one new frame, and the grant fields are its contents.
    grantSeq @27 :UInt32;

    # GW_ACTIVE (0x704) INH_BLINKER, from a fresh frame only: a turn signal is on at the board, or was within
    # 500 ms. Up to board 686e4603 the board then held its command under its lane-change ceiling
    # (GW_BLINK_CEIL_PCT, 50 % of its authority); from b5f08583 (nocap) the ceiling is 100 %, i.e. none, and
    # the name is historical.
    # Logged only. The reported torque is deliberately not clipped to it: that would make the ceiling
    # steer_limited_by_safety and stop steerSaturated for as long as the blinker is on (carcontroller.py).
    blinkerCapped @28 :Bool;
  }

  # FORK(BRAKE-LAMP-RELAY): field names and order mirror opendbc structs.py CarStateSP.BrakeLampRelay (card splats
  # it into new_message). Every field is something the board sends; the bit layouts are the firmware's
  # blr/dbc/blr.dbc, copied verbatim into opendbc.
  struct BrakeLampRelay {
    # --- BLR_STATUS (0x620), 10 Hz plus on change. Everything in this block is 0/false unless `valid`. ---
    valid @0 :Bool;            # a BLR_STATUS arrived less than 1 s ago
    state @1 :UInt8;           # 0 init, 1 idle, 2 active (in shadow: would light), 3 fault, 4 latched, 7 knock
    outDrive @2 :Bool;         # the relay output as applied; always false on a shadow image
    wouldOn @3 :Bool;          # the board's decided output (on a shadow image, what it WOULD do)
    request @4 :Bool;          # openpilot's last valid 0x1FA asked for lamps (BRAKE_LIGHTS, request, brake > 0)
    cmdFresh @5 :Bool;         # a valid 0x1FA within 150 ms
    # --- BLR_VERSION (0x627) VARIANT, latched with the hash below: 1 bench, 2 shadow, 3 live; 0 never heard ---
    variant @6 :UInt8;
    # --- BLR_STATUS again ---
    # 0x620 bits 16-23 as one byte, bit 0 first: F_U4_NOT_SINKING, F_U4_LIMITING, D_LAMP_DARK, D_COIL_OPEN,
    # D_LAMP_WITHOUT_US, D_SENSE_MID, D_EXT_SINK_HELD, F_FEEDBACK (carstate_ext.py BLR_FAULT_SIGNALS)
    faults @7 :UInt8;
    latchReason @8 :UInt8;     # 0 none, 1 U4, 2 feedback, 3 clock, 4 pin stuck high; latched until power-off
    driverBraking @9 :Bool;    # the board's view: output off, relay line low, lamps high
    extSink @10 :Bool;         # something other than the pedal sinks the relay coil (e.g. the ACC unit)
    # --- BLR_ANALOG (0x621), 2.5 Hz (5 Hz before frame layout 2), mV at the board's connector; 0 unless one arrived less than 1 s ago ---
    relaySnsMv @11 :UInt16;
    lampSnsMv @12 :UInt16;
    vbatSnsMv @13 :UInt16;     # after the board's reverse-polarity diode, uncorrected
    # --- BLR_VERSION (0x627) + BLR_BUILD (0x62F), identity (1 Hz for 30 s, then every 10 s), LATCHED on first sight like linbusGateway.fw* ---
    fwValid @14 :Bool;         # 0x627 heard since card started
    fwGitHash @15 :UInt32;     # the BLR's path-scoped commit, as %08x
    fwDirty @16 :Bool;         # built from an edited tree: fwGitHash names a commit it is NOT
    bootPresent @17 :Bool;     # a BLR bootloader is at 0x08000000 -- gates any CAN update
    bootGitLo24 @18 :UInt32;   # the bootloader's commit, low 24 bits
    boardUid24 @19 :UInt32;    # 24-bit folded MCU UID: which physical board
    optBorEn @20 :Bool;        # brown-out reset enabled in the option bytes
    # 0x62F actually received. Without it "the board said it has no bootloader" and "0x62F has not arrived yet"
    # are the same reading (the lesson of linbusGateway.fwBuildValid).
    buildValid @21 :Bool;
    optDualBank @22 :Bool;     # dual-bank flash: without it the bootloader refuses an update (NAK 9)
  }
}

struct LiveMapDataSP @0xf416ec09499d9d19 {
  speedLimitValid @0 :Bool;
  speedLimit @1 :Float32;
  speedLimitAheadValid @2 :Bool;
  speedLimitAhead @3 :Float32;
  speedLimitAheadDistance @4 :Float32;
  roadName @5 :Text;

  # FORK(NSW-ZONES): the Transport for NSW speed-zone matcher (sunnypilot/mapd/nsw_zones). Filled while
  # SpeedLimitNswZones is 1 (log only) or 2 (live); left unset when it is 0. Speeds are m/s, like speedLimit.
  nswZone @6 :NswZone;

  struct NswZone {
    # 0 off, 1 no match (the OSM value is published), 2 matched, 3 ambiguous (0 is published),
    # 4 dead reckoning (GPS lost, the tunnel line's limit is published), 5 error (OSM), 6 no data file (OSM)
    state @0 :UInt8;
    speedLimit @1 :Float32;               # the NSW limit incl. an active school zone; 0 when NSW has none
    speedLimitAhead @2 :Float32;          # the next different NSW limit along the road; 0 when none
    speedLimitAheadDistance @3 :Float32;  # m
    zoneType @4 :UInt8;                   # index into nsw_zones.matcher.TYPES; 255 none
    schoolZone @5 :UInt8;                 # 0 none, 1 inactive, 2 active, 3 unknown (clock or calendar)
    matchDistance @6 :Float32;            # m from the fix to the matched line; -1 unknown (e.g. dead reckoning)
    headingError @7 :Float32;             # deg; -1 unknown
    candidates @8 :UInt8;
    dataVersion @9 :Text;                 # the index's data date, e.g. 2026-09-29; "" when none is loaded
    osmSpeedLimit @10 :Float32;           # what OSM said this tick (what mode 1 publishes)
    errors @11 :UInt16;                   # matcher exceptions since mapd_manager started
    holdDistance @12 :Float32;            # m travelled since the last confident fix while dead reckoning
    mode @13 :UInt8;                      # SpeedLimitNswZones: 1 log only, 2 live
    variable @14 :Bool;                   # the value comes from a Variable (gantry) zone: its static maximum
    confidence @15 :Float32;              # 0..1
    hypotheses @16 :UInt8;                # dead-reckoning path hypotheses still alive
  }
}

struct ModelDataV2SP @0xa1680744031fdb2d {
  laneTurnDirection @0 :TurnDirection;
  leftLaneChangeEdgeBlock @1 :Bool;
  rightLaneChangeEdgeBlock @2 :Bool;
  blendfulCurvature @3 :Float32;
  blendfulTrust @4 :Float32;
  modelCurvature @5 :Float32;
  blendfulGoingAround @6 :Bool;
  blendfulLeftProb @7 :Float32;
  blendfulRightProb @8 :Float32;
  blendfulLaneWidth @9 :Float32;
  # FORK(HUD): DesireHelper.nudge_refused - a nudge toward the blinker that would have started the lane change but for
  # a block (road edge or blind spot), held until the wheel is let go: its rising edge is one refused nudge. Read by
  # selfdrived (sunnypilot/selfdrive/selfdrived/lane_block_alert.py) and the comma 4 HUD (hud_lane_block.py).
  # sync1207: was @3 before sync1207; upstream took @3-@9 (blendful*), so it moved to the next free ordinal. Routes
  # recorded before sync1207 carry it at @3, which now decodes as blendfulCurvature: pick the schema by the route's commit.
  laneChangeNudgeRefused @10 :Bool;

  enum TurnDirection {
    none @0;
    turnLeft @1;
    turnRight @2;
  }
}

struct GpsLocationSP @0xcb9fd56c7057593a {
  latitude @0 :Float64;
  longitude @1 :Float64;
  speed @2 :Float32;
  bearingDeg @3 :Float32;
  horizontalAccuracy @4 :Float32;  # m
  bearingAccuracyDeg @5 :Float32;
  hasFix @6 :Bool;
  gpsOK @7 :Bool;  # a raw fix arrived in the last 2 s
  fused @8 :Bool;  # false while passing the raw fix through
}

# FORK(BENDS): ease off for bends the EPS can't hold (sunnypilot/selfdrive/controls/lib/smart_cruise_control/bend_ease.py).
# plannerd publishes it as customReserved11 every planner frame on HONDA_ELESYS only.
# Reading a shadow log: 'would slow the car' is limiting AND aTarget < 0; the size of the cut is vStart - vGoal (an upper
# bound - what it would really reach needs the closed-loop replay), not the minimum of vTarget.
struct CustomReserved11 @0xc2243c65e0340384 {
  mode @0 :UInt8;            # BendEaseMode: 0 off, 1 shadow (computes and logs, changes nothing), 2 live
  active @1 :Bool;           # an episode is running: a bend of 1.0 m/s^2 or more ahead at today's speed
  vTarget @2 :Float32;       # m/s: the speed it sets (live) or would set (shadow) this frame; 0 when none. Never under
                             # vEgo - 0.6, so in shadow, where the car does not slow, it stays near vEgo - 0.6: see vGoal
  predLatAccel @3 :Float32;  # m/s^2: the bend ahead at today's speed (vEgo^2 x the plan's largest curvature)
  vBend @4 :Float32;         # m/s: the speed that takes the tightest point at 1.1 m/s^2 (0: no curvature)
  distance @5 :Float32;      # m: how far ahead the point that sets the brake curve is
  aTarget @6 :Float32;       # m/s^2: the accel vTarget implies (vTarget - vEgo, from -1.2), before the planner's jerk limit
  limiting @7 :Bool;         # vTarget is under the planner's chosen target: it took over (live) or would have (shadow).
                             # Also when only the 0.5 m/s^2 accel cap binds (aTarget >= 0), which holds the accel, not slows
  reason @8 :UInt8;          # bend_ease.Reason: 0 off, 1 idle, 2 active, 3 gas, 4 not steering, 5 long off, 6 slow, 7 lane change
  vStart @9 :Float32;        # m/s: the speed the episode began at (or the driver left it at); 0 outside one
  vGoal @10 :Float32;        # m/s: where vTarget is heading - the held brake curve within the episode's bounds (55 km/h,
                             # vStart - 15 km/h), without the per-frame vEgo - 0.6 / + 0.5 limits; 0 when there is no target
}

# FORK(NSW-CAMERAS): the next fixed speed / red-light / school-zone camera ahead on the road, from the OpenStreetMap
# camera layer of the NSW speed-zone index (sunnypilot/mapd/nsw_zones/cameras.py; matcher.camera_ahead). Published by
# mapd (live_map_data/nsw_map_data.py) once a second as customReserved12 while SpeedLimitNswZones is not 0; drawn by the
# comma 4 HUD as 'camera (map)' (HudCameraAlerts). DISPLAY ONLY: nothing reads it to change the car's speed.
struct CustomReserved12 @0x9ccdc8676701b412 {
  state @0 :UInt8;            # 0 no camera layer / zones off / no data, 1 none ahead, 2 camera ahead, 3 held (a short gap)
  kind @1 :UInt8;             # 0 none, 1 speed, 2 red light (incl. red-light speed), 3 school zone (cameras.KIND_*)
  distance @2 :Float32;       # m along the road to it; 0 when none
  osmId @3 :Int64;            # the camera's OpenStreetMap node id; 0 when none
  directionKnown @4 :Bool;    # the map says which traffic it checks (else it is taken to check both directions)
  deadReckoning @5 :Bool;     # found along the dead-reckoned path (GPS lost, e.g. a tunnel)
  cameras @6 :UInt32;         # cameras in the loaded layer; 0 = the installed index has no camera layer
  osmDate @7 :Text;           # the OSM data timestamp of the layer, e.g. 2026-10-24T01:59:36Z; "" none
  reason @8 :Text;            # why none was found ('found' otherwise), for the logs
}

# FORK(LEAD-BRAKE): the lead brake assist (sunnypilot/selfdrive/controls/lib/lead_brake_assist.py), published by plannerd
# on HONDA_ELESYS with openpilot longitudinal, stock ACC mode off and LeadBrakeAssistMode 1 or 2: on every plan where the
# assist is active, has a raw decel under its threshold or an episode open, and once a second (all of them in the qlog).
# Kept under the reserved name: the struct and the Event field stay CustomReserved13 / customReserved13.
struct CustomReserved13 @0xcd96dafb67a082d0 {
  mode @0 :UInt8;             # LeadBrakeAssistMode: 1 shadow (computes and logs, changes nothing), 2 live
  active @1 :Bool;            # the projection differs from radarState's leadOne this frame (moves its 4 s speed >= 0.05 m/s)
  reason @2 :UInt8;           # bit 0: the raw radar speed's decel (henryopen); bit 1: the tau attack (CarrotPilot)
  blocked @3 :UInt8;          # why a raw decel under the threshold did not count (lead_brake_assist.BLOCK_*)
  trackId @4 :Int32;          # leadOne's radarTrackId (-1 vision, <= -2 held: never projected)
  aLeadK @5 :Float32;         # radarState leadOne aLeadK (radard's Kalman estimate)
  aLeadTau @6 :Float32;       # radarState leadOne aLeadTau
  aRaw @7 :Float32;           # the lead's raw-speed slope over its last radar samples (counted or not), m/s^2
  jLead @8 :Float32;          # the lead's jerk estimate, m/s^3
  aLeadProj @9 :Float32;      # the projected aLeadK: given to the MPC (mode 2) / that would be (mode 1)
  aLeadTauProj @10 :Float32;  # the projected aLeadTau
  aTarget @11 :Float32;       # longitudinalPlan.aTarget as published
  aTargetBase @12 :Float32;   # the plan before the re-entry ramp without the projection
  aTargetAssist @13 :Float32; # ... with it (mode 1: a second MPC solve from the planner's warm start, only while active)
  fcwBase @14 :Bool;          # the MPC's FCW without the projection
  fcwAssist @15 :Bool;        # ... with it
  compared @16 :Bool;         # the second solve ran and converged this frame
  episodes @17 :UInt16;       # episodes (runs of active frames) so far this drive
  skipped @18 :Bool;          # the second solve was not run: another layer changed the MPC's candidate after its solve
  aCamera @19 :Float32;       # the camera's lead accel (modelV2 leadsV3[0].a[0]; NaN without a camera lead at prob 0.5)
  camera @20 :Bool;           # the camera saw this lead slowing in the last 0.3 s (else a raw decel needs 2 samples in a row)
}

# FORK(HONDA_ACCORD_9G_AU): brake320, this car's brake ceiling (opendbc/sunnypilot/car/honda/brake_ceiling.py). card sends
# it at 1 Hz and on any change of the ceiling or the fallback, only on HONDA_ACCORD_9G_AU with openpilot longitudinal
# (panda's max_brake 320); every other car sends none. Kept under its reserved name: service customReserved14.
struct CustomReserved14 @0xb057204d7deadf3f {
  allowedCounts @0 :UInt16;            # panda's max_brake on this drive, from the safety param: 320
  ceilingCounts @1 :UInt16;            # the CarController's ceiling now: 320, or 255 after the VSA fallback - and, push20,
                                       # while the driver's confirmed VSA OFF switch holds it (vsaFallback stays False)
  vsaFallback @2 :Bool;                # latched: any VSA / ABS / brake fault or warning seen this drive
  vsaFallbackReason @3 :Text;          # what latched it, '+'-joined: vsaFault, vsaStoredFault, accFaulted, espDisabled,
                                       # vsaMonitorError (or error)
  vsaFallbackFrame @4 :UInt32;         # the CarState frame (100 Hz from card's start) it latched on; 0 if it has not
  maxCountsLastSecond @5 :UInt16;      # the highest COMPUTER_BRAKE sent in the last full second
  sendsAbove255LastSecond @6 :UInt16;  # 0x1FA sends above 255 in that second (50 Hz)
  maxCountsDrive @7 :UInt16;           # the highest COMPUTER_BRAKE sent this drive
  sendsAbove255Drive @8 :UInt32;       # 0x1FA sends above 255 this drive
}

# FORK(CLOSE-FOLLOW): close follow in queues (sunnypilot/selfdrive/controls/lib/close_follow.py; push13 shadow,
# release13 live). plannerd publishes it as customReserved15 once per plan (20 Hz) on HONDA_ELESYS with openpilot
# longitudinal: mode 2 (live) while the user's CloseFollow switch is on, 1 (shadow) while it is off. In shadow every value
# is what close follow WOULD do; the plan, the accel sent, the HUD and every CAN frame are as without it. The name stays
# CustomReserved15 so the service keeps its name.
# sync1207: was customReserved10 (struct CustomReserved10 @0xcb9fd56c7057593a, Event @136) before sync1207. Upstream took
# that id and slot for GpsLocationSP, so close follow moved to the free CustomReserved15 (Event @141). Routes recorded
# before sync1207 carry close follow at @136, which now decodes as gpsLocationSP: pick the schema by the route's commit.
struct CustomReserved15 @0xbd443b539493bc68 {
  mode @0 :UInt8;                    # 1 shadow (the CloseFollow switch off), 2 live (on)
  requested @1 :Bool;                # the on-switch (close_follow.CloseFollowSwitch); off at every disengage
  active @2 :Bool;                   # close follow shapes (would shape) the plan: gapActive or lift > 0
  gapActive @3 :Bool;                # gapAuthority > 0 and speedWeight > 0
  gapInhibit @4 :CloseFollowInhibit; # why the closer gap is out (none while it is in, hold while it waits)
  gapAuthority @5 :Float32;          # 0..1: 0 at once on any trip, back up at 0.5/s after a 1 s clean hold
  speedWeight @6 :Float32;           # 1 while tFollow is under the personality's, 0 from the hand-back (release13;
                                     # push13: 1 up to 18 km/h, 0 from 35). The hand-back resets gapAuthority (review)
  tFollow @7 :Float32;               # s, the close-follow MPC's follow time: release13's safe limit at scheduleSpeed,
                                     # 0.5 at a stop .. 1.8 at 22 km/h, never more than 1 m of gap under the
                                     # personality's (review; 0.85 m since round 3) and never above it
  tFollowPersonality @8 :Float32;    # s, the selected personality's (what the plan's own MPC uses)
  jerkFactor @9 :Float32;            # the close-follow MPC's jerk factor
  desiredGap @10 :Float32;           # m, the gap the close-follow MPC settles at behind leadOne
  desiredGapPersonality @11 :Float32; # m, the same with the personality's follow time
  dRel @12 :Float32;                 # m, leadOne's distance (0 without a real lead)
  vLead @13 :Float32;                # m/s, leadOne's speed
  aLead @14 :Float32;                # m/s^2, the hardest-braking real lead's aLeadK (0 without one)
  mpcSolved @15 :Bool;               # the close-follow MPC ran this plan
  mpcCrash @16 :Bool;                # its crash flag (crash_cnt > 2), a trip
  aMpc @17 :Float32;                 # m/s^2, the plan's own MPC candidate (push12's)
  aMpcClose @18 :Float32;            # m/s^2, the MPC candidate with close follow (blended by gapAuthority)
  aModel @19 :Float32;               # m/s^2, the model's e2e accel
  aModelLifted @20 :Float32;         # m/s^2, the e2e candidate after the lift
  lift @21 :Float32;                 # m/s^2, aModelLifted - aModel: never past min(aMpcClose, cruise)
  liftInhibit @22 :CloseFollowInhibit;
  liftAuthority @23 :Float32;
  liftWeight @24 :Float32;           # gap excess x speed (release13: in over 9 -> 12.6 km/h, zero from the hand-back)
  liftGain @25 :Float32;             # fades the lift as the model starts braking
  gapExcess @26 :Float32;            # m, the real leads' distance beyond the close-follow MPC's gap (the lower one)
  isE2e @27 :Bool;                   # the plan has an e2e candidate (experimental mode)
  aTarget @28 :Float32;              # m/s^2, the plan's min() this frame (push12's, before the re-entry ramp)
  aTargetClose @29 :Float32;         # m/s^2, the min() with close follow's candidates
  sourceClose @30 :UInt8;            # LongitudinalPlanSource of that min()
  mpcSolveTime @31 :Float32;         # s, the close-follow MPC's own solve this plan (acados time_tot, as
                                     # longitudinalPlan.solverExecutionTime); 0 when it did not run
  stepTime @32 :Float32;             # s, wall time of all of close follow this plan (its MPC, the lift, the min()). In
                                     # shadow it runs after longitudinalPlan is sent, so it never delays the plan
  # release13
  switchOn @33 :Bool;                # the user's CloseFollow switch as last read (every 3 s and at every engage)
  live @34 :Bool;                    # close follow shapes the plan this frame (mode 2)
  tightening @35 :Bool;              # live, engaged AND following closer this frame: raised >= 0.02 m/s^2 - the comma 4's
                                     # right-rail cue (release13 review; it was: the gap in and >= 0.5 m shorter, or the
                                     # lift >= 0.02 - now gapCloser)
  pitchFiltered @36 :Float32;        # rad, carControl.orientationNED pitch filtered over 1 s (nose-up positive; 0 unknown)
  ttc @37 :Float32;                  # s, leadOne's time to collision while closing faster than 0.5 m/s; -1 otherwise
  hardBrakeHold @38 :Float32;        # s left of the hard-braking lead's hold (3 s)
  # release13 review
  raised @39 :Float32;               # m/s^2, what close follow does to the plan: aTargetClose - the min() of the plan's own
                                     # candidates (aMpc, cruise, aModel); 0 while it is out, in shadow what it would
  gapCloser @40 :Bool;               # the gap in and >= 0.5 m shorter than the personality's (release13's first
                                     # 'tightening': the target is closer, the plan may still be the model's or cruise)
  scheduleSpeed @41 :Float32;        # m/s, where the schedule was read: max(vEgo, vLead + 2 s x (aLeadK - 0.3)+)
  # release13 round 2 (the verification): the real gap, the pull-away
  realDeficit @42 :Float32;          # m, the personality's own desired gap (long_mpc's, at vEgo and vLead) minus leadOne's
                                     # radar gap, filtered over 0.5 s; 0 without a real lead
  realWeight @43 :Float32;           # 1 up to 0.55 m of realDeficit, 0 from 0.8 m (round 3; 0.65 / 0.9 in round 2):
                                     # what close follow may still raise
  pullAway @44 :Bool;                # leadOne's aLeadK over 0.3 m/s^2 for 0.5 s: no new tightening, the gap fades out
  # push14 (four dash bars, distance_bars.py)
  oneBar @45 :Bool;                  # the dash's 1-bar mode as plannerd read it this plan (selfdriveStateSP.
                                     # closeFollowOneBar): live needs it AND switchOn; false on a route from before push14

  enum CloseFollowInhibit {
    none @0;
    hold @1;           # clean, waiting out the hold before rising
    notRequested @2;   # the on-switch is off
    inactive @3;       # openpilot longitudinal is not engaged
    speed @4;          # above the fade (CF_FADE_KPH) or the lift's band; the gap: also from the hand-back on (review)
                       # and, since round 2, under 3.6 km/h (it fades in over 3.6-7.2 km/h)
    noLead @5;         # no lead, or only a held lead (radard's clutter guard)
    leadUncertain @6;  # modelProb under 0.8
    visionLead @7;     # not a radar lead (the gap: above 2 m/s; the lift: always)
    leadSlow @8;       # lift only: a lead under 2.5 m/s (push13: 5 m/s)
    leadBraking @9;    # a real lead's aLeadK under -0.5, or leadOne's own speed falling faster over the last
                       # 0.5 s with aLeadK under 0 (lift: or the model's lead forecast slowing)
    leadChanged @10;   # a new car (distance jump or a radar track swap - the gap too since round 2)
    fcw @11;           # the planner's FCW, close follow's own crash flag, or the car's FCW/AEB: the gap and the
                       # lift both stay out 5 s (FCW_HOLD_S), then their own holds
    driver @12;        # gas or brake pressed
    forceDecel @13;
    hardBrake @14;     # lift only: the model's hard-brake flag
    stop @15;          # lift only: the model stopping or its plan dipping under 2 m/s
    modelBraking @16;  # lift only: the model asking under -0.5 m/s^2
    planSlowing @17;   # lift only: the model's plan losing 1 m/s within 5 s
    lateral @18;       # lift only: over 1.0 m/s^2 of lateral accel now or on the plan
    coast @19;         # lift only: the planner does not allow throttle
    laneChange @20;    # lift only
    notE2e @21;        # lift only: no e2e candidate (chill, DEC in ACC)
    invalid @22;       # non-finite inputs
    leadHardBrake @23; # release13: a lead braking hard (its own speed over 0.5 s under -2.0, or aLeadK under -1.5),
                       # now or in the 3 s after: the gap and the lift both out
    downhill @24;      # release13: the filtered pitch under -0.03 (steeper than 3 % downhill)
    closing @25;       # release13: leadOne's time to collision under 3 s, closing faster than 0.5 m/s
    realGap @26;       # round 2, the gap only: in by its guard, but the radar gap is 0.8 m (0.9 in round 2) under the
                       # personality's own desired gap (about 1 m under the gap push12 keeps): nothing raised
    pullAway @27;      # round 2: the queue pulls away (aLeadK over 0.3 for 0.5 s): the gap and the lift fade out
  }
}

struct CustomReserved16 @0xfc6241ed8877b611 {
}

struct CustomReserved17 @0xa30662f84033036c {
}

struct CustomReserved18 @0xc86a3d38d13eb3ef {
}

struct CustomReserved19 @0xa4f1eb3323f5f582 {
}
