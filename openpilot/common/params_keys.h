#pragma once

#include <string>
#include <unordered_map>

#include "openpilot/cereal/gen/cpp/log.capnp.h"

inline static std::unordered_map<std::string, ParamKeyAttributes> keys = {
    {"AccessToken", {CLEAR_ON_MANAGER_START | DONT_LOG, STRING}},
    {"AdbEnabled", {PERSISTENT | BACKUP, BOOL}},
    {"AlwaysOnDM", {PERSISTENT | BACKUP, BOOL}},
    {"AlwaysOnDMLock", {PERSISTENT, BOOL}},
    {"ApiCache_FirehoseStats", {PERSISTENT, JSON}},
    {"AssistNowToken", {PERSISTENT, STRING}},
    {"AthenadPid", {PERSISTENT, INT}},
    {"AthenadUploadQueue", {PERSISTENT, JSON}},
    {"AthenadRecentlyViewedRoutes", {PERSISTENT, STRING}},
    {"BootCount", {PERSISTENT, INT}},
    {"CalibrationParams", {PERSISTENT, BYTES}},
    {"CameraDebugExpGain", {CLEAR_ON_MANAGER_START, STRING}},
    {"CameraDebugExpTime", {CLEAR_ON_MANAGER_START, STRING}},
    {"CarBatteryCapacity", {PERSISTENT, INT}},
    {"CarParams", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, BYTES}},
    {"CarParamsCache", {CLEAR_ON_MANAGER_START, BYTES}},
    {"CarParamsPersistent", {PERSISTENT, BYTES}},
    {"CarParamsPrevRoute", {PERSISTENT, BYTES}},
    {"CompletedTrainingVersion", {PERSISTENT, STRING, "0"}},
    {"ControlsReady", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"CurrentBootlog", {PERSISTENT, STRING}},
    {"CurrentRoute", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, STRING}},
    {"DisableDriverCameraIR", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, BOOL}},
    {"DisableLogging", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, BOOL}},
    {"DisablePowerDown", {PERSISTENT | BACKUP, BOOL}},
    {"DisableUpdates", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"DisengageOnAccelerator", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"DongleId", {PERSISTENT, STRING}},
    {"DoReboot", {CLEAR_ON_MANAGER_START, BOOL}},
    {"DoShutdown", {CLEAR_ON_MANAGER_START, BOOL}},
    {"DoUninstall", {CLEAR_ON_MANAGER_START, BOOL}},
    {"DriverTooDistracted", {CLEAR_ON_MANAGER_START | CLEAR_ON_IGNITION_ON, BOOL}},
    {"DriverLockoutCount", {CLEAR_ON_MANAGER_START | CLEAR_ON_IGNITION_ON, INT, "0"}},
    {"AlphaLongitudinalEnabled", {PERSISTENT | DEVELOPMENT_ONLY | BACKUP, BOOL}},
    {"FirmwareQueryDone", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"ForcePowerDown", {PERSISTENT, BOOL}},
    {"GitBranch", {PERSISTENT, STRING}},
    {"GitCommit", {PERSISTENT, STRING}},
    {"GitCommitDate", {PERSISTENT, STRING}},
    {"GitDiff", {PERSISTENT, STRING}},
    {"GithubSshKeys", {PERSISTENT | BACKUP, STRING}},
    {"GithubUsername", {PERSISTENT | BACKUP, STRING}},
    {"GitRemote", {PERSISTENT, STRING}},
    {"GsmApn", {PERSISTENT | BACKUP, STRING}},
    {"GsmMetered", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"GsmRoaming", {PERSISTENT | BACKUP, BOOL}},
    {"HardwareSerial", {PERSISTENT, STRING}},
    {"HasAcceptedTerms", {PERSISTENT, STRING, "0"}},
    {"InstallDate", {PERSISTENT, TIME}},
    {"IsDriverViewEnabled", {CLEAR_ON_MANAGER_START, BOOL}},
    {"IsEngaged", {PERSISTENT, BOOL}},
    {"IsLdwEnabled", {PERSISTENT | BACKUP, BOOL}},
    {"IsLiveStreaming", {CLEAR_ON_MANAGER_START | CLEAR_ON_IGNITION_ON, BOOL}},
    {"IsMetric", {PERSISTENT | BACKUP, BOOL}},
    {"IsOffroad", {CLEAR_ON_MANAGER_START, BOOL}},
    {"IsRhdDetected", {PERSISTENT, BOOL}},
    {"IsReleaseBranch", {CLEAR_ON_MANAGER_START, BOOL}},
    {"IsTestedBranch", {CLEAR_ON_MANAGER_START, BOOL}},
    {"JoystickDebugMode", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"LanguageSetting", {PERSISTENT | BACKUP, STRING, "en"}},
    {"LastAthenaPingTime", {CLEAR_ON_MANAGER_START, INT}},
    {"LastGPSPosition", {PERSISTENT, BYTES}},
    {"LastManagerExitReason", {CLEAR_ON_MANAGER_START, STRING}},
    {"LastOffroadStatusPacket", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, JSON}},
    {"LastAgnosPowerMonitorShutdown", {CLEAR_ON_MANAGER_START, STRING}},
    {"LastPowerDropDetected", {CLEAR_ON_MANAGER_START, STRING}},
    {"LastUpdateException", {CLEAR_ON_MANAGER_START, STRING}},
    {"LastUpdateRouteCount", {PERSISTENT, INT, "0"}},
    {"LastUpdateTime", {PERSISTENT, TIME}},
    {"LastUpdateUptimeOnroad", {PERSISTENT, FLOAT, "0.0"}},
    {"LiveDelay", {PERSISTENT | BACKUP, BYTES}},
    {"LiveParameters", {PERSISTENT, JSON}},
    {"LiveParametersV2", {PERSISTENT, BYTES}},
    {"LivestreamEncoderBitrate", {CLEAR_ON_MANAGER_START | DONT_LOG, INT}},
    {"LivestreamRequestKeyframe", {CLEAR_ON_MANAGER_START | DONT_LOG, BOOL}},
    {"LiveTorqueParameters", {PERSISTENT | DONT_LOG, BYTES}},
    {"LocationFilterInitialState", {PERSISTENT, BYTES}},
    {"LateralManeuverMode", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"LongitudinalManeuverMode", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"LongitudinalPersonality", {PERSISTENT | BACKUP, INT, std::to_string(static_cast<int>(cereal::LongitudinalPersonality::STANDARD))}},
    {"NetworkMetered", {PERSISTENT | BACKUP, BOOL}},
    {"ObdMultiplexingChanged", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"ObdMultiplexingEnabled", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"Offroad_CarUnrecognized", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_ChestnutBranch", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_ChestnutNotDetected", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_ChestnutOverheated", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_ChestnutPcieUnavailable", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_ChestnutUncompiled", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_ChestnutUpdateFailed", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_ChestnutUsbSlow", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_ConnectivityNeeded", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_ConnectivityNeededPrompt", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_ExcessiveActuation", {PERSISTENT, JSON}},
    {"Offroad_Recalibration", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"Offroad_TemperatureTooHigh", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_UnregisteredHardware", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_UpdateFailed", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_DriverMonitoringUncertain", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, JSON}},
    {"OnroadCycleRequested", {CLEAR_ON_MANAGER_START, BOOL}},
    {"OpenpilotEnabledToggle", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"PandaHeartbeatLost", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"PrimeType", {PERSISTENT, INT}},
    {"RecordAudio", {PERSISTENT | BACKUP, BOOL}},
    {"RecordFront", {PERSISTENT | BACKUP, BOOL}},
    {"RecordFrontLock", {PERSISTENT, BOOL}},  // for the internal fleet
    {"SecOCKey", {PERSISTENT | DONT_LOG | BACKUP, STRING}},
    {"Notifications", {PERSISTENT, JSON}},
    {"ShowDebugInfo", {PERSISTENT, BOOL}},
    {"RouteCount", {PERSISTENT, INT, "0"}},
    {"SnoozeUpdate", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"SshEnabled", {PERSISTENT | BACKUP, BOOL}},
    {"TermsVersion", {PERSISTENT, STRING}},
    {"TorqueBar", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"TrainingVersion", {PERSISTENT, STRING}},
    {"UbloxAvailable", {PERSISTENT, BOOL}},
    {"UpdateAvailable", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, BOOL}},
    {"UpdateFailedCount", {CLEAR_ON_MANAGER_START, INT}},
    {"UpdaterAvailableBranches", {PERSISTENT, STRING}},
    {"UpdaterCurrentDescription", {CLEAR_ON_MANAGER_START, STRING}},
    {"UpdaterCurrentReleaseNotes", {CLEAR_ON_MANAGER_START, BYTES}},
    // FORK(UPDATER): {"phase": "code"|"checkout"|"os", "pct": 0-100 or null} while updated downloads.
    // Written by sunnypilot/system/updated/download_progress.py, shown on the comma 4's software page.
    {"UpdaterDownloadProgress", {CLEAR_ON_MANAGER_START, JSON}},
    {"UpdaterFetchAvailable", {CLEAR_ON_MANAGER_START, BOOL}},
    {"UpdaterNewDescription", {CLEAR_ON_MANAGER_START, STRING}},
    {"UpdaterNewReleaseNotes", {CLEAR_ON_MANAGER_START, BYTES}},
    {"UpdaterState", {CLEAR_ON_MANAGER_START, STRING}},
    {"UpdaterTargetBranch", {CLEAR_ON_MANAGER_START, STRING}},
    {"UpdaterLastFetchTime", {PERSISTENT, TIME}},
    {"UptimeOffroad", {PERSISTENT, FLOAT, "0.0"}},
    {"UptimeOnroad", {PERSISTENT, FLOAT, "0.0"}},
    {"ChestnutActive", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION | CLEAR_ON_IGNITION_ON, BOOL}},
    {"ChestnutLoading", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION | CLEAR_ON_IGNITION_ON, BOOL}},
    {"ChestnutRetry", {CLEAR_ON_MANAGER_START | CLEAR_ON_IGNITION_ON, BOOL}},
    {"InitialCruiseSpeedKph", {PERSISTENT, INT, "40"}},
    {"NavDestination", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, JSON}},
    {"NavigationEnabled", {PERSISTENT, BOOL, "0"}},
    {"Offroad_ChestnutModelError", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_Pairing", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_UploadsIgnored", {CLEAR_ON_MANAGER_START, JSON}},
    {"PairingEmail", {PERSISTENT, STRING}},
    {"PairingProvider", {PERSISTENT, STRING}},
    {"Version", {PERSISTENT, STRING}},

    // --- sunnypilot params --- //
    {"ApiCache_DriveStats", {PERSISTENT, JSON}},
    {"AutoLaneChangeBsmDelay", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"AutoLaneChangeTimer", {PERSISTENT | BACKUP, INT, "0"}},
    {"BlinkerLateralReengageDelay", {PERSISTENT | BACKUP, INT, "0"}},  // seconds
    {"BlinkerMinLateralControlSpeed", {PERSISTENT | BACKUP, INT, "20"}},  // MPH or km/h
    {"BlinkerPauseLateralControl", {PERSISTENT | BACKUP, INT, "0"}},
    {"Brightness", {PERSISTENT | BACKUP, INT, "0"}},
    {"CarList", {PERSISTENT, JSON}},
    {"CarParamsSP", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, BYTES}},
    {"CarParamsSPCache", {CLEAR_ON_MANAGER_START, BYTES}},
    {"CarParamsSPPersistent", {PERSISTENT, BYTES}},
    {"CarPlatformBundle", {PERSISTENT | BACKUP, JSON}},
    {"ChevronInfo", {PERSISTENT | BACKUP, INT, "4"}},
    // FORK(CLOSE-FOLLOW): close follow in queues (close_follow.py, HONDA_ELESYS with openpilot longitudinal), the user's
    // switch (comma 4 Settings > driving 'close follow at 1 bar', sunnylink Vehicle > Honda): on (the default) live - since push14
    // only in the dash's 1-bar mode (CloseFollowOneBar) - off shadow, computed and logged as customReserved15, the plan
    // untouched. plannerd re-reads it every 3 s and at every engage, selfdrived every 0.1 s. Replaces push13's
    // CloseFollowMode (0/1/2, never set by any UI), which is no longer registered.
    {"CloseFollow", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(CLOSE-FOLLOW) push14: the Elesys Accord's four dash bars (distance_bars.py) - the 1-bar mode (aggressive with
    // close follow live) as the steering wheel's distance button left it; it counts only with CloseFollow on and the
    // personality aggressive. Set only by a press (selfdrived), cleared by a press or by a personality picked in a
    // setting (the comma 4's page, sunnylink's app or a backup restore), never written from a loop; persists across
    // drives like LongitudinalPersonality. Deliberately not BACKUP (and blocked in sunnylinkd): a restore must never
    // turn close follow live. Default off: after the update the button's next step from 2 bars (aggressive) is 1 bar.
    {"CloseFollowOneBar", {PERSISTENT, BOOL, "0"}},
    {"CompletedSunnylinkConsentVersion", {PERSISTENT, STRING, "0"}},
    {"CustomAccIncrementsEnabled", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"CustomAccLongPressIncrement", {PERSISTENT | BACKUP, INT, "5"}},
    {"CustomAccShortPressIncrement", {PERSISTENT | BACKUP, INT, "1"}},
    {"DeviceBootMode", {PERSISTENT | BACKUP, INT, "0"}},
    {"DevUIInfo", {PERSISTENT | BACKUP, INT, "0"}},
    {"EnableCopyparty", {PERSISTENT | BACKUP, BOOL}},
    {"EnableGithubRunner", {PERSISTENT | BACKUP, BOOL}},
    {"GreenLightAlert", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"HasAcceptedTermsSP", {PERSISTENT, STRING, "0"}},
    {"HideVEgoUI", {PERSISTENT | BACKUP, BOOL, "0"}},
    // Honda Nidec dynamic (self-learning) longitudinal tuning.
    // Toggles are BACKUP (they are settings); the learned values are PERSISTENT
    // only -- they are per-car state that changes every 60 s, so backing them up
    // would keep a sunnylink backup permanently dirty and could restore a tune
    // learned on different hardware.
    // FORK(HONDA_ELESYS): HondaDynPedalGain0-5 and HondaDynWindFactor were retired in 2026-10 with
    // the learners that wrote them; a device that had them keeps the files, unread. HondaDynModeSec*
    // are running totals of engaged seconds per drive mode (D/ECON/S), counters rather than tune.
    {"HondaDynamicTuningEnabled", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"HondaDynBrakeGain", {PERSISTENT, FLOAT, "0.0"}},
    {"HondaDynModeSecD", {PERSISTENT, FLOAT, "0.0"}},
    {"HondaDynModeSecECON", {PERSISTENT, FLOAT, "0.0"}},
    {"HondaDynModeSecS", {PERSISTENT, FLOAT, "0.0"}},
    // FORK(HONDA_ELESYS): the gas law. 1 = v2, the measured pedal response; 0 = v1, the law before it.
    // A setting, so BACKUP; read once at ignition (elesys_gas.py).
    {"HondaElesysGasLawV2", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HONDA_ACCORD_9G_AU): the brake pump rule (1 = C1b, "Quiet pump at stops"; 0 = v5, the rule before it). A
    // setting, so BACKUP; read once at ignition by opendbc's _initialize_honda, openpilot longitudinal only, into
    // CarParamsSP.flags (ELESYS_PUMP_C1B). HondaElesysPumpC1b is a NEW key so that C1b starts on even where the owner had
    // switched the retired rule C1 off. Two retired keys are no longer registered - C1's HondaElesysPumpV6 (2026-10-05/06)
    // and brake law v2's HondaElesysBrakeLawV2 (2026-10-05 to 2026-10-09): a device keeps the file, unread, and a
    // sunnylink restore skips it.
    {"HondaElesysPumpC1b", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HONDA_ACCORD_9G_AU): a trial, off by default: in about the last half second of a firm stop the brake comes down a
    // little while the wheels still turn (opendbc elesys_stop.py, LET GO). Less brake than without it, so only a 1 turns it on.
    // A setting, so BACKUP; read once at ignition by opendbc's _initialize_honda, openpilot longitudinal only, into
    // CarParamsSP.flags (ELESYS_SOFT_LET_GO).
    {"HondaElesysSoftLetGo", {PERSISTENT | BACKUP, BOOL, "0"}},
    // FORK(HONDA_ACCORD_9G_AU): stock ACC mode - the car's ACC does gas and brake, openpilot steers only. Read once at
    // ignition (opendbc _initialize_honda). Not BACKUP: a sunnylink restore must never turn it on behind the driver's
    // back. HondaElesysStockAccSaved holds the longitudinal settings sunnypilot deletes while openpilot long is off,
    // from the first stock-mode start until they are put back (sunnypilot/selfdrive/car/honda_stock_acc.py).
    {"HondaElesysStockAcc", {PERSISTENT, BOOL, "0"}},
    {"HondaElesysStockAccSaved", {PERSISTENT, JSON}},
    // FORK(HONDA_ACCORD_9G_AU) sync1207 D4: upstream's personality-based accel boost on the e2e candidate, off on the
    // Elesys Accord unless this is set (longitudinal_planner.elesys_accel_boost_off; read once when the planner is built).
    // Other cars always run upstream's boost. A setting, so BACKUP.
    {"ElesysAccelBoost", {PERSISTENT | BACKUP, BOOL, "0"}},
    // FORK(HONDA_ACCORD_9G_AU): keep the set speed on a free road (speed_hold.py), the comma 4's Settings > driving 'hold set
    // speed' and sunnylink Vehicle > Honda. On by default: the owner asked for it, and it never holds up the brakes.
    // plannerd re-reads it every 3 s. No effect on other cars, in stock ACC mode or with ElesysAccelBoost set.
    {"ElesysSpeedHold", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HONDA_ACCORD_9G_AU) sync1207 D3 / S-A7: set once the one-shot that keeps LatControlTorqueV0 on this car has
    // written TorqueControlTune = 0.0 (after upstream's v1 migration), so a later choice in the settings sticks.
    // PERSISTENT so it survives updates and reboots; deliberately not BACKUP: it is this device's record that the step
    // ran, not a setting. Restored onto a device whose TorqueControlTune did not come with it, it would skip the step and
    // leave the car on v1 without a word; unbacked, the worst case is the step running once more and putting V0 back,
    // the decided default, which the driver can change again.
    {"ElesysTorqueV0Kept", {PERSISTENT, BOOL, "0"}},
    // FORK(HONDA_ACCORD_9G_AU) sync1223: set once the one-shot that keeps push20's 105 km/h initial set speed on this car
    // has run (car/initial_cruise.py). Not BACKUP, for the same reason as ElesysTorqueV0Kept.
    {"ElesysInitialCruiseKept", {PERSISTENT, BOOL, "0"}},
    // FORK(BENDS): ease off for bends the EPS can't hold (bend_ease.py, HONDA_ELESYS only). 0 off, 1 shadow (logs the
    // target speed it would set in customReserved11, changes nothing), 2 live. A setting, so BACKUP; plannerd reads it
    // every 3 s, so it can change on the move.
    {"BendEaseMode", {PERSISTENT | BACKUP, INT, "1"}},
    // FORK(LEAD-BRAKE): brake sooner when the lead brakes hard (lead_brake_assist.py): 0 off, 1 shadow (computes and logs in
    // customReserved13, changes nothing), 2 live (the default since 2027-01, a trial). Read once by plannerd when it starts
    // (each drive); sunnylink Vehicle > Honda. Not BACKUP: a sunnylink restore must never change it behind the driver's back.
    {"LeadBrakeAssistMode", {PERSISTENT, INT, "2"}},
    // Set once params_migration has moved this device's stored 1 (the old default, which manager had written) to 2, so a
    // later choice in the settings sticks - until an older version has run: it deletes this key, and a stored 1 moves
    // again. Not BACKUP: it says what this device has done, as ElesysTorqueV0Kept.
    {"LeadBrakeAssistModeMigrated", {PERSISTENT, STRING, "0.0"}},
    // FORK(HUD): the comma 4 HUD, one setting per piece (sunnylink Visuals > HUD). Every piece defaults on; all off, with
    // HudDistanceBars on, is the stock screen. Read by the UI at most once a second. HudApproachingLimit: the coming limit,
    // HudCurve: the curve the car slows for, both in the black side panel (hud_bar.py); HudCompact*: named normal alerts
    // small (hud_model.COMPACT_TYPES).
    {"HudApproachingLimit", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(NSW-CAMERAS): HudCameraAlerts - 'camera (map)' before a fixed speed / red-light / school-zone camera on the
    // road ahead (OSM, via the NSW zones index; customReserved12). Display only.
    {"HudCameraAlerts", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HUD): HudCloseFollow (release13) - close follow's mark bottom right, under the confidence ball, while it is
    // live and holding the closer gap (hud_close_follow.py; customReserved15)
    {"HudCloseFollow", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"HudCompactDisengage", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"HudCompactLimitPrompts", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"HudCompactTurn", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"HudCurve", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HUD): HudDistanceBars (2026-12-27) - upstream's car and distance bars in the comma 4's black side panel (mici
    // long_indicator.py). Defaults OFF, which hides them: the owner's dash shows them
    {"HudDistanceBars", {PERSISTENT | BACKUP, BOOL, "0"}},
    // FORK(HUD): HudLaneBlock (2026-10-12) - a refused lane change as a small sign on the blinker side; also read by selfdrived
    {"HudLaneBlock", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(HUD): HudRadarDots (push13, 2026-10-24) - every radar track as a dot on the comma 4's road view, a diagnostic;
    // defaults OFF (radar_dots.py)
    {"HudRadarDots", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"HudStoppedBanner", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"IntelligentCruiseButtonManagement", {PERSISTENT | BACKUP , BOOL}},
    {"InteractivityTimeout", {PERSISTENT | BACKUP, INT, "0"}},
    // EPS-LKAS gateway board. PERSISTENT because the settings page is offroad and card,
    // which writes these, is only_onroad -- without persistence the page could never show
    // anything. Paired with EpsLkasBoardSeenAt so the row can say "last seen" rather than
    // implying the value is live.
    {"EpsLkasBoardVersion", {PERSISTENT, STRING}},
    {"EpsLkasBoardBuild", {PERSISTENT, JSON}},
    {"EpsLkasBoardSeenAt", {PERSISTENT, STRING}},
    // The update request and its progress. CLEAR_ON_MANAGER_START, like DoReboot
    // and DoShutdown: a request that survived a restart would be a request nobody
    // made. The flasher also clears EpsLkasFlashRequested BEFORE it attempts
    // anything - leaving it set would have pandad's loop re-enter, the watcher
    // fire again, and the gateway that steers the car reflashed in a loop with no
    // backoff. A retry must be a fresh button press.
    {"EpsLkasFlashRequested", {CLEAR_ON_MANAGER_START, BOOL}},
    {"EpsLkasFlashProgress", {CLEAR_ON_MANAGER_START, STRING}},
    {"EpsLkasFlashState", {CLEAR_ON_MANAGER_START, STRING}},
    // The update screen (push9): the flasher's phase as JSON ({"p", "cancel", "left",
    // "pct"}) and the screen's Cancel. Cancel is read, then cleared, by the hook.
    {"EpsLkasFlashPhase", {CLEAR_ON_MANAGER_START, JSON}},
    {"EpsLkasFlashCancel", {CLEAR_ON_MANAGER_START, BOOL}},
    // PERSISTENT, unlike the three above, and deliberately: the flash happens
    // offroad with loggerd stopped, so the steering trace has to survive until
    // the next drive for card to emit it into a route. CLEAR_ON_MANAGER_START
    // would throw it away at exactly the wrong moment.
    {"EpsLkasFlashTrace", {PERSISTENT, JSON}},
    // FORK(HONDA_ACCORD_9G_AU): the KTuner incident's two "stay stock" reasons (2026-10-19). One writer each; never BACKUP.
    // DiagToolStock: card (params_thread) -> pandad (10 Hz) + selfdrived. A diagnostic tool is holding the car stock.
    // A new drive starts clean; card inherits it on a restart within the drive.
    // CarBusOffStock: pandad -> selfdrived (and pandad's own seed after a pandad restart). Latched until ignition OFF:
    // pandad removes it when it sees ignition off, the manager clears it on the next ignition-on edge.
    {"DiagToolStock", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION | CLEAR_ON_OFFROAD_TRANSITION, BOOL}},
    {"CarBusOffStock", {CLEAR_ON_MANAGER_START | CLEAR_ON_IGNITION_ON, BOOL}},
    // FORK(BRAKE-LAMP-RELAY): the BLR-v1 brake-lamp board, the EpsLkas* set's twin, one key per key and the same
    // lifetimes for the same reasons. Its OWN request param, never a shared one with a "which board" field: the
    // request itself names the board, so an update of one can never be started as an update of the other.
    // card writes the first four from params_thread (BlrBoardBuild and BlrLastDrive are dicts, never json.dumps);
    // BlrLastDrive is this drive's fault/latch summary, kept for the offroad page like the identity.
    {"BlrBoardVersion", {PERSISTENT, STRING}},
    {"BlrBoardBuild", {PERSISTENT, JSON}},
    {"BlrBoardSeenAt", {PERSISTENT, STRING}},
    {"BlrLastDrive", {PERSISTENT, JSON}},
    {"BlrFlashRequested", {CLEAR_ON_MANAGER_START, BOOL}},
    {"BlrFlashProgress", {CLEAR_ON_MANAGER_START, STRING}},
    {"BlrFlashState", {CLEAR_ON_MANAGER_START, STRING}},
    {"BlrFlashPhase", {CLEAR_ON_MANAGER_START, JSON}},
    {"BlrFlashCancel", {CLEAR_ON_MANAGER_START, BOOL}},
    {"BlrFlashTrace", {PERSISTENT, JSON}},
    {"IsDevelopmentBranch", {CLEAR_ON_MANAGER_START, BOOL}},
    {"IsReleaseSpBranch", {CLEAR_ON_MANAGER_START, BOOL}},
    {"LastGPSPositionFused", {PERSISTENT, STRING}},
    {"LeadDepartAlert", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"MaxTimeOffroad", {PERSISTENT | BACKUP, INT, "1800"}},
    {"ModelRunnerTypeCache", {CLEAR_ON_ONROAD_TRANSITION, INT}},
    {"OffroadMode", {CLEAR_ON_MANAGER_START, BOOL}},
    {"Offroad_TiciSupport", {CLEAR_ON_MANAGER_START, JSON}},
    {"OnroadScreenOffBrightness", {PERSISTENT | BACKUP, INT, "0"}},
    {"OnroadScreenOffBrightnessMigrated", {PERSISTENT | BACKUP, STRING, "0.0"}},
    {"OnroadScreenOffTimer", {PERSISTENT | BACKUP, INT, "15"}},
    {"OnroadScreenOffTimerMigrated", {PERSISTENT | BACKUP, STRING, "0.0"}},
    {"OnroadUploads", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"QuickBootToggle", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"QuietMode", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"RainbowMode", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"RoadEdgeLaneChangeEnabled", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"RocketFuel", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"ScreenSaverEnabled", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"ScreenSaverTimeout", {PERSISTENT | BACKUP, INT, "300"}},
    {"ShowAdvancedControls", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"ShowTurnSignals", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"StandstillTimer", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"TrueVEgoUI", {PERSISTENT | BACKUP, BOOL, "0"}},

    // MADS params
    {"Mads", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(LKAS-GATEWAY): the fast-wheel takeover in mads.py. On = a steering rate at or above MadsEmergencySteerRate
    // deg/s for 2 frames turns MADS off. The rate is 150, 200, 250 or 300; any other value reads as 200.
    {"MadsEmergencySteerDisable", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"MadsEmergencySteerRate", {PERSISTENT | BACKUP, INT, "200"}},
    {"MadsMainCruiseAllowed", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"MadsSteeringMode", {PERSISTENT | BACKUP, INT, "0"}},
    {"MadsUnifiedEngagementMode", {PERSISTENT | BACKUP, BOOL, "1"}},

    // Model Manager params
    {"ModelManager_ActiveBundle", {PERSISTENT, JSON}},
    {"ModelManager_ActiveBundleUSBGPU", {PERSISTENT, JSON}}, //TODO-SP: kept for migration, remove on next sync?
    {"ModelManager_ActiveBundleChestnut", {PERSISTENT, JSON}},
    {"ModelManager_ActiveJson", {CLEAR_ON_MANAGER_START, JSON}},
    {"ModelManager_ClearCache", {CLEAR_ON_MANAGER_START, BOOL}},
    {"ModelManager_DownloadRef", {CLEAR_ON_MANAGER_START | CLEAR_ON_ONROAD_TRANSITION, STRING}},
    {"ModelManager_Favs", {PERSISTENT | BACKUP, STRING}},
    {"ModelManager_LastSyncTime", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, INT, "0"}},
    {"ModelManager_LastSyncTime_Chestnut", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, INT, "0"}},
    {"ModelManager_ModelsCache", {PERSISTENT | BACKUP, JSON}},
    {"ModelManager_ModelsCache_Chestnut", {PERSISTENT | BACKUP, JSON}},

    // Neural Network Lateral Control
    {"NeuralNetworkLateralControl", {PERSISTENT | BACKUP, BOOL, "0"}},

    // sunnylink params
    {"EnableSunnylinkUploader", {PERSISTENT | BACKUP, BOOL}},
    {"LastSunnylinkPingTime", {CLEAR_ON_MANAGER_START, INT}},
    {"ParamsVersion", {PERSISTENT, INT}},
    {"SunnylinkCache_Roles", {PERSISTENT, STRING}},
    {"SunnylinkCache_Users", {PERSISTENT, STRING}},
    {"SunnylinkDongleId", {PERSISTENT, STRING}},
    {"SunnylinkdPid", {PERSISTENT, INT}},
    {"SunnylinkEnabled", {PERSISTENT, BOOL, "1"}},
    {"SunnylinkTempFault", {CLEAR_ON_MANAGER_START | CLEAR_ON_OFFROAD_TRANSITION, BOOL, "0"}},

    // Backup Manager params
    {"BackupManager_CreateBackup", {PERSISTENT, BOOL}},
    {"BackupManager_RestoreVersion", {PERSISTENT, STRING}},

    // sunnypilot car specific params
    {"HyundaiLongitudinalTuning", {PERSISTENT | BACKUP, INT, "0"}},
    {"SubaruStopAndGo", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"SubaruStopAndGoManualParkingBrake", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"TeslaCoopSteering", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"TeslaMadsScreenButton", {PERSISTENT | BACKUP, INT, "0"}},
    {"ToyotaEnhancedBsm", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"ToyotaEnforceStockLongitudinal", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"ToyotaStopAndGoHack", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"ToyotaTSS2Smooth", {PERSISTENT | BACKUP, BOOL, "0"}},

    {"BlindSpot", {PERSISTENT | BACKUP, BOOL, "0"}},

    // sunnypilot model params
    {"CameraOffset", {PERSISTENT | BACKUP, FLOAT, "0.0"}},
    {"LagdToggle", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"LagdToggleDelay", {PERSISTENT | BACKUP, FLOAT, "0.2"}},
    {"LagdValueCache", {PERSISTENT, FLOAT, "0.2"}},
    {"LaneTurnDesire", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"LaneTurnValue", {PERSISTENT | BACKUP, FLOAT, "19.0"}},
    {"Blendful", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"PlanplusControl", {PERSISTENT | BACKUP, FLOAT, "1.0"}},

    // mapd
    {"MapAdvisorySpeedLimit", {CLEAR_ON_ONROAD_TRANSITION, FLOAT}},
    {"Mapd_ClearCache", {CLEAR_ON_MANAGER_START, BOOL}},
    {"MapdVersion", {PERSISTENT, STRING}},
    {"MapSpeedLimit", {CLEAR_ON_ONROAD_TRANSITION, FLOAT, "0.0"}},
    {"NextMapSpeedLimit", {CLEAR_ON_ONROAD_TRANSITION, JSON}},
    // FORK(NSW-ZONES): the Transport for NSW speed-zone data set: weekly refresh, the update button, the installed version.
    {"NswZonesAutoUpdate", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"NswZonesUpdateCheck", {CLEAR_ON_MANAGER_START, BOOL}},
    {"NswZonesVersion", {PERSISTENT, STRING}},
    // FORK(NSW-ZONES): one line, the last check's result and time, for sunnylink's "Last NSW check". Written by the
    // downloader only when a check ends or a request is refused (never as progress). Not BACKUP: it describes this device.
    {"NswZonesStatus", {PERSISTENT, STRING}},
    {"Offroad_OSMUpdateRequired", {CLEAR_ON_MANAGER_START, JSON}},
    {"Offroad_DrivingModelReset", {PERSISTENT, JSON}},  // FORK(MODELS): the picked model was dropped; until one is picked again
    {"Offroad_NswZonesStale", {CLEAR_ON_MANAGER_START, JSON}},  // FORK(NSW-ZONES): data not checked / school calendar ending
    // FORK(SPEED-LIMIT): mapd_manager re-requests the OSM tiles once per boot when offroad, unmetered and a week old.
    {"OsmAutoUpdateWeekly", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"OsmDbUpdatesCheck", {CLEAR_ON_MANAGER_START, BOOL}},  // mapd database update happens with device ON, reset on boot
    {"OSMDownloadBounds", {PERSISTENT, STRING}},
    {"OsmDownloadedDate", {PERSISTENT, STRING, "0.0"}},
    {"OSMDownloadLocations", {PERSISTENT, JSON}},
    {"OSMDownloadProgress", {CLEAR_ON_MANAGER_START, JSON}},
    // FORK(SPEED-LIMIT): OsmDownloadedDate of the last download mapd finished; the weekly refresh measures age from it.
    {"OsmLastCompleteDate", {PERSISTENT, STRING}},
    {"OsmLocal", {PERSISTENT, BOOL}},
    {"OsmLocationName", {PERSISTENT, STRING}},
    {"OsmLocationTitle", {PERSISTENT, STRING}},
    {"OsmLocationUrl", {PERSISTENT, STRING}},
    {"OsmStateName", {PERSISTENT, STRING, "All"}},
    {"OsmStateTitle", {PERSISTENT, STRING}},
    {"OsmWayTest", {PERSISTENT, STRING}},
    {"RoadName", {CLEAR_ON_ONROAD_TRANSITION, STRING}},
    {"RoadNameToggle", {PERSISTENT | BACKUP, BOOL, "0"}},

    // Speed Limit
    // FORK(SPEED-LIMIT): hardening for untagged OSM roads and tunnels - SLA prompts only for a real new map limit,
    // a carried map limit is dropped after 10 s of 'no limit' with good GPS, the map limit is frozen while GPS is lost.
    {"SpeedLimitMapStrict", {PERSISTENT | BACKUP, BOOL, "1"}},
    // FORK(SPEED-LIMIT): limit-1227 - the dash flashes a new limit while it is being asked for (speed_limit_assist.py)
    {"SpeedLimitDashFlash", {PERSISTENT | BACKUP, BOOL, "1"}},
    {"SpeedLimitMode", {PERSISTENT | BACKUP, INT, "1"}},
    // FORK(NSW-ZONES): Transport for NSW speed zones as the map speed limit: 0 off, 1 log only (nswZone filled, the
    // published limit stays OSM), 2 live (the NSW limit is published where it matches, OSM elsewhere).
    {"SpeedLimitNswZones", {PERSISTENT | BACKUP, INT, "2"}},
    {"SpeedLimitOffsetType", {PERSISTENT | BACKUP, INT, "0"}},
    {"SpeedLimitPolicy", {PERSISTENT | BACKUP, INT, "3"}},
    {"SpeedLimitValueOffset", {PERSISTENT | BACKUP, INT, "0"}},

    // Smart Cruise Control
    {"MapTargetVelocities", {CLEAR_ON_ONROAD_TRANSITION, STRING}},
    {"SmartCruiseControlMap", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"SmartCruiseControlVision", {PERSISTENT | BACKUP, BOOL, "0"}},

    // Torque lateral control custom params
    {"CustomTorqueParams", {PERSISTENT | BACKUP , BOOL}},
    {"EnforceTorqueControl", {PERSISTENT | BACKUP, BOOL}},
    {"LateralJerkTorqueController", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"LiveTorqueParamsToggle", {PERSISTENT | BACKUP , BOOL}},
    {"LiveTorqueParamsRelaxedToggle", {PERSISTENT | BACKUP , BOOL}},
    {"TorqueControlTune", {PERSISTENT | BACKUP, FLOAT}},
    {"TorqueControlTuneMigrated", {PERSISTENT | BACKUP, STRING, "0.0"}},
    {"TorqueParamsOverrideEnabled", {PERSISTENT | BACKUP, BOOL, "0"}},
    {"TorqueParamsOverrideFriction", {PERSISTENT | BACKUP, FLOAT, "0.1"}},
    {"TorqueParamsOverrideLatAccelFactor", {PERSISTENT | BACKUP, FLOAT, "2.5"}},
};
