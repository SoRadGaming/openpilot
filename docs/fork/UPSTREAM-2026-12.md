# The 2026-12 upstream sync: openpilot 1.0

What this sync brought, what it does on this car, what was kept, and what the owner has to do. It follows the review in
[UPSTREAM-2026-10.md](UPSTREAM-2026-10.md); the merge recipe is in [README.md](README.md).

| | sunnypilot | opendbc |
|---|---|---|
| fork before | push20 `5371ef622` | push20 `34841713` |
| upstream merged | `4dcf9b00f` first, then `fa0c401a4` (openpilot 1.0) | `c9f9841e` first, then `4cae2ae0` |
| merge commits | `0675a3c4a`, `d2672eb85` | `d356eeab`, `fd551e97` |
| branch | `sync1207-merge` | `sync1207-merge` |

**State.** Merged, adapted and replayed on a PC. Not pushed, not installed, not driven. The panda firmware does not build
from this tree yet: three lines of the owner's own code need upstream's new name first ([The owner's port](#the-owners-port)).

## Changelog for the driver

**New**

* The screen after the update looks different in places: upstream draws it another way, moved the driver face, the wheel and
  the indicator into a left column, and shows a popup when the distance button changes the personality. Your right-hand
  column (planned stop, curve) stays where you put it.
* New alert sounds. A driver alert and a system alert no longer sound the same, and the critical ones are louder.
* Driver monitoring looks for sleep all the time. Expect more alerts at night or with sunglasses, and too many of them end
  openpilot for that drive.
* A new driving model, Scarab, is the default. Your WMI V12 has to be downloaded again in its new version; until then the
  car drives on Scarab and a red card says so.
* The planner now uses the model's guess of what the car ahead will do, together with the radar. In the replays it usually
  brakes as push20 did. Now and then it was sooner, and now and then gentler, by up to half a metre per second squared.
* Experimental mode is gone as a switch. openpilot always decides the speed itself now, which is how this car was already set.
* Holding the distance button steps one bar, like a press. Before, a hold switched Experimental mode.
* A lane change needs a push on the wheel that starts after openpilot is engaged.
* If the comma restarts while the car's own cruise is on, it chimes and says so. Not in your stock ACC mode.

**The same as push20 (checked by replay)**

* Every message sent to the car, given the same plan: the brake, the pedal, the steering and the radar's stand-down.
* Red lights and stops, including the late stop you know about. That is still to be fixed, after this sync.
* The V0 steering controller, bar 4 at 1.75 s, close follow at 1 bar, the road-edge block on lane changes, the VSA OFF
  behavior, CMBS, stock ACC mode, the 105 km/h set speed when you engage, the NSW speed zones.

## Before the first drive

Parked, on Wi-Fi, with the charger on or the engine running. Allow an hour.

1. The update downloads about 940 MB of files and a 482 MB system image, installs AGNOS 20.8-sunnypilot.1 and reboots once.
   If it reboots over and over, or comes back on the old version, stop there and say so.
2. The panda is reflashed at the first start with the ignition on.
3. Finish the training guide. openpilot does not go onroad before that.
4. Settings, models: pick WMI V12 again, wait for the download, then for the warm-up. The red card goes when it is done.
5. Settings: the initial cruise speed should read 105 km/h by itself. If it reads 40, set it.
6. Look at the screen: the right-hand column in its place, no text over it.
7. Settings, gateway: the board page shows the board as up to date.

## The first drive

Short and in daylight, on a road you know. Then send the route.

1. Startup: no "Communication Issue", no fault on the dash, ACC and CMBS lamps out.
2. Engage below 105 km/h: MAX shows 105 (or the speed limit, as today).
3. Hold a lane on a road you know well. The steering should feel like push20.
4. Follow a car at bars 2, 3 and 4, then at 1. This is the part that changed: watch how early it brakes for a car that slows,
   and be ready to brake.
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

After going back, turn Experimental mode on again and pick WMI V12 again: openpilot 1.0 deletes the `ExperimentalMode` and
`DynamicExperimentalControl` settings and the old model bundle.

## The owner's port

Upstream moved panda's safety globals into one struct, `safety_setup` (opendbc `c9f9841e`). The fork's variable is
`safety_setup.honda_elesys_scm_standdown` now. The owner's own lines still use the old name and are his to change:

| file | lines |
|---|---|
| `opendbc/safety/modes/honda.h` | 443, 474, 502 |

Then, in this order: `opendbc/safety/tests/test.sh`, `python -m unittest discover` in opendbc, `scons` in sunnypilot (it must
write `panda_h7.bin.signed`), and sunnypilot's `test_pandad*`. In a copy without those lines all of it passes.

## Landing it

1. opendbc: fast-forward `sp-master`, push it, and check it with `git ls-remote origin sp-master`.
2. sunnypilot: pin that commit in `opendbc_repo`, fast-forward `master`, push with `GIT_LFS_SKIP_PUSH=1`.
3. The mirror has to be pushed by hand, because the sync changes workflow files (README, "How the car gets updates").
4. panda, opendbc and pandad go in one push. The packet format between them changed.

## Decisions

The first column is the number in the sync's plan. All are the plan's defaults; the owner can still change any of them.

| # | what | on this car | other cars |
|---|---|---|---|
| D3 | Steering controller. Upstream moves every car to v1. | V0 kept. A one-time step writes `TorqueControlTune = 0.0` and sets `ElesysTorqueV0Kept`; a later choice in the settings sticks. | upstream |
| D4 | Accel boost by personality (always on upstream) | off: `ElesysAccelBoost`, default 0, no settings row | upstream |
| D5 | Relaxed following time, 1.45 s upstream (the same as standard) | 1.75 s (`follow_time.py`) | upstream |
| D6 | `startupCruiseCanceled` | silent in stock ACC mode and while a diagnostic tool or the bus-off fallback keeps the car stock | upstream |
| D7 | A push overrides the road edge | the fork's hard block stays | upstream |
| D8 | Side panel on the left (comma 4) | on the right, with the rail | upstream |
| D9 | Stop bar across the lane | hidden | upstream |
| D10 | Personality popup | shown; it reads "close follow" in the 1-bar mode | upstream |
| D11 | `HondaFlags` value 1024 is upstream's `HAS_BSM` now | `ELESYS` is 8192. **Older routes carry 1024.** | - |
| D12 | `customReserved10` is upstream's `gpsLocationSP` now | close follow logs to `customReserved15`. **Older routes have it in 10.** | - |
| D13 | AGNOS reboot race | `launch_chffrplus.sh` waits for the reboot | the same |
| D14 | plannerd and radard on core 6 | upstream's | upstream |
| D15 | Offroad poll for comma notifications | upstream's | upstream |
| D16 | `master` in the branch picker (another project on the mirror) | hidden | hidden |
| D17 | push20 | a git ref only | - |
| D18 | Upstream's process replay | not run | - |
| - | StopHold (sunnypilot #2178): a stop is held 0.1 s past its release | bypassed (`NoStopHold` in the sunnypilot `longitudinal_planner.py`), so stops stay push20's. `test_stop_hold_elesys.py` pins both sides. Reconsider it with the red-light work. | upstream |
| - | Initial cruise speed, 40 km/h upstream | 105, as push20 had with Experimental mode on. Written once, over upstream's default only (`initial_cruise.py`, `ElesysInitialCruiseKept`). | upstream |

## What changed underneath, and what it does here

### Longitudinal

Five upstream changes move the plan. With all five put back inside plannerd, 44 of 45 replays gave push20's `aTarget` on
every frame (the 45th from the moment the driver held the distance button, which switched Experimental mode in push20), so
nothing else moved it, fork code included.

| change | upstream | effect in the replays |
|---|---|---|
| The MPC takes the model's lead trajectory with the radar's lead | #39445, #39525 | the largest behind a lead: up to 0.52 m/s² softer and 0.45 harder while engaged, also in firm braking (-1.86 became -1.44 once). Of 24,823 engaged lead-limited frames in the gate set, 1,232 were more than 0.1 softer and 504 more than 0.1 harder. |
| Cruise accel from the planner's own predicted speed | #39589 | a weaker or later slow-down to a lower set speed: -0.26 for -0.50 m/s² in one case. In one tight corner at 14 km/h it kept the curve slow-down on for 2 s longer: -0.4 where push20 already asked for +1.4. |
| The gas-override boost is gone | #39306 | up to 0.1 m/s² less for a moment after a gas press |
| `hasLead` counts the second lead | #39525 | the lead car on the dash in 130 more or fewer of 158,280 `0x30C` frames |
| Solver limit 10 to 20 iterations | - | up to 0.017 m/s², rarely |

A stopped car seen at long range by the fork's radar guard is fused in the same way when the model sees it too.
A held lead publishes `modelProb` 0, so it is never fused.

With Smart Cruise Control Vision **off**, upstream's own curve slow-down takes over. It is on in this car, so nothing changes.

**The replays used the old model's outputs.** Where Scarab, or the new version of WMI V12, wants to stop or slow is not known.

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

All on a PC, against push20, on the owner's logged drives. The card replay, 36 of the four-process runs, the collection, the
NSW replay and lint ran on the final code. The rest ran on `fdd4a89c0`, before the last small fixes, none of which is in opendbc.

| check | result |
|---|---|
| card replay, 13 runs | every frame sent is byte-identical, at the same time: 51,400 stand-down frames on two of the drives, 493,144 `0x1FA` on all. `carState` identical too. |
| four-process replay (plan, controls, card, selfdrived), 72 runs | every plan difference comes from the five changes above, except where a held distance button switched Experimental mode in push20. With them put back, the close follow, VSA OFF, MADS and stop log lines match too. |
| the whole test collection | 4,137 passed, 56 skipped, 1 failed: it hashes the model file, which is an LFS pointer here. The hash from the pointer is right. |
| stops | 163 rows (some drives count three times), 154 as push20. Two with nothing ahead differ by at most 0.005 m/s² on one frame. Seven behind a car differ through the fused lead, by at most 0.10 s in when the stop is asked for. |
| panda safety, in the copy without the owner's lines | opendbc 14,234 tests, safety suite 12,888 with full line and branch coverage, MISRA clean, 2,165 of 2,165 mutants killed; the same verdicts as push20 on every replayed frame, but for one old route at a parameter neither tree uses for it any more |
| NSW speed zones | the same zones on 15 of 15 drives |
| lint | clean, but for the venv size noted above |

**Not checked, because it needs the device or the car:** the panda firmware from this tree, the new model, the screen on the
real panel, CPU load on core 6, and any closed loop: the gap behind a car, where it comes to rest, how it feels.

**Left open**

* One stopped-lead queue shows the stop 0.10 s later than push20 with the fused lead. Watch queue stops.
* Whether to keep the model-and-radar lead on this car, or go back to the radar's alone. It brakes gentler in some of the firm
  stops above; upstream runs it on every car. A one-condition change in the planner if the drives say so.
* sunnylink's text for the personalities describes upstream's gaps, not this car's.
* From before the sync: the late red-light stop ([RED-LIGHT-STOPS-2026-11.md](RED-LIGHT-STOPS-2026-11.md)).
