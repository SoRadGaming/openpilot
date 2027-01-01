# The 2026-12 upstream sync: openpilot 1.0

What this sync brought, what it does on this car, what was kept, and what the owner has to do. It follows the review in
[UPSTREAM-2026-10.md](UPSTREAM-2026-10.md); the merge recipe is in [README.md](README.md).

| | sunnypilot | opendbc |
|---|---|---|
| fork before | push20 `5371ef622` | push20 `34841713` |
| upstream merged | `4dcf9b00f` first, then `fa0c401a4` (openpilot 1.0), then `3f96baee4` (two commits that change nothing on this car) | `c9f9841e` first, then `4cae2ae0` |
| merge commits | `0675a3c4a`, `d2672eb85` | `d356eeab`, `fd551e97` |
| branch | `sync1207-merge` | `sync1207-merge` |

**State.** Merged, adapted and replayed on a PC. Pushed on 2026-12-23. Not installed and not driven yet. The panda firmware builds since the
owner's own three lines got upstream's new name ([The owner's port](#the-owners-port)).

## Changelog for the driver

**New**

* The screen after the update looks different in places: upstream draws it another way, moved the driver face, the wheel and
  the indicator into a left column, and shows a popup when the distance button changes the personality. The first build
  kept that column on the right on your car; since 2026-12-26 it is on the left, with the confidence ball top right over the
  camera picture, and since 2026-12-27 a new speed limit and the curve are shown in the middle of that column. Since 2026-12-27 a white bar across your lane shows where the driving model would stop, as
  upstream draws it but for three corrections (D9 below), and faint while openpilot does not brake for it. The indicator in the black column (the car ahead and the distance bars) is hidden unless you turn
  Car and Distance Bars on; a new limit or a curve covers it while it lasts.
* New alert sounds. A driver alert and a system alert no longer sound the same, and the critical ones are louder.
* Driver monitoring looks for sleep all the time. Expect more alerts at night or with sunglasses, and too many of them end
  openpilot for that drive.
* A new driving model, Scarab, is the default. Your WMI V12 has to be downloaded again in its new version; until then the
  car drives on Scarab and a red card says so.
* With no car ahead, it may slow to a lower set speed a little later and more gently, and in one tight corner it held the
  slow-down 2 s longer. The small boost after you press the gas (0.2 m/s² at most) is gone.
* Experimental mode is gone as a switch. openpilot always decides the speed itself now, which is how this car was already set.
* Holding the distance button steps one bar, like a press. Before, a hold switched Experimental mode.
* A lane change needs a push on the wheel that starts after openpilot is engaged.
* If the comma restarts while the car's own cruise is on, it chimes and says so. Not in your stock ACC mode.
* Settings: "toggles" is called "driving" now, and close follow and the radar dots are in it. Metric units and the two
  recording switches moved to the device page. "initial max speed" is a button of its own.
* A sleep warning also lights the dash's Steering Required lamp and chimes.
* The turn arrow over the wheel during a blocked lane change is gone.

**The same as push20 (checked by replay)**

* Every message sent to the car, given the same plan: the brake, the pedal, the steering and the radar's stand-down.
* Following a car. It brakes for the car ahead from the radar, and from the camera where the radar has nothing, as early and
  as hard as push20. openpilot 1.0 also mixes in the driving model's guess of what that car will do next. You chose radar
  only for now, so that part is off on this car.
* Red lights and stops, including the late stop you know about. That is still to be fixed, after this sync.
* The V0 steering controller, bar 4 at 1.75 s, close follow at 1 bar, the road-edge block on lane changes, the VSA OFF
  behavior, CMBS, stock ACC mode, the 105 km/h set speed when you engage, the NSW speed zones.

## Before the first drive

**Parked, ignition off, on home Wi-Fi, battery charger on if you have one.** The updater stops while the car is on, so do not
start the engine to help it. Allow an hour or more, and do not drive between the download and the install: that throws the
download away, and the software page can then say "up to date" while the old version is still running. If that happens, leave
it parked on Wi-Fi and do not tap "check".

1. The comma finds the update by itself (it looks every 90 minutes while parked) and downloads **about 3 GB**: 1.6 GB of code
   history, 940 MB of files and 500 MB of AGNOS 20.8-sunnypilot.1. Not on a phone hotspot. The code step can show no
   progress for a long time. A finished update installs at the next restart, without asking.
2. Install it from the software page. It reboots, builds, and reflashes the panda by itself, ignition on or off. Keep it
   powered until it is done. If it reboots over and over, or comes back on the old version, stop there and say so.
3. Finish the training guide. openpilot does not go onroad before that.
4. Settings, models: pick WMI V12 again and wait for the download. The red card goes when the download is done; leave it
   parked a few more minutes after that. **Leave "blendful (alpha)" on that page off**: it changes how the car steers. The
   same for "navigation (alpha)" on the developer page.
5. Start the car once. Then Settings, driving, "initial max speed" reads 105. Before that first start it reads 40; setting it
   to 105 by hand is fine too.
6. Look at the screen: the black column on the left with the face and the wheel in it, the confidence ball top right, no
   text over either.
7. Settings, gateway: the board page shows the board as up to date. Neither board gets new firmware with this update.

## The first drive

Short and in daylight, on a road you know. Then send the route.

1. Startup: no "Communication Issue", no fault on the dash, ACC and CMBS lamps out.
2. Engage below 105 km/h: MAX shows 105 (or the speed limit, as today).
3. Hold a lane on a road you know well. The steering should feel like push20.
4. Follow a car at bars 2, 3 and 4, then at 1. It should feel like push20, because upstream's new guess about the car ahead is
   off. The replays cannot show the real gap, so watch how early it brakes for a car that slows, and be ready to brake.
5. One queue stop, and one red light with nobody ahead. Expect push20's late stop. Brake if it is later than that.
6. On a clear road, lower the set speed by 10: it should slow gently. In the replays this was a little weaker than push20.
7. One lane change: signal, then push.
8. Parked or at low speed on an empty road: VSA OFF, then on again. Lane keeping pauses and comes back.
9. On another day, one drive in stock ACC mode.

What to read in the route afterwards:

| check | expected |
|---|---|
| `carParams.safetyConfigs[0].safetyParam` | 420; 68 in stock ACC mode |
| `pandaStates.faults`, bit 30 (the new memory check) | never set |
| `0x1A6` on bus 2 | `MAIN_ON` 0 and `VSA_TOGGLE` 0 in every frame |
| `0x500` on bus 0 | sent by openpilot, protocol 3 |
| `torqueState.version` | 0 |
| `customReserved15`, `customReserved12` | close follow; NSW cameras |
| card's lag and plannerd's frame time | no worse than push20. Both now run on core 6 |
| `safetyTxBlocked` | does not grow while engaged |
| `e2estop on`, `hondastop` | one of each per red light |

## Going back to push20

push20 is sunnypilot `5371ef622` with opendbc `348417139`. It is a **git ref, not a button on the comma**: its tree wants
AGNOS 19.7, so installing it is an OS downgrade, and nobody has tried one on this device. If a `pre-*` branch is offered in
the picker, try it parked first.

**Never uninstall and reinstall push20 on the new AGNOS.** It stays on the comma logo for good: push20's bundled updater
crashes there (sunnypilot issue 2199). Go back only from a running openpilot 1.0, through the updater or the branch picker. If
it is stuck anyway, tap the screen repeatedly while it boots, reset, and install the current branch; settings and drives on
the device are lost. A rollback branch has to be push20 plus the newer `openpilot/common/hardware/comma/updater`.

After going back, turn Experimental mode on again and pick WMI V12 again: openpilot 1.0 deletes the `ExperimentalMode` and
`DynamicExperimentalControl` settings and the old model bundle.

## The owner's port

Upstream moved panda's safety globals into one struct, `safety_setup` (opendbc `c9f9841e`). The fork's variable is
`safety_setup.honda_elesys_scm_standdown` now. The owner's own lines used the old name, `opendbc/safety/modes/honda.h` 443,
474 and 502, and the owner changed them on 2026-12-23 (opendbc `ec61e56e`). Since then `scons` writes `panda_h7.bin.signed`.
The owner's own tests for that code (`test_brake_switch_mirror.py` and the `*BrakeSwitchMirror*` classes of
`test_honda.py`) are left to the owner, and `opendbc/safety/tests/test.sh` with them: its coverage gate needs them.

## Landing it

1. opendbc: fast-forward `sp-master`, push it, and check it with `git ls-remote origin sp-master`.
2. sunnypilot: pin that commit in `opendbc_repo`, fast-forward `master`, push with `GIT_LFS_SKIP_PUSH=1`.
3. The mirror has to be pushed by hand, because the sync changes workflow files (README, "How the car gets updates").
4. panda, opendbc and pandad go in one push. The packet format between them changed.

## Decisions

The first column is the number in the sync's plan. The numbered ones are the plan's defaults; the owner can still change any
of them. The radar-only lead is the owner's own choice (2026-12-23).

| # | what | on this car | other cars |
|---|---|---|---|
| D3 | Steering controller. Upstream moves every car to v1. | V0 kept. A one-time step writes `TorqueControlTune = 0.0` and sets `ElesysTorqueV0Kept`; a later choice in the settings sticks. | upstream |
| D4 | Accel boost by personality (always on upstream) | off: `ElesysAccelBoost`, default 0, no settings row. Since 2027-01-01 `ElesysSpeedHold` holds the set speed instead: replayed, the boost delayed 22 of 40 slow-downs, the speed hold never the point where the brakes come on (CAR doc 10.9) | upstream |
| D5 | Relaxed following time, 1.45 s upstream (the same as standard) | 1.75 s (`follow_time.py`) | upstream |
| D6 | `startupCruiseCanceled` | silent in stock ACC mode and while a diagnostic tool or the bus-off fallback keeps the car stock | upstream |
| D7 | A push overrides the road edge | the fork's hard block stays | upstream |
| D8 | Side panel on the left (comma 4) | upstream since 2026-12-26 (the first build had it on the right, with the rail; the owner asked for it back) | upstream |
| D9 | Stop bar across the lane | upstream's since 2026-12-27 (hidden before: the HUD had its own planned-stop figure, now removed), with three corrections: across the path on a bend, no blinking while the plan hovers around a stop, and over the picture's dark bottom edge, not under it; and faint while openpilot does not brake for that stop | the same as this car |
| D10 | Personality popup | shown; it reads "close follow" in the 1-bar mode | upstream |
| D11 | `HondaFlags` value 1024 is upstream's `HAS_BSM` now | `ELESYS` is 8192. **Older routes carry 1024.** | - |
| D12 | `customReserved10` is upstream's `gpsLocationSP` now | close follow logs to `customReserved15`. **Older routes have it in 10.** | - |
| D13 | AGNOS reboot race | `launch_chffrplus.sh` waits for the reboot | the same |
| D14 | plannerd and radard on core 6 | upstream's | upstream |
| D15 | Offroad poll for comma notifications | upstream's | upstream |
| D16 | `master` in the branch picker (another project on the mirror) | hidden | hidden |
| D17 | push20 | a git ref only | - |
| D18 | Upstream's process replay | not run | - |
| - | **Radar-only lead.** Upstream's MPC mixes the model's predicted lead accel into the radar's lead (#39445, #39525). | **Off for now.** The MPC gets radarState's leads alone, as in push20: `mpc_radar_only` in `longitudinal_planner.py`, which also covers close follow's MPC and the lead brake's comparison. `test_radar_only_lead_elesys.py` pins it. Dropping that one condition brings upstream's back. | upstream |
| - | StopHold (sunnypilot #2178): a stop is held 0.1 s past its release | bypassed (`NoStopHold` in the sunnypilot `longitudinal_planner.py`), so stops stay push20's. `test_stop_hold_elesys.py` pins both sides. Reconsider it with the red-light work. | upstream |
| - | Initial cruise speed, 40 km/h upstream | 105, as push20 had with Experimental mode on. Written once, over upstream's default only (`initial_cruise.py`, `ElesysInitialCruiseKept`). | upstream |

## What changed underneath, and what it does here

### Longitudinal

Five upstream changes move the plan. On this car one of them, the model's guess about the car ahead, is off (Decisions,
"Radar-only lead"), and four stay. With those four put back inside plannerd, 70 of 72 replays gave push20's `aTarget` and
`shouldStop` on every frame. One of the other two is off by 1.5e-8 m/s² on 3 frames (rounding). The other is push20's until the
driver held the distance button, which switched Experimental mode in push20. So nothing else moves the plan, fork code
included.

| change | upstream | effect on this car, in the replays |
|---|---|---|
| The MPC mixes the model's predicted lead accel into the radar's lead | #39445, #39525 | **none, it is off here.** Every other car has it. |
| Cruise accel from the planner's own predicted speed | #39589 | a weaker or later slow-down to a lower set speed: -0.26 for -0.50 m/s² in one case. In one tight corner at 14 km/h it kept the curve slow-down on for 2 s longer: -0.4 where push20 already asked for +1.4. |
| The gas-override boost is gone | #39306 | up to 0.2 m/s² less than push20 while its boost was on |
| `hasLead` counts the second lead | #39525 | the lead car on the dash in 130 more or fewer of 158,280 `0x30C` frames |
| Solver limit 10 to 20 iterations | - | engaged: at most 0.004 m/s². Not engaged: single frames up to 0.85 harder, where push20's solver stopped early. Measured on 12 drives. |

**Behind a car.** Engaged, with the car ahead setting the speed, each drive counted once: 47,214 frames. 289 are more than
0.1 m/s² softer than push20 and 235 more than 0.1 harder. 311 of those 524 come after that held button, with another following
distance; the rest are the cruise change and the missing boost. With the fusion on it was 2,047 softer and 1,007 harder. The
fusion itself made up to 0.52 and 0.45 of it: a firm brake of -1.86 became -1.44, and one queue stop was asked for 0.10 s late.
Both are push20's again.

**What radar only means.** No MPC of the plan sees the model's lead predictions: not its own, not close follow's, not the
lead brake's comparison. The camera's lead still does what it did in push20: radard picks the radar track with it and publishes
a lead only the camera sees, and the lead brake, close follow and the stop gap read it as evidence. A stopped car that the
fork's radar guard takes at long range is followed at the radar's speed. If the fusion is ever switched on, that lead would be
fused; a held lead would not, because it publishes `modelProb` 0.

**The lead is handled as in push20, but not every number is the same.** On made-up drives, engaged, the new solver limit moved
17 of 8,640 frames by more than 0.02 m/s², once by 1.3 (harder), where a lead vanished and came back.

On the comma 4 the lead marks come from the camera while the model is what limits the plan, and from radarState otherwise
(upstream's new drawing code). A car only the radar sees then has no mark for that time. It is display only.

With Smart Cruise Control Vision **off**, upstream's own curve slow-down takes over. In this car Vision was on in
the drives up to 2026-11-17 and is off in those from 2026-12-26, so upstream's is at work: only in sharp bends, below 50 km/h in the recordings.

**The replays used the old model's outputs.** Where Scarab, or the new version of WMI V12, wants to stop or slow is not known,
nor which leads it reports to radard.

### Panda and safety

* The safety state is kept in two copies and compared (`pandaStates.faults` bit 30). It only logs.
* The gas pedal's rolling counter is no longer checked (#3964). push20's panda dropped controls after five bad counters.
  It still drops them when the pedal stops sending. No bad counter was ever seen in a log.
* openpilot's brake message is refused if it asks for AEB (#3744). The fork sends those bits as 0, and **must keep doing so**.
* A message the panda rejects for a whole second now also ends lateral control, not just longitudinal.

### System

* **The updater needs a submodule named `tinygrad_repo`** in the branch it installs. Every branch offered in the picker must have
  one, a rollback included.
* The version check compares the whole string, `20.8-sunnypilot.1`.
* GPS comes from `gpsLocationSP` (`gps_fuser`); `liveLocationKalman` is gone. The NSW zones matched on 15 of 15 drives.
* A dropped model raises `Offroad_DrivingModelReset` (fork). It clears on a finished download or when the default is picked.
* The models manager runs a model only if its selector is exactly this tree's (21).

### Steering

* The lateral extension (NNLC, lateral jerk) has a PID of its own upstream. The gateway hold freezes, clips and decays it like
  the main one. Both extensions are off on this car.
* A press on the wheel counts for a lane change only if it starts after engaging. While the board's driver torque is stale the
  press state is kept, so a wheel held through engage is not a new press when the torque comes back.

### Lint

`scripts/lint/lint.sh` runs newer ruff, ty and codespell. The fork's files pass. Its tests that use small fakes are listed in
one `[[tool.ty.overrides]]` block in `pyproject.toml`: add a new one there only if it cannot be typed. `check_dependencies`
fails on the venv's size, on upstream's own tree too.

## Evidence

All on a PC, against push20, on the owner's logged drives. The four-process runs, the stops, the collection and the simulated
following ran on the final code, `6a63ca2a7`. The card replay and the NSW replay ran on `26a766592`, just before the radar-only
lead; neither runs the planner. Lint ran there too, and again on the files changed since. The rest ran on `fdd4a89c0`, before the
last small fixes, none of which is in opendbc.

| check | result |
|---|---|
| card replay, 13 runs | every frame sent is byte-identical, at the same time: 51,400 stand-down frames on two of the drives, 493,144 `0x1FA` on all. `carState` identical too. |
| four-process replay (plan, controls, card, selfdrived), 72 runs | every plan difference comes from the four changes above, except where a held distance button switched Experimental mode in push20. With them put back, the close follow, lead brake, VSA OFF, MADS and stop log lines match too. |
| the whole test collection | 4,144 passed, 1 failed: it hashes the model file, which is an LFS pointer here. The hash from the pointer is right. |
| stops | 163 (some drives count three times). In all of them the stop is asked for and released on push20's frame. In the 34 with openpilot engaged, the brake request is within 0.0005 m/s² of push20's; not engaged, a few frames differ, by up to 0.47. |
| simulated following | upstream's 245 closed-loop cases with this car's planner: none failed, the smallest gap was 2.84 m (1.54 m with the fusion on) |
| panda safety, on the tree with the owner's lines (opendbc `ec61e56e`) | the panda firmware builds; 14,222 opendbc tests and sunnypilot's 730 for the panda, the car and the gateway, none failed; MISRA clean; the same verdicts as push20 on every frame of 8 replayed drives, but for the old route named below. Not run: the 288 tests of the owner's own lines |
| panda safety, in the copy without the owner's lines | opendbc 14,234 tests, safety suite 12,888 with full line and branch coverage, MISRA clean, 2,165 of 2,165 mutants killed; the same verdicts as push20 on every replayed frame, but for one old route at a parameter neither tree uses for it any more |
| NSW speed zones | the same zones on 15 of 15 drives |
| lint | clean, but for the venv size noted above |

**Not checked, because it needs the device or the car:** the panda firmware running on a panda, the new model, the screen on the
real panel, CPU load on core 6, and the real car's closed loop: the gap behind a car, where it comes to rest, how it feels.

**Left open**

* Whether to try upstream's model-and-radar lead on this car later. It is one condition in the planner (`mpc_radar_only`). It
  braked gentler in some firm stops, and nobody has seen what the new driving model predicts for the car ahead.
* sunnylink's text for the personalities describes upstream's gaps, not this car's.
* (Fixed on 2027-01-01, branch `small-0101`.) "locationd Temporary Error" that stays on: after a sensor fault longer than about
  a second, openpilot could refuse to engage for many minutes, as push20 could. Never seen on this car. The fix is upstream's
  open commaai/openpilot pull request 39732 (two lines).
  (The one that shows for 2 s when a camera picture is lost is another fault, fixed on 2027-01-01: the changelog.)
* camerad is slower since the sync: `processingTime` goes up to about 41 ms, where it was about 30 at most. The next exposure is
  then often sent just as the camera starts its next picture. radard and plannerd are on core 6 with camerad since 1.0 (D14
  above). AGNOS is new too, and the logs do not say which of the two it is. The 2.4 % shorter exposure (2027-01-01) stops the
  late pictures if that is their cause. The full fix is to send it earlier, or in one piece.
* From before the sync: the late red-light stop ([RED-LIGHT-STOPS-2026-11.md](RED-LIGHT-STOPS-2026-11.md)).
