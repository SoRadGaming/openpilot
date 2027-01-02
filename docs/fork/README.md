# Fork guide and upstream merge guide

This fork is sunnypilot for one car: a 2013–2015 Honda Accord V6 (AU). Its fingerprint is
`HONDA_ACCORD_9G_AU` and its platform flag is `HondaFlags.ELESYS` (the `HONDA_ELESYS` set). The car has a comma pedal
(gas interceptor) and an aftermarket **EPS-LKAS gateway board** that sits in line between the car, the EPS and the
stock LKAS camera. The board converts openpilot's `0x0E4 STEERING_CONTROL` into the camera's 9600-baud serial frame
for the EPS and reports its own state on CAN (`0x700`–`0x70F`). It can also be reflashed from the comma over CAN.

Two repositories carry the fork, and they move together:

* `SoRadGaming/sunnypilot`, branch `master` (this repo).
* `SoRadGaming/opendbc`, branch `sp-master`, which is the `opendbc_repo` submodule.

The board firmware is `S:/Software/EPS-LKAS`. It is a separate repository and is all custom code, not a fork.

This file is the index and the **upstream merge guide**. The three area documents explain what each change does and
why. [UPSTREAM-2026-12.md](UPSTREAM-2026-12.md) is the last upstream sync, **openpilot 1.0**: what it brought, what it does
on this car, the decisions, the first drive and the way back.

The sections marked 2026-12 and the tables below describe the fork after that sync (branch `sync1207-merge`). The older prose
describes the fork **after the 2026-09-27 sync** with upstream sunnypilot `a5f44653d` and opendbc
`f95f996f`, read from the merged code: sunnypilot branch `merge/upstream-2026-09-27` (merge commits `6b6b2b31e` and
`d1a14edcb`) and opendbc `8bd6e314`, each with the post-merge review fixes. The version of this file before the sync
measured the fork at sunnypilot `10e088a2d` and opendbc `cf583b37` against the old fork points `31dc4d8e5` and
`b9712d20`; git history has it.

---

## Documents

| document | covers |
|---|---|
| [GATEWAY-UPDATE.md](GATEWAY-UPDATE.md) | **A. Updating the board's firmware from the comma over CAN.** Covers `eps_lkas_flasher.py`, `eps_lkas_hook.py`, the bundled `eps_lkas_appslot.bin` and how it is produced, the `pandad.py` hook, Settings > gateway (mici), the `EpsLkas*` params, the firmware identity in `card.py`, cereal and `GW_VERSION`/`GW_BUILD`, and the flash trace; §13 the second board, BLR-v1, and its bundled `blr_appslot.bin`. |
| [BRAKE-LAMP-RELAY.md](BRAKE-LAMP-RELAY.md) | **The BLR-v1 brake-lamp board's data side** (branch `blr`): its telemetry `0x620`-`0x62F` from the DBC to `carStateSP.brakeLampRelay`, card and the `Blr*` params, and the rule that none of it feeds a brake or controls decision. Its update from the comma is GATEWAY-UPDATE.md §13. Markers `FORK(BRAKE-LAMP-RELAY)`. |
| [LKAS-GATEWAY-PROTOCOL.md](LKAS-GATEWAY-PROTOCOL.md) | **B. openpilot steering the EPS through the board.** Covers the `0x0E4` path, `0x500 SP_HUD_STATUS`, decoding `0x700`/`0x704`/`0x70B`, `carStateSP.linbusGateway`, the integrator hold, driver-torque substitution and the stale-torque guard, and the MADS hand-back. |
| [CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) | **C. The car.** Covers the platform, fingerprints, DBCs, radar, safety, longitudinal (pump, gas curve, dynamic tuner, stopping tune and debounce), gear/ECON/AEB/fuel decode, steering threshold and the lane-change nudge, UI/sunnylink/statsd. |
| [NSW-SPEED-ZONES.md](NSW-SPEED-ZONES.md) | **NSW speed zones.** The car's speed limit in NSW from Transport for NSW's open data instead of OSM: the matcher, tunnel dead reckoning, school zones and calendar, the weekly data Action and release, the downloader, modes and params, and what the owner must check. Area **NSW**, markers `FORK(NSW-ZONES)`. |
| [COMM-ISSUE.md](COMM-ISSUE.md) | **The "Communication Issue Between Processes" alert that was the storage** (push12, 2026-10-24): hardwared's deviceState loop waiting on the params lock through /data journal stalls, the `ParamsWriter` fix in hardwared, selfdrived and the DM policy, the audit of every publisher selfdrived checks, the storage diagnostics in the routes, and the fault-injection proof. Area **COMM**, markers `FORK(COMM-ISSUE)`. |
| [STORAGE.md](STORAGE.md) | **Room on /data, and what the storage is doing** (push16, 2026-10-28): why the owner's "storage problem" was a full CPU core 4 and not the flash, the deleter's parked / driving policy (`deleter_policy.py`: room up to 20 % from uploaded segments while parked, nothing while driving above upstream's floor, one file every 6 s below it), the `deleter deleted` and `deleter parked summary` lines, and the storage report's UFS and CPU fields. Area **ST**, markers `FORK(STORAGE)`. Section 7 (push17, 2026-10-29): the 57-61 GB parked nights were almost certainly updated copying its 2.5 GB tree on every pass (a strong inference until push16's parked summary names the writer), and `fetch_update()` now keeps a finalized update that already holds the fetched commit and branch (area **UPD**). |
| [UPSTREAM-2026-09.md](UPSTREAM-2026-09.md) | The 2026-09 upstream sync: every upstream change since the old fork point, what it does on this car, what the merge kept, and what is still open. |
| [UPSTREAM-2026-10.md](UPSTREAM-2026-10.md) | The 2026-10-29 upstream review, before any merge: what upstream added since the 2026-09 sync, what each item would do on this car, and whether to take it now, with the next sync, or skip it. |
| [UPSTREAM-2026-12.md](UPSTREAM-2026-12.md) | **The 2026-12 sync, openpilot 1.0**: the driver's changelog, what to do before and on the first drive, going back to push20, the lines the owner ports himself, the decisions D3-D18, and what each upstream change does here. |
| [RED-LIGHT-STOPS-2026-11.md](RED-LIGHT-STOPS-2026-11.md) | **Red-light stops** (2026-11-04): why the car stopped past the plan at a red light with nothing ahead (the model's own stop request comes only at 0.3 m/s, the brake dip near 1 m/s, the downhill), and Fix A - the red-light stop entry at 0.8 m/s (`e2e_stop.py`, area **C**) and the soft stop's firm-up in opendbc - which shipped in push19. |
| [DRIVES-17F-183-2026-11.md](DRIVES-17F-183-2026-11.md) | **Drives 17f-183** (2026-11-10): red lights (Fix A still holds), slow pull-aways behind cars (nothing built: the only lift that kept the hard-brake margins never acted) and queue stops resting too far back - the stop-gap governor, shipped in push19 with its dormant hold removed. Area **SG**, markers `FORK(STOP-GAP)`. |
| [VSA-OFF-SWITCH.md](VSA-OFF-SWITCH.md) | **The driver's VSA OFF switch** (push20, 2026-11-18): how a press is told apart from a VSA fault (the SCM's button bit held at the VSA OFF lamp's edge, no fault indication this drive - `vsa_switch.py`, `carStateSP.vsaOffSwitch`), what openpilot says instead of "TAKE CONTROL IMMEDIATELY" (`vsa_off_alert.py`), MADS pausing and resuming, brake320 holding 255 only while VSA is off, the radar's stand-down 0x1A6 kept byte-identical, and the evidence from routes 06 and 191. |
| [../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md) | History, newest first, of the serial-steering and gateway work (areas A and B), and the driver-facing summary of the 2026-09 sync. |
| [../SP_HUD_STATUS.md](../SP_HUD_STATUS.md) | SP-PROTOCOL from openpilot's side: `0x500`, `0x704`, `0x70B`, `0x0E4` byte 2. |
| [../SP_GATEWAY_FIRMWARE.md](../SP_GATEWAY_FIRMWARE.md) | What the board receives and how it parses it, written from the board's side. |
| [../../CHANGELOG-elesys.md](../../CHANGELOG-elesys.md) | History of the longitudinal work (area C), sections 1–24. |
| [../../FEATURES-elesys.md](../../FEATURES-elesys.md) | Plain-English guide for the driver. |
| `S:/Software/EPS-LKAS`: `CLAUDE.md`, `HANDOFF.md`, `docs/SP-PROTOCOL.md` (SP-PROTOCOL v1/v2, which the "SP_HUD_STATUS v2" comments in `custom.capnp` refer to), `docs/SP-PROTOCOL-V3.md`, `docs/CAN-UPDATE.md`, `docs/UPDATING-FROM-THE-COMMA.md`, `docs/EPS-FAULT-STATES.md`, `dbc/eps-lkas-gw.dbc`, `tools/bundle_appslot.py` | The board's side of every contract above. |
| [`opendbc_repo/FORK.md`](https://github.com/SoRadGaming/opendbc/blob/sp-master/FORK.md) (local: `opendbc_repo/FORK.md`) | Short index for the opendbc fork on its own. |

---

## How the car gets updates

The comma does **not** install from this repo. The comma installer and updater only speak
`github.com/<user>/openpilot`, so the device was installed from `install.soradgaming.com/fork/SoRadGaming/sunnypilot`
and tracks **`SoRadGaming/openpilot`, branch `sunnypilot`**:

```
SoRadGaming/sunnypilot  master ──(its CI: "tests" workflow)──►  mirror-sunnypilot.yaml  ──►  SoRadGaming/openpilot  sunnypilot ──► the comma
                        pre-*  ─────────────────────────────►   (in SoRadGaming/openpilot,  ──►                        pre-*      ──► branch picker
                                                                  on its master branch)
```

The mirror workflow (`.github/workflows/mirror-sunnypilot.yaml` on `SoRadGaming/openpilot` **master**, which is otherwise
the owner's old openpilot longitudinal fork and must not be written) runs on a best-effort 15-minute schedule. GitHub
throttles it, and in practice it has run every 3–6 hours. Its rules, all documented at the top of the file:

* **`sunnypilot` moves only for a commit that built.** The jobs `build release` and `unit tests` of this repo's `tests`
  workflow must have succeeded for that exact commit. A commit with no CI run is held, not passed. `force` on a manual
  run skips the gate.
* **Fast-forward only**, and every push is leased. A hand push or rollback on `sunnypilot` is held rather than
  overwritten; `overwrite` on a manual run replaces it.
* **`pre-*` branches here are mirrored under the same name, create-only**, so the device's branch picker offers them as
  rollbacks. The mirror never deletes one; removing a snapshot is done by hand, in both repos.
* **There is no `pre-*` branch today.** `pre-upstream-2026-09`, the fork as it was before the 2026-09 sync, was deleted
  from `SoRadGaming/sunnypilot` and `SoRadGaming/openpilot` on 2026-10-01. It could not have installed from the device
  anyway: the `updated.py` the car now runs compares AGNOS versions and, when they differ, reads the target branch's
  manifest at `openpilot/system/hardware/comma/agnos.json`. That tree is AGNOS 18.4 in the old, un-nested layout, with
  its manifest elsewhere, so the AGNOS step would have failed and the update with it. The sync has since proved itself
  on the car, so nothing needed it. **Before offering the next snapshot,** check what the running `updated.py` does
  with it. If `agnos.json` moved (or the tree's layout changed), it cannot install, and the snapshot is a git ref for
  reference, not a rollback. If only `AGNOS_VERSION` changed and the manifest is where `updated.py` looks, it installs
  by flashing the snapshot's older AGNOS: that is a downgrade, not a failure. Try it on the device before calling it a
  rollback.
* **Upstream syncs change `.github/workflows/`, and GitHub's Actions token may not push that.** The run then goes red and
  its summary gives the two commands to push it by hand. Alternatively, add a `MIRROR_TOKEN` secret to
  `SoRadGaming/openpilot` (a fine-grained token for that repo only, with Contents and Workflows read and write), and the
  mirror retries with it.

After pushing master, start the mirror instead of waiting for the schedule. A manual run waits up to 20 minutes for the CI
to finish:

```bash
gh workflow run mirror-sunnypilot.yaml -R SoRadGaming/openpilot
```

Then check what the car will get:

```bash
git ls-remote https://github.com/SoRadGaming/openpilot.git sunnypilot
```

This repo's own CI also runs `static analysis`. Until round 5 (2026-10-09) it failed on the 22 ruff findings the fork
carried in from before the sync (card.py, board.py, eps_lkas_flasher.py, eps_lkas_hook.py); `ruff check openpilot` is
clean since. The mirror does not wait on that job.

---

## Where the forks stand (2026-12-23, after the openpilot 1.0 sync)

| | sunnypilot | opendbc |
|---|---|---|
| branch | `master`, merged on `sync1207-merge` from push20 `5371ef622` | `sp-master`, merged on `sync1207-merge` from push20 `34841713` |
| upstream = fork point | **`3f96baee4`** (openpilot 1.0 and two commits) | **`4cae2ae0`**, which that sunnypilot pins |
| upstream commits merged since `a5f44653d` / `f95f996f` | 656 | 290 |
| files the fork changes | 307, 282 of them under `openpilot/` | 61 |
| submodules | panda `bb6cef0d`, tinygrad `8ece4637`, both upstream's pins | - |

The conflicts and how each was decided are in the bodies of the four large merge commits: `git log -1 0675a3c4a`, `d2672eb85`, and in
opendbc `d356eeab`, `fd551e97`.

### The state after the 2026-09 sync

| | sunnypilot | opendbc |
|---|---|---|
| fork repo / branch | `SoRadGaming/sunnypilot` `master` | `SoRadGaming/opendbc` `sp-master` |
| fork HEAD | branch `merge/upstream-2026-09-27`: `6b6b2b31e` (upstream merged into fork `2cfcd3c6a`), then `d1a14edcb` (fork `8f64c4ad0`, a changelog commit, merged in), then the review-fix commit that also carries these documents. It becomes `master` when it lands (Step 8). | `8bd6e314` (upstream merged into fork `c61cfd9b`), then the review-fix commit. It becomes `sp-master`, and sunnypilot pins it. |
| upstream | `sunnypilot/sunnypilot` `master` → `refs/upstream/master` = `a5f44653d` (2026-09-14) | `sunnypilot/opendbc` `master` → `refs/upstream/master` = `f95f996f` (2026-09-02) |
| **fork point** (merge-base) | **`a5f44653d`**: upstream's head itself, because it was merged | **`f95f996f`** |
| upstream commits not in the fork | 0 (on 2026-09-27) | 0 |
| fork commits since the fork point | 71 at `d1a14edcb` (68 excluding merges). A merge keeps history, so this is every fork commit since the old fork point plus the two merge commits; it is not a measure of how much the fork carries. Use the diff for that. | 40 at `8bd6e314` (39 excluding merges) |
| files the fork changes | 45 code files under `openpilot/`, 10 documents, `.gitmodules` and the `opendbc_repo` pointer | 31 code files and `FORK.md` |
| previous fork point | `31dc4d8e5` (2026-06-28) | `b9712d20` (2026-06-08) |

The submodule pointer upstream pins is `f95f996f`, which is upstream opendbc's head, so the two forks are again in step
with each other.

**Where the work was done.** The sync was done in a WSL clone, `~/sp-merge` (Ubuntu-24.04), with remotes `origin`
(`SoRadGaming/sunnypilot`) and `win` (`/mnt/s/OP/sp-live`, the Windows checkout). Its `opendbc_repo` fetches every
branch, so `origin/sp-master` exists there. See [Working in WSL](#working-in-wsl).

**The Windows opendbc clone does not track `sp-master`.** `S:/OP/sp-live/opendbc_repo` is a submodule clone that fetches
only `master` (`remote.origin.fetch = +refs/heads/master:refs/remotes/origin/master`). There is no local
`origin/sp-master`, and `origin/HEAD` points at `origin/master` = `fe144714`, which is the fork's GitHub default branch
and **not** the branch sunnypilot uses. Check the remote with `git ls-remote origin sp-master`, and push with the
explicit `git push origin sp-master`.

### Reproducing these numbers

Upstream is fetched into a private ref namespace rather than a remote, so `git fetch origin` never touches it:

```bash
cd ~/sp-merge
git fetch --no-tags https://github.com/sunnypilot/sunnypilot.git +master:refs/upstream/master
git -C opendbc_repo fetch --no-tags https://github.com/sunnypilot/opendbc.git +master:refs/upstream/master

git merge-base HEAD refs/upstream/master                         # a5f44653d until upstream moves on
git -C opendbc_repo merge-base HEAD refs/upstream/master         # f95f996f

git rev-list --count refs/upstream/master..HEAD                  # 71 at d1a14edcb
git rev-list --count HEAD..refs/upstream/master                  # 0 on 2026-09-27; this is the next merge's size
git -C opendbc_repo rev-list --count refs/upstream/master..HEAD  # 40 at 8bd6e314
git -C opendbc_repo rev-list --count HEAD..refs/upstream/master  # 0 on 2026-09-27

git diff --name-status refs/upstream/master HEAD                 # the change set
git -C opendbc_repo diff --name-status refs/upstream/master HEAD

# conflict risk of one file: upstream commits that touched it since the fork point
MB=$(git merge-base HEAD refs/upstream/master)
git rev-list --count $MB..refs/upstream/master -- openpilot/selfdrive/car/card.py
MB=$(git -C opendbc_repo merge-base HEAD refs/upstream/master)
git -C opendbc_repo rev-list --count $MB..refs/upstream/master -- opendbc/car/honda/values.py
```

Every fork path is under `openpilot/` now, so one path per file is enough. If upstream moves a tree again, give both
the old and the new path, as the 2026-09 guide had to.

**Windows / Git Bash:** run `export MSYS_NO_PATHCONV=1` before any command with a `ref:path` argument, for example
`git show refs/upstream/master:openpilot/cereal/custom.capnp`, and before any `wsl.exe` command line with a `/mnt/c`
path. Without it, MSYS rewrites the argument into a Windows path and git answers "Not a valid object name". Paths
passed after `--` are not affected.

### Previewing the next merge without touching the repos

`git merge-tree` computes the merge with no working tree and no index. Run it in a throw-away shared clone so the merge
objects are written there and not into the real repos:

```bash
P=/tmp/merge-preview; rm -rf $P
git clone -q --shared --bare ~/sp-merge $P/sp.git
git -C $P/sp.git fetch -q ~/sp-merge refs/upstream/master:refs/upstream/master HEAD:refs/fork/head
git -C $P/sp.git merge-tree --write-tree --name-only refs/fork/head refs/upstream/master

git clone -q --shared --bare ~/sp-merge/opendbc_repo $P/odbc.git
git -C $P/odbc.git fetch -q ~/sp-merge/opendbc_repo refs/upstream/master:refs/upstream/master HEAD:refs/fork/head
git -C $P/odbc.git merge-tree --write-tree --name-only refs/fork/head refs/upstream/master
# first output line is a tree id; `git -C $P/sp.git show <tree>:<path>` prints a file with its conflict markers
```

The "Last merge" column below comes from exactly this, re-run on the two commits the 2026-09 merge actually joined
(`2cfcd3c6a` with `a5f44653d`, and `c61cfd9b` with `f95f996f`).

---

## The 2026-09 sync: what was done

The pre-merge version of this section listed what upstream had changed underneath the fork. All of it is now handled.
The behavior side (what the driver sees) is in [UPSTREAM-2026-09.md](UPSTREAM-2026-09.md); this is the code side.

**sunnypilot**

* **Nested `openpilot/` layout** (`5edc0bd89`, `37eda06c9`). Every fork code path moved under `openpilot/`. The 13
  files the fork had added outside `docs/` were file-location conflicts and were accepted at git's `openpilot/` path.
  The three old `openpilot/common`, `openpilot/selfdrive`, `openpilot/sunnypilot` symlinks were file/directory
  conflicts and resolved to upstream's real directories. `selfdrive/modeld/modeld.py` was a modify/delete: the fork's
  three edits were re-applied by hand to `openpilot/selfdrive/modeld/modeld.py`. `docs/`, `CHANGELOG-elesys.md` and
  `FEATURES-elesys.md` did not move.
* **Imports.** `from openpilot.cereal import ...`, `openpilot.common.hardware`, and the `./pandad` working directory
  `openpilot/selfdrive/pandad`.
* **Renamed cereal services** (`6d5d1f691`). The fork's `SubMaster` lists in `controlsd.py`, `selfdrived.py` and both
  `modeld.py` files took upstream's names and re-added `carStateSP`.
* **`IsOnroad` is gone** (`ad5151b38`). `eps_lkas_hook.py` reads `not params.get_bool("IsOffroad")` at both sites.
* **pytest is gone** (`98e7c4f98`, `ac4ab9a9b`). Every fork test is a `unittest.TestCase` or `OpenpilotTestCase` and is
  collected by `tools/test_runner.py`. See [Tests](#tests).
* **Fonts load at runtime** (`96ca1f8ed`). The glyph test reads `EXTRA_FONT_CHARS` from
  `openpilot/system/ui/lib/application.py`.
* **Lane change rewritten** (`7d325d665`, `4532320fb`, `2d859a8ca`). Upstream's structure, plus `NUDGE_FIRM`, plus
  `driver_torque_stale` as the last `DesireHelper.update()` parameter, passed by keyword.
* **Longitudinal.** Upstream removed per-car stopping tunes (`fdd1df79f`, `031b1ad0a`). This car keeps 0.8 m/s and
  0.8 m/s³ through the new `openpilot/sunnypilot/selfdrive/controls/lib/stopping_tune.py`, read by `drive_helpers.should_stop()`,
  the planner, `LongControl`, `joystickd.py` and `maneuversd.py`. The stopping-exit debounce was re-applied on the
  stopping → pid edge (there is no `starting` state any more).
* **`LaC.update()`** returns `steer, lateral_output, lac_log`; the fork's gateway lines sit before it.
* **MADS.** The gateway-pause fix from `2cfcd3c6a` plus upstream's brake/regen guard (`79b79edd2`), and an enable-frame
  fix in `mads.py` and `state.py` found in review.
* **mici settings.** `back_callback` is gone from every fork page (`099143ad9`); the vehicle and gateway rows are
  inserted at 2 and 3, after upstream's own inserts.
* **Review fixes after the merge:** the Lateral Jerk / NNLC extension now respects the gateway integrator hold
  (`latcontrol_torque_ext_base.py`); `joystickd.py` and `maneuversd.py` pass the car's stopping speed; the stopping ramp
  is exactly `float32(0.8)`; the eight `HondaDyn*` sunnylink info rows dropped `step: 0.001`, which upstream's schema
  test rejects; the 9 `ty` errors upstream's stricter rules found in fork tests are fixed.

**opendbc**

* **Honda platform sets** (`57506094`). `HONDA_ELESYS = frozenset(c for c in CAR if c.config.flags & HondaFlags.ELESYS)`
  sits after `HONDA_BOSCH_CANFD`; the imports of the removed `HONDA_NIDEC_ALT_*` and `HONDA_BOSCH_TJA_CONTROL` sets are
  gone.
* **Signatures** (`045cd8d3`). `compute_gas_brake(accel, speed, CP)` has an `elif CP.carFingerprint in HONDA_ELESYS`
  branch. `create_brake_command(..., stock_brake, CP_SP, is_metric=True, elesys=False)` takes the fork's two arguments
  last, by keyword.
* **`vEgoStopping`** is deleted from `interface.py` (it is `CarParams.deprecated` and assigning it raises).
* **`minEnableSpeed`** (`4455464a`): `_get_params_sp()` keeps 19 mph for `HONDA_ELESYS`.
* **Tests.** `test_elesys.py` uses the new signatures. The integration script's §10 now sets `mads.enabled` and pins
  both cases, §15 passes `driver_torque_stale=` by keyword, and a `TestCase` wrapper lets discovery report it.
  `safety/tests/common.py` exempts `0x500` between the two `TestHondaElesys*` classes only.

---

## Inventory

Area: **A** gateway update, **B** LKAS gateway protocol, **C** the car. **—** means repository plumbing that fits none
of the three; it is covered in this file. **BLR** is the BLR-v1 brake-lamp board (branch `blr`, merged in push11 on
2026-10-21 with its live image bundled; [BRAKE-LAMP-RELAY.md](BRAKE-LAMP-RELAY.md),
[GATEWAY-UPDATE.md](GATEWAY-UPDATE.md) §13).

**Upstream commits** is the conflict risk: the number of upstream commits that touched the file since the fork point.
The fork point is now upstream's own head, so on 2026-09-27 it is **0 for every file**. The column is kept for the next
merge: re-run the command in [Reproducing these numbers](#reproducing-these-numbers) after fetching upstream, and
anything above 0 is where the next merge can conflict.

**Last merge** is what happened to the file in the 2026-09 merge:

* *clean*: upstream never touched the file.
* *moved*: only upstream's rename touched it.
* *auto*: git merged both sides without conflict.
* *new→moved*: the fork added the file in a directory upstream renamed. Git reported a file-location conflict and
  proposed the `openpilot/` path, which was accepted.
* *CONFLICT*: a content conflict, resolved by hand.
* *modify/delete*: upstream deleted the old path; the fork's edits were re-applied to the new one.
* *added in the merge*: the file carries a fork change for the first time, made during or after the merge.

### sunnypilot: the files and the submodule pointer

Area **SL** is the speed-limit hardening of 2026-09-29 (`2e7866503`): not car-specific, gated by `SpeedLimitMapStrict` and `OsmAutoUpdateWeekly`, markers `FORK(SPEED-LIMIT)`. Batch 2 (2026-10-04) adds two ungated fixes to the confirm prompt: its comma 4 text compared the set speed in the wrong unit and said "Press -" whenever "+" was needed (upstream bug, offer upstream), and a cruise button the other way while it asks is now ignored when it would raise the set speed (a press that lowers it works as upstream; non-PCM cruise only). Since 2026-10-06 (also ungated, non-PCM cruise only) the asked-for button still confirms up to `PRE_ACTIVE_CONFIRM_GRACE` (1.0 s) after the prompt timed out, on the same limit (routes 120/121 missed it by 0.29 s and 0.88 s). Round 5 (2026-10-09, ungated): on non-PCM cruise a new limit BELOW the set speed is the confirm prompt at any value, not a silent set-speed rewrite (upstream only asks below 80 km/h; the M4's 110 -> 100 and 100 -> 90 were rewritten on every commute), and every car's new limit counts only once it has held for 1 s (`SpeedLimitChangeHold`, upstream's unused `SPEED_LIMIT_CHANGED_HOLD_PERIOD`). push9 (2026-10-13, ungated, non-PCM cruise only): a + or - press while the comma 4's card says 'now' for a coming limit, in that limit's direction, is the confirm for exactly that limit - set the moment it comes into force, no prompt (`speed_limit/now_confirm.py`; the card then reads 'press - to set N', N being limit + offset, whose way the key is). sla-flash (2026-10-19, owner: "Hold it and flash"; ungated, non-PCM cruise only, the cluster flash HONDA_ELESYS only): that press no longer moves the set speed - card swallows it on the key the planner offers (`longitudinalPlanSP.speedLimit.assist.nowKey`) and reports it (`carStateSP.speedLimitNow`), the planner arms exactly what card reports, and the set speed changes once, straight to the limit, when it is in force; until then the card's number flashes ('sets N at sign') and openpilot's own ACC_HUD `CRUISE_SPEED` flashes N / blank on the cluster (`CarControlSP.speedLimitNowFlash`, `hondacan.now_flash_speed`). The 'press - to set N' words come from the planner's offer. limit-1227 (2026-12-27, non-PCM cruise only): one press takes the number that was showing when the key went down, or nothing, and the cluster flashes a new limit while it is being asked for (`SpeedLimitDashFlash`, default on): `CAR-HONDA-ACCORD-9G-AU.md` 11.3. Since the same day there is no card: the question with its key, and a press held for the sign, are in the black side panel (HUD, `hud_bar.py`), whose number flashes with the cluster's.

Area **UF** is a fix to an upstream bug, carried until upstream fixes it, markers `FORK(UPSTREAM-FIX)`. On each merge,
check whether upstream changed the same function; if it did, take upstream's version and drop ours.

Area **UP** is upstream changes taken ahead of the sync (2026-10-30, the owner's call), markers
`FORK: commaai/openpilot#NNNNN`, on every car with no toggle: the cruise accel's jerk bound falls from the plan's last
output when that is lower (#39127, not in sunnypilot yet), `A_CRUISE_MIN` -1.2 -> -0.5 (#39060) and the gas override
boost (#39015), both already in upstream sunnypilot. On the next merge take upstream's, with the two exceptions in
[Step 2](#step-2-sunnypilot) item 7. Not changed: SCC-M (`map_controller.py`, off on this car) still sizes its braking
distance for `TARGET_ACCEL = -1.2`, as upstream's does; with the -0.5 floor it would reach a mapped curve too fast (100 ->
60 km/h: about 83 km/h at the point). Before switching SCC-M on, set its `TARGET_ACCEL` to -0.5 (a literal: importing
`A_CRUISE_MIN` there is a circular import) and check mapd's targets reach that far ahead.

Area **COMM** is push12 (2026-10-24, [COMM-ISSUE.md](COMM-ISSUE.md)): no loop whose output selfdrived checks for
liveness makes a Params write that can wait on /data. hardwared's `hardware_thread`, selfdrived's loop and the DM
policy hand theirs to a `ParamsWriter` (`openpilot/sunnypilot/system/params_writer.py`) or a long-lived handle; the
writer logs its slow writes (where a /data stall now shows) and flushes when its process ends, including under
manager's `os._exit`, and hardwared logs its slow loop sections and a storage report into the routes (`storage_diag.py`). Not car-specific and
not gated, markers `FORK(COMM-ISSUE)`. On each merge, re-run `test_comm_issue_guards.py`: an upstream change that puts a
blocking write back into one of those loops fails it, and upstream's own version of the fix (if it ever lands) replaces
ours. push16 (2026-10-28, COMM-ISSUE.md section 9) adds, for the same alert with /data idle (routes 153 and 15d,
a full CPU core 4): card on core 6 instead of 4 and `convert_carControlSP()` without `to_dict()` (markers
`FORK(CPU)`); hardwared's thermal-zone and power reads on threads of their own with a staleness rule
(`sensor_snapshot.py`), hardwared kept on cores 0-3, and the passive starvation sampler (`sched_diag.py`) (markers
`FORK(COMM)`). On each merge, re-run `test_cpu_layout.py`: an upstream change that moves card, controlsd or selfdrived,
or puts something real-time on core 6, fails it.

Area **ST** is push16 (2026-10-28, [STORAGE.md](STORAGE.md)): the deleter no longer makes room while driving above
upstream's floor (10 % / 5 GiB, unchanged, and still the floor at all times); parked, it makes room up to
`ROUTINE_PERCENT` (20 %), after 2 minutes parked and a segment every 6 s, from ordinary segments whose qlog and qcamera
comma's uploader has sent and whose route athenad's upload queue has not listed in the last 30 minutes (bookmarks and boot / crash are left to the
floor, as upstream); below the floor while driving it removes one file every 6 s. Each delete and each parking's summary go into the routes, and the storage report carries
the UFS's wear estimate and the CPU's caps. Not car-specific and not gated, markers `FORK(STORAGE)`. On each merge,
check upstream's `deleter.py`: its loop now asks `deleter_policy.py` what to delete and how fast, with the
external-drive branch, `get_preserved_segments` and the constants as upstream's; re-apply the marked lines onto
upstream's version and re-run `test_deleter_policy.py`.

Area **CF** is close follow in queues (the owner's round-5 request: close up in motorway queues so cars can't cut in,
the gap growing back with speed; push13 built it in shadow, **release13 makes it live**, owner 2026-10-24: "Automatic in
queues", "Live now, with a safety limit", "Safe limit only"). Behind a real radar lead a second MPC beside the plan's
own holds a shorter follow time - **the safe limit** (cfenv and its skeptic, `skeptic_schedule.json`): 0.5 s at a
stop, 0.88 s at 13.5 km/h, 1.0 s at 15, 1.34 s at 18, 1.8 s at 22 km/h (`CF_T_FOLLOW_BP` / `_V`), read where the queue
is heading - max(vEgo, the real lead's vLead + 2 s of its aLeadK over 0.3 m/s^2) - never more than 0.85 m of gap
under the personality's (`GAP_DEFICIT_MAX`; 1 m before round 3) and never above it, so it hands back by itself at 17.2 / 19.0 / 21.6 km/h on
aggressive / standard / relaxed, sooner behind a lead speeding up (no separate fade; `CF_FADE_SPEED`, 22 km/h, is the
one eligibility bound, + 1.5 m/s for the close MPC to keep solving; the hand-back resets the gap's authority, so it
comes back only by the hold and the ramp), with the close MPC's jerk factor max(1.0, the personality's), after theo886's
Traffic Mode - and in experimental mode the model's accel is lifted toward that MPC when the model keeps a gap 3-10 m
longer, never past it, in over 9-12.6 km/h and zero wherever the close follow time is the personality's (zoompilot's
Lead Follow Assist, MIT, notice in the file). The plan still aims for 6 m at a standstill (`STOP_DISTANCE` is
untouched); the review measured the car stopping 0.5-1.2 m closer than push12 after a gentle stop, its verification up
to 2.5 m after stop-and-go waves, and since round 2 (below) it stops within 0.13 m of push12. It drops out on the same
frame on a braking lead, any FCW, a gas or brake press or a new car, and - the safe limit's additions - a lead braking hard (its own speed
over 0.5 s under -2.0 m/s^2, or aLeadK under -1.5) holds it out 3 s, a downhill steeper than 3 % (the carControl pitch,
filtered over 1 s) and a time to collision under 3 s take it out; it is off at every disengage; after a braking lead
or a pedal the lift stays out 3 s, and after any FCW both stay out 5 s (the lift never comes back before the gap). The
envelope was sized for the old 255-count brake (design brake -1.8 m/s^2): with brake320 it is conservative - for
STEADY following. **The release13 review** found where it did not hold: a queue speeding up from a crawl and then
braking hard. The gap closed at the crawl did not reopen while the queue pulled away, and the schedule, read at the
radar's lagging vLead, kept the closer gap in as the car accelerated: in 648 such runs (lead from 5-12 km/h at 1.0-1.5
m/s^2 to 18-26 km/h, 0-3 s cruise, then -4 or -6) the reviewer's closed-loop sim touched in 65 where push12 stopped
short, 11 of them with the closer gap still in, at up to 7.7 km/h. Hence the look-ahead, the 1 m cap and the hand-back
reset: 19 of 648 now, none with the closer gap in, all where push12 itself stopped within 0.9 m, at up to 4.5 km/h;
where both stop short close follow costs at most 0.8 m (median 0.4). **Its verification (round 2, `62c14aaa0`)**
showed that 1 m was the TARGET (the follow time x vEgo), not the gap the car kept: in the verifier's own closed-loop sim
(9,960 runs in 14 kinds of traffic against push12) a gentle pull-away from a crawl (0.6-0.8 m/s^2, under the dead band)
kept the closer gap in while the car sped up - 1.4 m less room, touches at up to 5.1 km/h where push12 kept 0.8 m - and
stop-and-go waves stacked it to 2.7 m less room and stops 2.5 m closer (92 new touches in all, one with the closer gap
in). Since round 2: the radar gap is read against the personality's own desired gap (`desired_gap()` with the
personality's follow time, filtered 0.5 s per car) and close follow raises nothing - the gap or the lift - from
`REAL_GAP_MAX` 0.9 m short (0.8 m since round 3; about 1 m short of the gap push12 keeps; faded over the 0.25 m before; `realDeficit`,
`realWeight`, the `realGap` reason); a queue pulling away (leadOne's aLeadK over 0.3 m/s^2 for 0.5 s) is a soft trip for
both (`pullAway`); the closer gap fades in over 3.6-7.2 km/h (`CF_SPEED_IN_BP`: stopping, standing and launching are
push12's); the 1 m target cap is held at the schedule speed; the close follow time falls at most 0.1 s per s; a radar
track swap is a new car for the gap; the hand-back resets the lift; no mark at a standstill. The same 9,960 runs: 43
touches where push12 stopped short, none with the closer gap in, push12 kept at most 0.63 m there, worst 4.35 km/h;
at most 0.97 m less room when the car ahead brakes and 0.74 m at the closest point, but for a hard brake 3-5 s after a
launch from a stop (2.06 m, p95 0.84), which is the launch's own timing - push12 moved 0.2 / 0.4 m closer as the car
ahead slows comes 1.39 / 2.64 m closer there; the real gap before a brake at most 1.03 m short of push12's (p95 0.84).
**Round 3** (round 2's verification: a second, independent closed-loop sim - 7,996 runs in 17 kinds of traffic - and a
mutation-tested review) found that still a little over 1 m (1.03-1.15 m in steady following, slow pull-aways, a slow
accordion, cut-ins and personality changes), so the target cap is 0.85 m and the real-gap limit 0.8 m (faded from 0.55):
before a brake the gap is at most 0.91 / 0.95 m short of push12's in the two sims, 41 / 25 touches where push12 stopped
short (push12 having kept at most 0.63 / 0.41 m there) at up to 3.9 / 4.4 km/h, none with the closer gap in; the
stop-launch-brake case 1.4 / 1.8 m at the closest point (push12's own launch timing; holding 1 m there too needs close
follow nearly gone below 15 km/h - tried, not done, the owner's call).
Switched off it is push12's plan and CAN exactly (1,036 sim pairs; route 142's process replay with radard). On the
owner's 20 routes it now raises the plan 31 s in 290 engaged minutes (66 s before), 30 of them on route 14: it helps in
long steady queues at 9-17 km/h and does nothing at a crawl, in stop-and-go or while traffic pulls away. This residue
is the closer gap itself and is the owner's call (the switch); the numbers are in
[../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md).
**The switch:** `CloseFollow` (BOOL, PERSISTENT | BACKUP, **default on**; comma 4 Settings > driving 'close follow',
since push14 'close follow at 1 bar', shown on this car with openpilot longitudinal only, and sunnylink Vehicle > Honda
'Close Follow'): on, live - since push14 only at the dash's 1 bar (below); off, shadow - computed and logged, the plan
untouched. It replaced push13's `CloseFollowMode` (0/1/2, never set by any UI),
which is no longer registered. plannerd reads it at start, every 3 s, at every engage and (since push14's review) on
the plan the dash's 1-bar mode comes on (reads only, never a write) and
a change applies on that frame: on, the gap and the lift start from nothing (the 1 s hold and the ramp); off, close
follow drops out at once, as on any trip; unreadable is shadow. **Activation is automatic** (`CloseFollowSwitch`:
wanted whenever openpilot longitudinal is engaged). **Logged:** `customReserved10` every plan (2 Hz in the qlog; since
release13 also `switchOn`, `live`, `tightening`, `pitchFiltered`, `ttc`, `hardBrakeHold`, since its review
`raised` - how far close follow raises the plan over the plan without it - `gapCloser` and `scheduleSpeed`, and since
its verification `realDeficit`, `realWeight` and `pullAway`) and at
most one `closefollow` cloudlog line (error level) per 10 s, with `mode`, `sw` (the switch), `live` (the share of its
chances it tightened), `up` (the most it raised the plan; always 0 live before the review), `rmax` (round 2: the
largest real deficit while the gap was in, under the limit by construction) and `rraw` (round 3: the same unfiltered,
while the gap is in and 1 s after, on the same car) - a non-zero `brk` there is a bug - plus a
`closefollow switch` line per switch change. **The mark:** while it is live, engaged and actually
raising the plan (`tightening`: `raised` at least 0.02 m/s^2 - since the review; before, the gap in while the model's
e2e plan or cruise set the plan also counted, 40 % of its time on the owner's routes), two cars, one close behind the
other, at the foot of the confidence ball's strip on the comma 4 (`hud_model.CloseFollowCue`, `hud_draw.close_follow_glyph()`,
`hud_close_follow.py`; its own HUD toggle `HudCloseFollow`, on by default), on after 0.5 s and held 1.0 s through the threshold's
flicker, but gone (its 0.15 s fade starting) on the frame close follow drops out, the planner disengages,
`selfdriveState` is not enabled or (round 2) the car is at a standstill; the ball never moves for it, and it is away while the
ball is down there (low confidence). **The cost:** live, its MPC solves inline (it shapes the plan); in shadow the planner's three calls are only
recorded and `LongitudinalPlanner.publish_deferred()` runs them - plannerd calls it after `longitudinalPlan`,
`longitudinalPlanSP` and `driverAssistance` are sent (the push13 review's low: `driverAssistance` used to wait for it) -
so its second solve never delays a message controlsd acts on; its cost is logged either way (`mpcSolveTime`,
`stepTime`, `smax`, `xmax`). An exception inside close follow is logged once and turns it off for the drive; it never
reaches plannerd. `HONDA_ELESYS` with openpilot longitudinal and stock ACC mode off only; everywhere else nothing is
built. Markers `FORK(CLOSE-FOLLOW)`; the design, the guards and the numbers are in `close_follow.py`'s docstring, and
release13's sims and replays in [../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md) (push13).

**push14, the four dash bars** (2026-10-26, `distance_bars.py`, `FORK(CLOSE-FOLLOW)`; the owner: "OP actually has 3
modes but my car has 4 supported on the dash so we could map 4 3 2 to driving modes then 1 bar to the new setting").
This car's cluster shows the follow distance as 1-4 bars from ACC_HUD's 2-bit `HUD_DISTANCE` (0x30C byte 5 bits 7:6;
1-3 that many bars, 0 four - upstream's "wraps to 0 at 4 bars", the packer masks 4 to 0); upstream sends personality + 1
(aggressive 1 bar, standard 2, relaxed 3). Checked on the owner's own drives (the radar's ACC_HUD on bus 2): the Elesys
radar steps its `HUD_DISTANCE` 3 -> 2 -> 1 -> 0 -> 3 at each press (91 steps on 25 routes, never another); on a drive
the stock ACC drove (route 81, no openpilot `0x30C` on the bus) the steady gap is 1.22 s at 1 and 1.60 s at 2; and
steadily behind a car at 1.3-2.1 s the radar's own speed request brakes in 60 % of the frames at 0 against 5-7 % at 1
and 2 - at 0 it wants the longest gap. (push14's first table, 1.23 / 1.59 / 1.86 s, mixed in drives where openpilot sent
its own `0x30C` - its 0 row was openpilot's standard gap - and was dropped in its review: measure a stock gap only where
no src-128 `0x30C` is on the bus.) Now: **4
bars relaxed, 3 standard, 2 aggressive, 1 aggressive with close follow live**. The distance button steps one closer and
wraps, 4 -> 3 -> 2 -> 1 -> 4 (the radar's own order); `CloseFollow` is the master - off, 4 -> 3 -> 2 -> 4 and close
follow never goes live. Close follow is live only at 1 bar; at 4, 3 and 2 it is shadow (the plan and every CAN frame as
with it off). A hold steps one bar too since
2026-12: upstream removed Experimental mode and the hold that switched it. Before that the release after a hold stepped nothing.
The state: `LongitudinalPersonality` and `CloseFollowOneBar` (PERSISTENT, BOOL, "0"), written only by a press
(`SelfdriveD.distance_button()` -> `DistanceBars.press()`, only what changes, non-blocking as upstream's) or a setting,
never from a loop. Only a press sets `CloseFollowOneBar`; a personality picked in a setting clears it - the comma 4's
picker, and (its review) sunnylink's app and a backup restore through sunnylink's `save_param_from_base64_encoded_string()`
-> `personality_picked()`, before the personality lands and only on a change of it - and it is neither BACKUP nor
writable from sunnylink (`BLOCKED_PARAMS`), so no restore or app write turns close follow live. Both persist across
drives, and after the update
the owner keeps aggressive (now 2 bars) and his first press is 1 bar. The mode in effect - the switch on,
`CloseFollowOneBar`, aggressive, the car where close follow runs - is `selfdriveStateSP.closeFollowOneBar @4`:
controlsd's `hudControl.leadDistanceBars` (`lead_distance_bars()`: 4 / 3 / 2 / 1 here, personality + 1 everywhere
else), the personality alert ("Driving Personality: Close Follow" at 1 bar), and plannerd's close follow
(`CloseFollow(..., one_bar_gate=True)`), which reads it every plan (`read_one_bar()`; a route from before push14 reads
off: shadow), applies a change on that frame (into live from nothing - the 1 s hold and the ramp; out at once), re-reads
its switch on the plan the mode comes on (`_poll_mode()`, the review: the master switched on at a remembered 1 bar used
to show 1 bar for up to 3 s while still shadow) and logs it (`customReserved10.oneBar @45`, `bar=` in its `closefollow`
lines). A press always steps from the mode in effect, so a remembered 1-bar mode with the switch off (2 bars) steps to
4 and is cleared. The race route 14c shows at t=365.0-365.15 (aggressive, standard,
aggressive: selfdrived's params thread re-reads the personality every 0.1 s and `Params.put()` is non-blocking, so a
read before the write lands put the old one back) is closed on this car: `SelfdriveD.read_personality()` and the press
hold the four bars' lock, and a read never undoes a press whose write has not landed. push15 (route 157, push14's first
drive: `/data` at 10 % free held selfdrived's writes for 50-230 s, and push14's 2-s guard (`PENDING_READS`) let the
stale disk back - 48 of its 100 dash changes with neither a press nor a setting behind them): a press writes through selfdrived's `ParamsWriter` and the read keeps
its value exactly while that write is in flight (`ParamsWriter.in_flight()`, asked before the read); a setting lands on
the next read once none of the press's writes of that key is in flight, and since push15's review a read that sees a
personality no press wrote leaves the 1-bar mode itself (`CloseFollowOneBar` False through the writer: the settings
clear it only when the disk has it set, and in a stall the disk is stale). Every
other car, and this car without openpilot longitudinal or in stock ACC mode (the radar's own ACC_HUD reaches the dash
and it hears the driver's real buttons), keeps upstream's three steps, read and bars bit for bit; the stand-down
(`MAIN_ON=0`) is untouched. `close_follow_applies()`, `read_switch()` and `SWITCH_PARAM` moved unchanged to
`close_follow_gate.py`, so selfdrived and controlsd load them without close follow's MPC; `close_follow.py` re-exports
them. Tests: `test_distance_bars.py` (the button through selfdrived's own code, and the wire through the real Honda
CarController) and `test_close_follow.py::TestFourDashBars`; the process replays - route 14c in full at 2 bars against
`faa063298` with close follow off (only `HUD_DISTANCE` differs), and route 14's close-follow stretch (2 bars = off but
the bars, 1 bar = `faa063298` on, CAN byte for byte) - are in [../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md)
(push14). Replays of the route's own `SpeedLimitMode` 3 are not repeatable (Speed Limit Assist's confirm timers run on
`time.monotonic()`), so the full-route proof runs both trees with `SpeedLimitMode` 0.

Area **BENDS** is push13 (2026-10-24): ease off for bends this car's EPS can't hold. The EPS gives about 1.0-1.25 m/s^2
sideways at full authority, and sunnypilot's own curve control (SCC-V) only slows for a bend it predicts over 1.3 and
sizes for 2.0, so motorway bends and ramps at 80-110 km/h get no slowdown and the board's steer-required alarm goes off
(65 such bends of 1.0-1.6 m/s^2 in 7.8 h of steering at 60 km/h or more on routes aa-152, 8 an hour). `bend_ease.py`
reads the model's planned path, and when a bend of 1.0 m/s^2 or more is ahead at today's speed it lowers the speed
gently - at most 0.6 m/s^2, 15 km/h, never under 55 km/h - toward the speed that takes the bend at 1.1, taking over as
SCC-V (sccVision) once the planner has chosen. It only ever lowers the cruise target, but that does not cap the plan:
behind a lead the MPC plans from the planner's own (eased) speed, so for a few seconds the plan can be up to about
0.2 m/s^2 higher than without it (open loop on 14c and fd; in the car the car is slower and the gap larger too). Only
while openpilot steers and drives the speed; nothing while the driver presses the gas or for 2 s after.
`BendEaseMode` (sunnylink Vehicle > Honda): 0 off, **1 shadow, the default** - it logs the speed it would set
in `customReserved11` and changes nothing - 2 live. HONDA_ELESYS with openpilot longitudinal only; every other car and
stock ACC mode compute and publish nothing. Markers `FORK(BENDS)`. Replayed on the owner's routes it would have eased 9
of the 64 alarm bends by 2 km/h or more (2 of them to 1.1); the rest the model saw too late, the driver was on the gas,
or the EPS gave out under 1.1 - see the module docstring and the push13 report before choosing live.
Reading the shadow log: `limiting` also counts frames where only its 0.5 m/s^2 accel cap binds, which slow nothing -
"would slow the car" is `limiting` and `aTarget` < 0. In shadow the car does not slow, so `vTarget` stays near
vEgo - 0.6 and its minimum is not the cut; `vGoal` is where the target was heading, and `vStart - vGoal` the most it
would take off (what it would really reach needs the closed-loop replay). The episode's `bendease` line carries the
same as `goal=` and `slow=`. On the comma 4 (since the review), a live slowdown shows as the curve in the black side panel:
the ease takes over as sccVision whatever SCC-V's own state, so `hud_model.bend_target()` reads `customReserved11`
(the UI subscribes to it) and, while it is live, limiting and in an episode, the curve shows its `vGoal` rather than
SCC-V's rule. Replayed live (open loop, fd 6-10 / c8 32-36) it showed nothing on all 908 / 1260 frames the ease
took over before, and the ease's speed on 811 / 926 after (the rest: only the accel cap binding, or the curve's own
2 km/h appear threshold and debounce). Shadow, off and every other car: the stock rule.

**Lane-change floor** (area C, push13, `FORK(HONDA_ACCORD_9G_AU)` in `desire_helper.py`). On this car no lane change
starts below 52 km/h, the speed the gateway board starts steering at (it lets go under 51, and below that the EPS gives
no help at all). Below 52 the blinker arms nothing - no "steer to start the lane change" prompt, and a nudge does nothing.
A change already waiting for its nudge is kept down to 51 km/h, so a small dip does not cancel the blinker, but it only
starts at 52 or above. A change already running finishes, as upstream's does below its own 20 mph minimum: the model has
had its one desire pulse and completes the change whatever the state says. It is upstream's `LANE_CHANGE_SPEED_MIN` rule
with this car's number (`LANE_CHANGE_SPEED_FLOOR`, keyed by the fingerprint, which its test pins to `HONDA_ELESYS`);
every other car keeps 20 mph exactly. As upstream, only switching the blinker on arms a change: one switched on below
52, or still on after its waiting change was dropped under 51, has to be switched off and on again above 52. Between 51
and 52 the prompt stays up but a nudge just waits for 52 - no chime or lane-block sign, which are for blind spots and
road edges. Replayed over 67 routes (22.7 h, `DesireHelper` push12 against lcfloor on the logged inputs): 174 of push12's
438 lane-change starts go - 171 started below 52 km/h, and 3 at 53-58 km/h were a later change in a blinker hold whose
waiting change had been dropped under 51 - one moves 0.45 s later (51.8 to 52.0 km/h), and nothing that started or was
armed at 52 or above changes otherwise. Arming when the car crosses 52 with the blinker held would give those 3 back,
but it also starts 3 merges begun by hand below 52 again at 52, 1.1-1.7 s into the change; that choice, and starting
a waiting change down to 51, are left for the owner ([CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) 10.2,
rule 3).

Area **LBA** is the lead brake assist (branch `leadbrake`, 2026-10-24, markers `FORK(LEAD-BRAKE)`): brake sooner when
the car ahead brakes hard. `lead_brake_assist.py` hands the planner's MPC a projected leadOne - aLeadK from the lead's
raw radar speed once it is clearly braking (henryopen's idea, adapted to this 10 Hz multi-track radar: 0.3 s slope
under -2.0 and 0.5 s under -1.5 m/s^2, falling sample after sample, a moving track within 60 m, radard's own aLeadK
already under -1.0, two radar samples in a row for a fall resting on one reading, and since `lead-0101` (2027-01-01)
**only while the camera agrees**: modelV2's lead, the same car within 4 m or 20% of its range and 2 m across the road,
seen slowing at -0.25 or harder in the last 0.3 s, asked on every frame; radar alone was enough before), and aLeadTau shortened
by CarrotPilot's jerk-confirmed attack while it is, given back once the lead's raw speed stops falling (both MIT).
Vision, held, stationary and oncoming leads are left out, and radarState itself is never changed. Each radar sample is
stamped with radarState's own time (a plannerd stall cannot steepen a slope). `LeadBrakeAssistMode` (sunnylink
Vehicle > Honda, "Brake Sooner for a Hard-Braking Car", offroad only): 0 off (nothing built), 1 shadow (the default until
`lead-0101`) - plannerd solves the MPC a second time from its own warm start while the projection differs and logs
`customReserved13` (the projection, the camera, the plan with and without it, FCW both ways; on every frame that
matters and once a second, all of it in the qlog) plus an error-level `leadbrake` line per episode (episodes ending
within 2 s share a line, `merged`), the plan untouched bit for bit - and **2 live, the default since `lead-0101`, a
trial**: `params_migration.py` moves a stored 1 to 2 once (`LeadBrakeAssistModeMigrated`); 0 stays. A 1 chosen later stays only
until an older version runs on the device: that one deletes the marker (`Params::clearAll` removes keys it does not know), and the
next start of this version moves 1 to 2 again. So before going back to an older version the setting belongs on 0, which survives.
Nothing stored is the default. A stored value that cannot be read, or is none of the three, is shadow for the planner, its log and
sunnylink (`lead_brake_mode.py`; `Params.get()` returns `None` for it as for a key with nothing stored, and the default with
`return_default=True`, so the file is asked), and the next start stores it as 1, before manager would write the default over it.
HONDA_ELESYS with openpilot
longitudinal and stock ACC mode off only (the re-entry ramp's gate); every other car never builds it. After the review
(2026-10-24): 0 engaged phantom brakes on the 14 clutter routes and round 8's 69 by both replays (the review's own, which
found two in the first version - c8 t=1449.31 and fd t=662.96, radar speed glitches - and the first version's), no new
FCW; on the same 184 engaged hard-braking leads the plan reaches -2.0 a mean 0.24 s sooner (first version 0.26), 0.25 m
more room after 4 s (0.31). In mode 2 a projected lead also ends a re-entry ramp (10 in 30 h, on slowing leads), and since
`lead-0101` for 1.5 s after it acted, while radard still sees that car braking (`still_braking()`): a touch of the gas just
after it acted had brought the ramp in where the plan without the assist had none.
**Merged with close follow (release13, as this branch prescribed)**: close follow's MPC is handed the planner's
`radar_state` (the lead brake's view) instead of `sm['radarState']` - a `radar_state` argument on
`CloseFollow.update_mpc()` passed through to `mpc.update()`; since 2026-12 also its `mpc_model`, as is the lead brake's
comparison (`None` on this car: the MPC follows radarState alone); the lead brake's comparison skips itself (`skipped`)
whenever another layer changed the MPC's candidate, and close follow's own guard drops the gap at once for a lead under
-0.5 (and holds it out 3 s after a hard brake), before the raw decel (under -1.0) can start, so the two never act on the
same frame (`test_lead_brake_close_follow.py` pins all of it, run since the merge, at 4.5 m/s - inside close follow's
safe limit - with close follow's switch saying the mode it tests). **With the speed hold** (`next-0104`) nothing had to
change: the hold lifts the model's candidate only, before the plan is chosen, and lets go of it on radard's own aLeadK
(-0.3 to -0.8) before the raw decel can start (`test_lead_brake_speed_hold.py`). plannerd's PubMaster takes
`customReserved10`, `customReserved11` and, conditionally, `customReserved13`; `test_close_follow.py`'s `planner()` puts
`LeadBrakeAssistMode` 0 (it tests close follow alone) and `test_lead_brake_assist.py`'s puts `CloseFollow` off (the lead
brake alone). The numbers and the method are in the
module's docstring.

Area **SG** is push19 (2026-11-11, [DRIVES-17F-183-2026-11.md](DRIVES-17F-183-2026-11.md) section 3c): the queue-stop
governor, `stop_gap.py`, markers `FORK(STOP-GAP)`. Below 2.5 m/s, behind a radar-tracked, camera-confirmed lead that is
stopped or creeping, the plan's accel (after the candidates' `min()` and the re-entry ramp, before `output_should_stop`)
may be raised by at most 0.30 m/s^2 toward a landing that leaves today's stop at about 5.2 m, and after a lift lowered
by as much so the stop cannot end inside 4.7 m; a 3 s hazard hold and the trips listed in the module end it for that
stop. It changes only `output_a_target`: the stop entry, the stopping state, the soft stop and every candidate's stop
flag are today's. The v2b design's dormant hold (deferring the stop to 0.3 m/s, rejected in the sims) was deleted before
it shipped; with the hold off the designed module and the shipped one give bit-identical plans. The same push adds,
under `FORK(HONDA_ACCORD_9G_AU)` (area C), the red-light stop entry `e2e_stop.py`
([RED-LIGHT-STOPS-2026-11.md](RED-LIGHT-STOPS-2026-11.md) section 4): the e2e candidate's stop flag also comes on below
0.8 m/s when the model's accel is under 0.1, its plan is under 0.1 m/s 2 s out (0.3 in the design; 0.1 since the
review's give-way finding, the owner's choice) and the pitch is in -0.044..+0.0175 rad,
latched while that rule holds (at rest, below 0.1 m/s, the model's own flag decides) - and opendbc's soft stop firms up while rolling and scales MAX_ROLL with the entry speed.
Both planner helpers are built only on this car with openpilot longitudinal, stock ACC mode off and
`HondaDynamicTuningEnabled` on (the soft stop's own gate; `TestStopHelpersBuildGate` in `test_stopping_debounce.py`),
never raise, and write one cloudlog line per engagement (`e2estop on ...`, `stopgap end=...`). On each merge, check that
the e2e update still sits after `is_e2e` and before the candidates and the stop-gap hook after the re-entry ramp and
before `output_should_stop`, and re-run `test_e2e_stop.py`, `test_stop_gap.py` and `test_stopping_debounce.py`.

Area **UPD** is the comma 4 software page of 2026-10-01: the download progress and the highlighted "download update" button. Not car-specific and not gated (it is a display, every device gets it), markers `FORK(UPDATER)`.
push17 (2026-10-29, [STORAGE.md](STORAGE.md) section 7) adds, under the same marker and equally ungated: `fetch_update()`
no longer deletes and re-copies the whole 2.5 GB tree into FINALIZED when FINALIZED was consistent at the start of the
pass and, after `finalize_update()`'s own resets, holds the commit, branch, submodules and `.git/config` the copy would
take, with no file `git status` shows outside the submodules, untracked or ignored
(`openpilot/sunnypilot/system/updated/finalize_reuse.py`); anything else, an error included, finalizes as upstream.
On each merge, check upstream's `fetch_update()` and `finalize_update()`: re-apply the import and the two marked
places onto upstream's version and re-run `test_finalize_reuse.py`, whose wiring tests fail if the flag is no longer
cleared at every start or the record no longer comes before the fetch clears it. If upstream's `fetch_update()` stops
running `git clean -xdff` on the overlay, a copy would carry ignored files and every pass would copy: safe, but check.

Area **HUD** is the comma 4 onroad HUD. This is its history, oldest first; what is on the screen now is in **The black side
panel** and **Radar dots** below. 2026-10-03: the speed cluster (speed, speed-limit sign, next lower limit, the
NSW school-zone lamps and the electronic Variable-zone sign, the stop timer), the compact standstill banner, the pending
limit in the speed-limit confirm, the gateway tile's icon, and - the same day, the owner's right-side request - the
**right rail**: at the top of the confidence ball's strip, one item at a time, the model's **planned stop** (where its
speed plan reaches standstill, white only while openpilot is driving the speed on that plan, else grey and dashed) or
the **curve** smart cruise control is slowing for (its target speed); the stock ball rides below the item. Not
car-specific: every comma 4 draws it, on by default, with nine settings (`Hud*`, sunnylink Visuals → HUD); all off is
the stock screen pixel for pixel (`test_hud_render.py`; since 2026-12-27 with Car and Distance Bars on, see the end of this
section). Batch 2 (2026-10-04) adds four: **compact alerts**
(`HudCompactLimitPrompts`, `HudCompactDisengage`, `HudCompactTurn` - named normal alerts drawn as a banner top left, or
not at all for "set speed changed"; an allow-list by event name, proven by a test never to take a critical, prompt,
steer-required, AEB or FCW alert) and **Speed Limit Sign** (`HudLimitSign`: always / school and variable zones / off;
without the sign the speed, stop time and next limit slide into the corner). On 2026-10-06 (hud3) the compact
speed-limit confirm puts the set speed it would set in the stock MAX number's place, at its size, dashed, with its
"press + to confirm" pill under it (the owner's design A; drawn by the sunnypilot subclass `HudRendererSP`, no upstream
change), and a fourteenth setting, **Current Speed** (`HudCurrentSpeed`), leaves the live speed out. The logic lives in
`selfdrive/ui/sunnypilot/mici/onroad/hud_*.py`; the upstream files carry three imports, two constructions, two calls and
the top-icons condition (`augmented_road_view.py`), one import and two calls (`alert_renderer.py`) and a floor for the
ball's position (`confidence_ball.py`, unset = stock), each with a fall-through to the stock drawing. Markers
`FORK(HUD)`. **Round 5 (2026-10-09, the owner's option A)** removed the live speed, the speed-limit sign (and so the
school lamps and the electronic sign), the next lower limit and the old full-screen confirm drawing, with
`HudSpeedCluster`, `HudCurrentSpeed`, `HudLimitSign`, `HudSchoolZoneCue`, `HudVariableLimitSign`, `HudNextLimit` and
`HudConfirmLimit`; the stop timer stays top right; the confirm box's outline flashes twice and then marches (V3); and
**Approaching Limit** (`HudApproachingLimit`, option C) announces the coming limit - lower or higher, 15 s / 500 m, held 'now'
once reached until it is in force - in the stock MAX number's place, handing over to the confirm box or MAX there. Eight settings
then. **2026-10-12 (the owner's "d1 and d3, allow a toggle")**: the coming limit and the confirm are one card in the
MAX number's place, in the style **Limit Change Style** (`HudLimitStyle`, an INT, not a toggle) picks - the **split
card** (D3, the default: the MAX held now small on the left, the coming limit big on the right with a red bar along
its top filling as it comes; the confirm's target dashed with a 'press - to set 100' footer; on the press the target
slides into the stock MAX digits' place and grows to their size) or **stock-plus** (D1: the number always in the stock
MAX digits' place - a see-through card with a draining bar while it comes, a solid MAX-size card with a breathing
outline and 'press [-] to set 100' on MAX's line while it waits, dissolving into the stock MAX on the press). Design A's
dashed box and pill, V3's march round it and option C's dashed box and pill are gone; the prompt names the speed the
press sets. The shared logic (what is shown, when, and every animation's clock) is decided once, in `HudRendererSP`, as
a `hud_model.MaxCard`; only the two drawers (`hud_draw.split_card`, `hud_draw.stock_plus_card`) differ. **Lane Change Block Tile** (`HudLaneBlock`, 2026-10-12, the owner's option 3; since 2027-01-01 **No Lane Change Sign**, below) shows a refused lane change - a road edge (RELC)
or a car in the blind spot - as a small tile on the blinker's side instead of the orange alert, silent until a
nudge is refused (one chime, two flashes, at most once in 2 s); it touches selfdrived (the two block alerts dropped, the chime) and
DesireHelper (`nudge_refused`), never the refusal. Its fix to the mici 'changing lanes' arrow (`alert_renderer.py`, the
side from the model) is behind no setting: with every key off the screen is the stock one but for that arrow. Ten settings then; push13 adds **Camera Alerts** (`HudCameraAlerts`, on by default; NSW speed cameras below) and **Radar Dots** (`HudRadarDots`, off by default; below): twelve; release13 adds **Close Follow Mark** (`HudCloseFollow`, on by default; area CF): thirteen. The changelog entries are in `docs/CHANGELOG_SERIAL_STEERING.md` (2026-10-03, 2026-10-04, 2026-10-06, 2026-10-09,
2026-10-12, 2026-12-26, 2026-12-27). **2026-12-26 (`hud-1226`, the owner's screens after the first openpilot 1.0 drives)**: the black
side panel is upstream's again, on the left, with the face, the longitudinal indicator and the wheel in it (the sync had
kept it on the right on this car, decision D8 (a), which left those three over the camera picture); the rail and the ball
are top right on the picture, with a dark edge that reads on a bright sky; a stop's 'take control' is the orange wheel and
nothing over the road; 'turn exceeds limit' is a small orange banner and the wheel (`hud_model.STEER_LIMIT_ALERT`); and the
parts keep off each other in every state. **2026-12-27 (the owner, after the drawings of the day before)**: the **stop
timer** and the rail's **planned stop** are removed, with `HudStoppedTimer`, `HudPlannedStop` and `hud_cluster.py`;
upstream's white bar across the lane shows where the driving model would stop, on this car as on every other (the sync had
hidden it here, decision D9), so nothing was left top right but the curve and the ball. The bar's strength says whether
openpilot brakes for that stop (the owner: 'make the bar fainter when its not braking'): 1.0 while it does, `STOP_FAINT`
(0.45) otherwise - lane centering only, gas pressed, disengaged, the set speed or a car ahead deciding while the model
hardly brakes, or a missing or stale message. Upstream's is 1.0 in every engaged state and 0.6 while disengaged. The rule
is `StopPoint.update_braking()`: `carControl.longActive`, a plan that brakes (`aTarget` < 0), and a model that asks for at
least `STOP_BRAKE_SHARE` (half) of it itself. Not `longitudinalPlanSource == e2e`, the rule of the removed figure: the source
only names the lowest of the planner's candidates, so a car well past the light that asks for 1.50 m/s² where the model asks
for 1.25 took the name for 1.3 s of a stop. `STOP_BRAKE_HOLD` (0.3 s) covers the plan, not the pedals. Replayed on 121 full
recordings, 297 s of braking with the bar on the screen: no change but the pedals changing hands (48), never faint while
braking for the stop (the old rule: 1.6 s), and at the faint strength 0.27 s after the driver takes the pedals; the source
alone, with no hold, was faint 7 times more. The planner of openpilot 1.0 on 29 pieces of them: the same (11 changes). Three
corrections to it in the mici `model_renderer.py`, on every car: `_update_lead_bars()`
draws it at the path (`self._camera_offset - path_y`; upstream passes 0.0, straight ahead of the car, though the bar's ends
are measured from the path); `StopPoint` holds a bar that is up while the plan still slows below `STOP_HOLD_SPEED`
(2 m/s) and its place is ahead (upstream drops it whenever the plan stays above `STOP_SPEED`, 1 m/s); and the road view draws
it (`draw_stop_bar()`) after its bottom fade, like the radar dots, not before it. The fade takes more off a near bar than
`STOP_FAINT` does: on a grey road (90 of 255) under it a bar at 1.0 is 251 when it lies 20 m ahead and 84 at 9 m, one at 0.45
is 161 at 20 m, so openpilot still braking looked like not braking. **'Every setting off = the stock screen' has this one bar as its
exception, in four things: its place on a bend, its hold, its strength, and that it lies over the fade.** The
strength is behind no setting because it is what the bar means, not a piece of the HUD: a bar that says 'braking' under one
setting and nothing under another is worse than either, and with every setting off the driver still has to know who stops the
car. On a merge: drop each of the three corrections if upstream has fixed it, else re-apply it; keep the strength unless
upstream's bar says who brakes. `test_hud_road.py` has a test for each. **Car and Distance Bars**
(`HudDistanceBars`, OFF by default) brings back upstream's car and distance bars in the black side panel, which are hidden
as installed because the owner's dash shows them; the face and the wheel stay where they are, and `hud_panel.free_area()`
is the empty place between them, where the new speed limit and the curve go (next paragraph). The small 'take control' prompts turn the wheel orange also while openpilot does not steer
(cruise on, lane centering off) or the driver overrides, where upstream's rule leaves it white. Eleven toggles
now, all on by default but Radar Dots and Car and Distance Bars; the stock screen is every piece off **and** Car and Distance
Bars on. The gateway icon is the fork's first PNG of its own: `.gitattributes`
exempts it from Git LFS by path, because LFS here is sunnypilot's GitLab, which the fork cannot push to - see
**Pushing** below before adding any other file an LFS pattern matches.

**The black side panel** (HUD, 2026-12-27, the owner's decision; `hud_bar.py`, `hud_panel.py`). The middle of the panel,
72 x 108 px between the driver's face and the wheel, is the one place for a new speed limit and for the curve. One thing at a
time, the first of these that there is:

| what | drawn | from |
|---|---|---|
| a question | the set speed one press gives, in a white box; under it 'press' and the green - or + key; above it, small and grey, 'still 80', the set speed now. Steady before the sign, the number flashing after it, with the dash | `longitudinalPlanSP.speedLimit.assist` `askKey`, `askTarget` (0: its number is out of date, nothing is drawn) |
| a press held for the sign | the number flashing with no box, a green tick and 'at sign' under it, 'still 80' above it | `armedLimit`, `armedTarget` |
| the curve | an arrow left or right and openpilot's speed for it | `hud_model.CurveState` (smart cruise control, or the bend ease) |
| a limit further on | the plain number, a small arrow down or up with the distance (steps of 50 m from 200 m up, `coming_distance()`), a line that runs out: red for lower, white for higher; 'now' and no line in the last 50 m where nothing is asked | `hud_model.ApproachState` (mapd's look-ahead) and `NowDelay` |

It has no state of its own but one: 'now' shows once it has lasted 0.2 s (`NowDelay`). The screen's run-down is in the last 50
m a few pictures before the planner's question arrives, and until then '50 m' stays. No number the planner has dropped is
shown either: while plannerd holds a new limit back for its second, `ApproachState` sees that from the map message itself
(`waiting_limit()`) and drops any other announced one, as `NowConfirm` does. The number flashes (0.4 s lit, 0.2 s at a
quarter) exactly while the planner's `flashSpeed` is not 0 (`hud_model.flash_speed()`), which is while the dash flashes; where the
planner keeps the dash steady on purpose (`flashQuiet`, `CAR-HONDA-ACCORD-9G-AU.md` 11.3) the number in the box is steady
too. A thing goes on the frame it is over: a question and a held press on
the frame carState's set speed is the number asked for, though the planner's last message still has them. An empty panel after a
question is the answer, and the stock MAX number shows a speed that has changed. An alert over the road never covers the
panel. With Car and Distance Bars on, or the speed dial of a car whose own cruise control has the pedals, or navigation in the
panel's place, it is drawn on a black patch over them while it lasts. Under navigation that column is where MAX goes too: a
question is drawn instead of MAX, anything else waits until MAX has gone; and an alert that draws nothing (the question's, a
changed set speed's, the stop's) leaves the map up, where upstream takes the map away for any alert. `HudApproachingLimit`
switches the coming limit, `HudCurve` the curve; the question and the held press show with `HudApproachingLimit` or
`HudCompactLimitPrompts`. Removed with it: both cards over the road, the choice between them (`HudLimitStyle`), the turn of a
card into MAX, and the right rail (`hud_rail.py`), so the confidence ball is upstream's again and close follow's mark has a
small file of its own (`hud_close_follow.py`). `camera (map)` has a fixed place, right of MAX's.
On a car whose own cruise keeps the set speed the question asks for a speed and not for a key: that stays a banner.

**The 'no lane change there' sign and the road edges** (HUD, 2027-01-01, the owner's choices from sheets of pictures;
`hud_lane_block.py`, `hud_road_edge.py`, both behind `HudLaneBlock`). While the blinker asks for a lane change that is refused, a grey
arrow runs into a white wall ('edge') or a small white car ('car'), on a 66 x 92 px black tab at the bottom of the road view: to
the left directly right of the steering wheel, grown out of the black side panel (one black shape, round only toward the road),
to the right in the corner, mirrored. Beside the map, where there is no panel, the left tab stands by itself at x 92, right of the
wheel's column. A refused nudge flashes the wall or the car orange twice, with selfdrived's one chime - but silently while the
speed limit's question is up and for up to 5 s after a set speed notice: they draw nothing over the road, so the sign stays, but
they are alerts at LOW and the chime is LOWER. The rules, in the order that matters:

1. **The wheel comes first.** The sign is never on it, and the wheel is on every frame what it is without the sign. The sign is
   gone on the frame an alert comes that draws something (the lane change's own aside), the wheel has a warning to show, or
   openpilot stops steering. The road view tells the HUD of the warning before the HUD draws: keep that order on a merge
   (`test_hud_lane_block.py`, `TestHooks`).
2. It shows what the model's message says, but not every flicker of it: at least `MIN_S` (1 s) once up if the request is dropped,
   a block that lets go for under `GAP_S` (0.2 s) does not end it, a change that starts ends it without that wait. Both ways it
   then fades for `FADE_S` (0.2 s).
3. It touches nothing: the ball is hidden low in its strip, below a confidence of about 0.46 - red, and most of orange - until the
   sign goes or it is well clear of it, above about 0.56 (`ConfidenceBallSP.gives_way()`), and close follow's mark is away, both
   for the right tab only. The left one beside the map is on the middle of upstream's steering arc, so the arc is hidden while it
   is up (`HudRendererSP._render()`). sunnypilot's own blind spot icon (`BlindSpot`, off by default) is drawn over either tab.

Road edges: none in normal driving. The green one, which stands in for a lane line the model hardly sees, stays, with a ramp
(lane line probability 0.5 to 0.25; upstream switches at 0.25) and 0.2 s in, 0.5 s out. The edge on the refused side is white
while the sign says 'edge' and orange with its flashes. With `HudLaneBlock` off: upstream's edges, and upstream's two alerts.

**Radar dots** (HUD, push13, 2026-10-24, `HudRadarDots`, markers `FORK(HUD)`) put every track the car's radar reports
(`radarTracks`, which upstream used to call `liveTracks`) on the comma 4's road view as a small dot, on the road under
the object. White is a track radard did not pick; cyan is radard's lead (a smaller cyan dot for a second lead on another
track); a cyan ring is the track the ELESYS clutter guard is holding the plan on (`held_lead.py`: the ring is where the
radar sees the object, the held lead's own distance is made up). A vision-only lead has no dot. It is a check on the
radar parser and the clutter guard, it only draws, and it is OFF by default, as Car and Distance Bars is (every other `Hud*` toggle is on): Settings >
toggles "radar dots" on the comma 4, and sunnylink Visuals > HUD "Radar Dots", read with the other HUD keys at most
once a second. Off, it costs nothing: `radarTracks` is not in the UI's shared SubMaster and no socket is open. On,
`radar_dots.py` opens its own conflated socket and reads it without a poller (a SubMaster's `update(0)` costs about
0.1 ms a frame even with nothing new), takes the points out of each message once, lays the dots out again only when
the tracks, the leads, the model path or the camera transform changed, and draws two 16-segment circles a dot; turning
it off closes the socket. The model renderer lays the dots out and the road view draws them right after its dark
bottom fade (still under the alerts): drawn under the fade, as first built, a track nearer than about 10-12 m - where
the clutter guard holds one, and where a stopped queue sits - was dimmed to nothing (push13 review). Not car-specific
(another car's tracks would draw too), but off by default, so no other car changes. Ported by hand from sunnypilot's
unmerged `visuals-radar-tracks` branch (its 23-line `radar_tracks.py`, param `RadarTracks`): the projection is our own
(the branch used `_map_to_screen`, which upstream's comma 4 lead bar removes), there is no `aRel`, the radar-to-camera
offset (1.52 m) is applied, and the leads are marked. If upstream ever merges that branch, keep this one and drop its
renderer and `RadarTracks`, or both draw. Upstream files carry one import, one construction and one layout call
(`mici/onroad/model_renderer.py`), one draw call after the fade (`mici/onroad/augmented_road_view.py`) and one toggle
(`mici/layouts/settings/toggles.py`; `driving.py` since 2026-12).

**Stock ACC mode** (C, 2026-10-04, markers `FORK(HONDA_ACCORD_9G_AU)`): the `HondaElesysStockAcc` toggle, offroad only.
The car's ACC does gas and brake, openpilot steers only, the panda forwards every frame (param 68). Off by default, and
off is byte-identical to before. All of it - the hook, the panda branch, MADS, the settings snapshot, the banner, the
toggles - is in [CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) section 15.

**KTuner coexistence** (C, 2026-10-19, branch `ktuner`, markers `FORK(HONDA_ACCORD_9G_AU)`): while another diagnostic
tool talks on the car bus and the car is parked, the comma stays stock (card holds its first `controls_update`, or
pandad leaves the car mode for `noOutput`), resuming by itself 10 s after the tool goes quiet (30 s, then 60 s, for a
tool that keeps coming back within 2 minutes); and if the car bus ever goes bus-off in the car mode, pandad drops to
`noOutput` in the same poll and stays out until the key is switched off (the ignition off and pandad offroad). "Stock" is always a mode change: the stand-down and stock ACC mode are not edited, and opendbc and the panda are
not changed. All of it - `diag_tool_guard.py`, `car_bus_guard.h`, `car_stock_alert.py`, the hooks, the two params,
the four events - is in [CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) section 16.

**NSW speed cameras** (area **NSW-CAMERAS**, push13, 2026-10-24, branch `nswcam`, markers `FORK(NSW-CAMERAS)`): a
display-only heads-up on the comma 4 - a small camera, how far it is and 'camera (map)' ('red-light cam (map)', 'school
cam (map)') at the top, right of where MAX shows, from about 400 m before a fixed speed, red-light(-speed) or
school-zone camera on the road ahead in the car's direction. It never changes the speed and makes no sound. The
locations come from OpenStreetMap (one Overpass query in the weekly NSW data Action; ~370 cameras), ride in the same
`nsw_zones.npz` as the speed zones (index format still 2: older cars ignore the extra arrays), are snapped at build time
onto the TfNSW line each camera stands on, and are found on the device by the zone matcher's own walk along the matched
road - so a camera on the other carriageway, a side road or the cross street at a junction is never announced. mapd
publishes the camera ahead once a second as `customReserved12` (logged, in every qlog); the HUD reads it behind
`HudCameraAlerts` (on by default). Not car-specific: it needs the NSW zones on (not Off) and a comma 4. Legal in NSW:
the ban is on devices that detect or jam speed-measuring equipment (Road Transport Act 2013 s 119); camera locations
are published by Transport for NSW itself, and its own Speed Adviser app warns of camera zones by GPS. Locations are
(c) OpenStreetMap contributors, ODbL - credited in the release, the manifest, `ATTRIBUTION.txt` and the maps page.
Average-speed zones and mobile cameras are not shown (OSM does not describe the zones; mobile cameras are not mapped).
The weekly Action needs a small change in SoRadGaming/openpilot that is NOT made yet, and until it is made nothing
shows in the car (the published index has no camera layer): see
[NSW-SPEED-ZONES.md](NSW-SPEED-ZONES.md#speed-and-red-light-cameras-map-data).

| St | Path | Area | What the fork changes | Upstream commits | Last merge |
|---|---|---|---|---|---|
| M | `.gitattributes` | HUD | One `FORK(HUD)` block at the end: `openpilot/sunnypilot/selfdrive/assets/icons_mici/gateway.png -filter binary`, so the fork's icon is a plain git object, not an LFS pointer whose object would never reach the car. Upstream file: a pattern upstream adds above it cannot undo it (later lines win). | 0 | new |
| M | `.gitmodules` | — | Points the `opendbc` submodule URL at `SoRadGaming/opendbc` and adds `branch = sp-master`. | 0 | auto |
| M | `opendbc_repo` (gitlink) | — | Pins the merged `sp-master`, not upstream's `f95f996f`. | 0 | submodule conflict |
| A | `CHANGELOG-elesys.md` | C | History of the longitudinal work. | 0 | clean |
| A | `FEATURES-elesys.md` | C | Plain-English guide for the driver. | 0 | clean |
| A | `docs/CHANGELOG_SERIAL_STEERING.md` | B (+A) | Serial-steering and gateway changelog. | 0 | clean |
| A | `docs/SP_GATEWAY_FIRMWARE.md` | B | Board-side receive spec. | 0 | clean |
| A | `docs/SP_HUD_STATUS.md` | B | SP-PROTOCOL, openpilot side. | 0 | clean |
| A | `docs/fork/README.md`, `GATEWAY-UPDATE.md`, `LKAS-GATEWAY-PROTOCOL.md`, `CAR-HONDA-ACCORD-9G-AU.md` | — | These documents. | 0 | clean |
| A | `docs/fork/BRAKE-LAMP-RELAY.md` | BLR | The BLR-v1 board's data side: its telemetry, card, the `Blr*` params, and the E.7 rule (branch `blr`). | 0 | new (blr) |
| A | `docs/fork/UPSTREAM-2026-09.md` | — | What the 2026-09 sync brought. | 0 | added in the merge |
| A | `docs/fork/COMM-ISSUE.md` | COMM | The communication alert that was the storage: cause, fix, audit, diagnostics, proof (push12); section 9 the same alert from a full CPU core 4 (push16); 9.13 the rlogs of 15d and 158 (2026-10-29). | 0 | new (push12) |
| A | `docs/fork/STORAGE.md` | ST+UPD | Room on /data and what the storage is doing: the deleter's parked / driving policy and the diagnostics (push16); section 7 the parked writer, updated's copy of itself every 1.5 h, and its fix (push17). | 0 | new (push16) |
| A | `docs/fork/RED-LIGHT-STOPS-2026-11.md`, `docs/fork/DRIVES-17F-183-2026-11.md` | C+SG | The red-light stops and Fix A (2026-11-04); drives 17f-183, the pull-away study and the stop-gap governor (2026-11-10). Each as written, with a note at the top that its fixes shipped in push19. | 0 | new (push19) |
| A | `docs/fork/UPSTREAM-2026-10.md` | — | The 2026-10-29 upstream review (before any merge). | 0 | new (push19) |
| M | `openpilot/cereal/custom.capnp` | A+B+C+HUD+CF+BENDS+NSW-CAMERAS+LBA | Adds `CarControlSP.lateralControl @5` (B; since 2026-10-12 with `steerSaturated @3`), `CarStateSP.linbusGateway @1` (fields @0–@18 and, since 2026-10-06, `grantSeq @27` B; since 2026-10-12 `blinkerCapped @28` B; @19–@26 A) and `CarStateSP.driverTorqueStale @2` (B). Since 2026-10-01 also `OnroadEventSP.EventName` `lkasGatewayEpsLatched @26` and `lkasGatewayEpsLatchedReminder @27` (B). Since 2026-10-03 also `CarStateSP.vsaFault @3`, `vsaStoredFault @4` and `OnroadEventSP.EventName` `vsaFault @28`, `vsaStoredFault @29`, `vsaFaultAnnounce @30` (C, the VSA's own fault). Since 2026-10-04 also `OnroadEventSP.EventName` `hondaElesysStockAcc @31` (C, the stock ACC mode's startup banner). Since 2026-10-12 (HUD) also `ModelDataV2SP.laneChangeNudgeRefused @3 :Bool` and `OnroadEventSP.EventName` `laneChangeNudgeRefused @32` (the lane-block sign's chime). Since 2026-10-19 (C, KTuner) also `OnroadEventSP.EventName` `diagnosticToolStock @33`, `carBusOffStock @34`, `carBusOffAnnounce @35`, `carBusOffDisengage @36`. sla-flash (2026-10-19, SL): `LongitudinalPlanSP.SpeedLimit.Assist` `nowKey @5` .. `armEnd @12`, `CarStateSP.speedLimitNow @5 :SpeedLimitNow` (`consumedSeq`, `consumedLimit`, `consumedPlus`) and `CarControlSP.speedLimitNowFlash @6 :Float32` (see the ordinal table below). limit-1227 (2026-12-27, SL): `Assist` `askKey @13 :Int8`, `askTarget @14 :UInt16`, `flashSpeed @15 :Float32`, `flashQuiet @16 :UInt8`. BLR (push11, 2026-10-21, `FORK(BRAKE-LAMP-RELAY)`): `CarStateSP.brakeLampRelay @6 :BrakeLampRelay` (fields `@0`-`@22`, diagnostics only; BRAKE-LAMP-RELAY.md) - branch `blr` had written it as `@5`, which sla-flash took first. push13 (CF, `FORK(CLOSE-FOLLOW)`): the reserved `CustomReserved10` filled - close follow's log, fields `@0`-`@32` (release13 adds `switchOn @33`, `live @34`, `tightening @35`, `pitchFiltered @36`, `ttc @37`, `hardBrakeHold @38`; its review `raised @39`, `gapCloser @40`, `scheduleSpeed @41`; its verification's round 2 `realDeficit @42`, `realWeight @43`, `pullAway @44`) and the enum `CloseFollowInhibit` (release13 adds `leadHardBrake @23`, `downhill @24`, `closing @25`; round 2 `realGap @26`, `pullAway @27`), published as `customReserved10`; the struct keeps its name so the service keeps its. push13 (BENDS, `FORK(BENDS)`): `CustomReserved11` filled - the bend ease's log, `@0`-`@10`, published as `customReserved11`. push13 (NSW-CAMERAS): `CustomReserved12`, the camera ahead (its own row below). Each push13 feature has a reserved struct of its own; none is shared. leadbrake (2026-10-24, LBA, `FORK(LEAD-BRAKE)`): `CustomReserved13` gets its fields `mode @0` .. `camera @20` (the struct and the Event field keep their reserved names). 2026-10-31 (BLR): `OnroadEventSP.EventName` `brakeLampBoardOffline @37`, `brakeLampBoardLatched @38`, `brakeLampsNotLighting @39`, `brakeLampsStuckOn @40`, `brakeLampBoardReminder @41` (`brake_lamp_alert.py`). | 0 | auto |
| M | `openpilot/cereal/log.capnp` | UP | 2026-10-30: `LongitudinalPlan.accelBoost @40 :Float32`, upstream's line from commaai/openpilot#39015 (the gas override boost's total). | - | new (2026-10-30) |
| M | `openpilot/cereal/services.py` | CF+BENDS+NSW-CAMERAS+LBA | push13, each under its feature's marker: `customReserved10` (`FORK(CLOSE-FOLLOW)`, logged, 20 Hz, every 10th in the qlog), close follow's log from plannerd; `customReserved11` (`FORK(BENDS)`, logged, 20 Hz, every 2nd in the qlog), the bend ease's log from plannerd; `customReserved12` (`FORK(NSW-CAMERAS)`, logged, 1 Hz, every one in the qlog), the camera ahead from mapd. leadbrake (2026-10-24), `FORK(LEAD-BRAKE)`: `customReserved13` (logged; up to 20 Hz - only frames where the assist is active, has a raw decel under its threshold or an open episode, and 1 Hz otherwise - every one in the qlog, decimation 1). 2026-12: close follow is `customReserved15`; upstream took 10 for `gpsLocationSP`. | - | new (push13) |
| M | `openpilot/common/params_c.cc` | UF | `params_keys_by_flag()` points its results into the handle's own key list. It used to fill them from `return_string()`, which keeps one string per thread, so `Params().all_keys(flag)` returned garbage for every flag but `ALL` and sunnylink backup/restore (`all_keys(ParamKeyFlag.BACKUP)`) got corrupt keys or a `UnicodeDecodeError`. The function came in with sunnypilot's 2026-08-13 sync (`7461f70fd`) on top of upstream's ctypes params (`74ac5ef9a`); commaai has no by-flag path. Unfixed upstream as of sunnypilot `a5f44653d`. | 0 | added in the merge |
| M | `openpilot/common/hardware/comma/agnos.py` | UPD | An optional `progress_cb` (last, default `None`) on `extract_compressed_image()`, `flash_partition()` and `flash_agnos_update()`, and `on_chunk` on `StreamingDecompressor`: compressed bytes received over `Content-Length` per 1 MB chunk, weighted across partitions by size. Without a callback every call is upstream's. Upstream file. | 0 | new |
| M | `openpilot/common/params_keys.h` | A+B+C+SL+UPD+HUD+CF+BENDS+LBA | Adds 9 `EpsLkas*` keys (A; `EpsLkasFlashPhase` and `EpsLkasFlashCancel` since push9, the update screen), 5 `HondaDyn*` keys and `HondaElesysGasLawV2` (C; the 7 pedal-gain and aero keys were removed in 2026-10), and `SpeedLimitMapStrict`, `OsmAutoUpdateWeekly`, `OsmLastCompleteDate` (SL), and `MadsEmergencySteerDisable`, `MadsEmergencySteerRate` (B, the fast-wheel takeover's settings), and `UpdaterDownloadProgress` (UPD), and the `Hud*` settings of round 5 (HUD: `HudStoppedBanner`, `HudCurve` from 2026-10-03, `HudCompactLimitPrompts`, `HudCompactDisengage`, `HudCompactTurn` from 2026-10-04, and `HudApproachingLimit`, added in round 5, 2026-10-09; plus `HudDistanceBars`, 2026-12-27, which removed `HudStoppedTimer`, `HudPlannedStop` and `HudLimitStyle`, the INT of 2026-10-12; round 5 removed the other seven - `HudSpeedCluster`, `HudCurrentSpeed`, `HudLimitSign`, `HudSchoolZoneCue`, `HudVariableLimitSign`, `HudNextLimit`, `HudConfirmLimit` - which are no longer registered), and `NswZonesStatus` (NSW-ZONES, round 5: PERSISTENT, STRING, not BACKUP), and `HondaElesysStockAcc`, `HondaElesysStockAccSaved` (C, stock ACC mode, 2026-10-04), and `HondaElesysPumpC1b` (C, pump rule C1b, 2026-10-06; it replaced batch 3's `HondaElesysPumpV6`, which is no longer registered). Batch 3's `HondaElesysBrakeLawV2` (2026-10-05) went with brake law v2 in round 5 (2026-10-09) and is no longer registered either. Since 2026-10-12 also `HudLaneBlock` (HUD, the lane-block sign; PERSISTENT, BACKUP, BOOL, "1"; read by the UI and by selfdrived). Since 2026-10-19 (C, KTuner) also `DiagToolStock` (card -> pandad, selfdrived; CLEAR_ON_MANAGER_START, CLEAR_ON_ONROAD_TRANSITION, CLEAR_ON_OFFROAD_TRANSITION) and `CarBusOffStock` (pandad -> selfdrived; CLEAR_ON_MANAGER_START, CLEAR_ON_IGNITION_ON), both BOOL, in one marked block after `EpsLkasFlashTrace`. BLR (push11, 2026-10-21): the 10 `Blr*` keys, the `EpsLkas*` set's twins with the same lifetimes, in one `FORK(BRAKE-LAMP-RELAY)` block right after KTuner's. push13 (CF): `CloseFollowMode` (PERSISTENT only, INT, "1"; 0 off, 1 shadow, 2 live; no UI set it), one `FORK(CLOSE-FOLLOW)` block before `CompletedSunnylinkConsentVersion` - replaced in release13 by `CloseFollow` (PERSISTENT | BACKUP, BOOL, "1": the user's switch, on live, off shadow) in the same block; `CloseFollowMode` is no longer registered. release13 (HUD): `HudCloseFollow` (PERSISTENT, BACKUP, BOOL, "1", close follow's mark) after `HudCameraAlerts`, under its own `FORK(HUD)` comment. push13 (BENDS): `BendEaseMode` (PERSISTENT, BACKUP, INT, "1"; 0 off, 1 shadow, 2 live; sunnylink Vehicle > Honda), one `FORK(BENDS)` block after `HondaElesysStockAccSaved`. push13 (HUD, 2026-10-24): `HudRadarDots` (PERSISTENT, BACKUP, BOOL, "0": the radar dots, off by default). leadbrake (2026-10-24, LBA): `LeadBrakeAssistMode` (PERSISTENT, INT, "1"; not BACKUP; set from sunnylink); lead-0101 (2027-01-01): default "2", and `LeadBrakeAssistModeMigrated` (PERSISTENT, STRING, "0.0"; not BACKUP) after it. limit-1227 (2026-12-27, SL): `SpeedLimitDashFlash` (PERSISTENT, BACKUP, BOOL, "1"). 2027-01-01 (C): `ElesysSpeedHold` (PERSISTENT, BACKUP, BOOL, "1"), after `ElesysAccelBoost`. 2027-01-02 (C): `HondaElesysSoftLetGo` (PERSISTENT, BACKUP, BOOL, "0"), after `HondaElesysPumpC1b`. | 0 | auto |
| M | `openpilot/common/tests/test_params.py` | UF | `test_params_all_keys_by_flag`: `all_keys(flag)` for `BACKUP`, `PERSISTENT` and `CLEAR_ON_MANAGER_START` equals the keys `params_keys.h` gives that flag, all ASCII. | 0 | added in the merge |
| M | `openpilot/selfdrive/car/card.py` | A+C | A: `stage_board_firmware()`, `write_board_firmware()` and `log_flash_trace()`, called from `params_thread` (staging from `state_publish`). C: `get_car(..., skip_fw_query=bool(fixed_fingerprint))`; since 2026-10-03 (`FORK(HONDA_ACCORD_9G_AU)`) `state_publish()` sends `carStateSP` before `carState`, so selfdrived, which blocks on `carState` and polls `carStateSP` with `sm.update(0)`, never reads the previous frame's (the VSA fault's onset alert depends on it). Since 2026-10-04 (C) a `LongSettingsRestore` built right after `CarParamsPersistent` is written and updated from `params_thread`: the stock ACC mode's settings put back for good once `CarParamsPersistent` has held this drive's CarParams for 3 s (the UI deletes from what it last read). Since 2026-10-19 (C, KTuner fix 1) four marked lines and one import: `DiagToolGuard` built in `__init__` (inheriting `DiagToolStock`), its `update()` right after `self.sm.update(0)` in `state_update()` (a `cloudlog.event` on each transition), `initialized = initialized and not (self.diag_guard.stock and not self.initialized_prev)` in `step()` (it holds only the FIRST `controls_update`), and `write_diag_stock()` in `params_thread`; `controls_update()` itself is unchanged (`test_card_diag_hook.py` pins its AST hash). sla-flash (2026-10-19, SL): passes `sm.alive['longitudinalPlanSP']` to `update_speed_limit_assist()` and writes the 'now' presses card took onto the `CS_SP` builder (`cruise_ext.write_speed_limit_now()`). BLR (push11, 2026-10-21, `FORK(BRAKE-LAMP-RELAY)`): `BlrBoardParams` (`blr_board.py`) built in `__init__`, `stage(CS_SP)` at the end of `state_publish`, `write()` in `params_thread`; `log_flash_trace()` emits `BlrFlashTrace` too (`blr flash trace ...`), the EPS's lines unchanged. push16 (`FORK(CPU)`): `main()` runs card on core 6 instead of upstream's core 4 (`config_realtime_process(6, Priority.CTRL_HIGH)`), off the core controlsd and selfdrived fill (COMM-ISSUE 9.3). | 0 | auto |
| M | `openpilot/selfdrive/car/cruise.py` | SL | `_update_v_cruise_non_pcm()` (2026-10-05, `FORK(SPEED-LIMIT)`): keeps the set speed from before a button's change (`v_cruise_kph_prev`), and after upstream's clip restores it when `update_speed_limit_assist_pre_active_raise_blocked()` (`cruise_ext.py`) says a wrong-way press at the confirm prompt raised it. Two marked places; with no prompt up every press is upstream's. Since 2026-10-06 a third: the call to `update_speed_limit_assist_pre_active_confirmed()` also passes `self.button_timers[button_type]` (how many frames ago the button went down), for the confirm grace. Upstream file. limit-1227 (2026-12-27), a fourth: `update_button_timers()` calls `speed_limit_key_down()` (`cruise_ext.py`) on the frame a button goes down. | 0 | new (2026-10-05) |
| M | `openpilot/selfdrive/car/helpers.py` | B+COMM | `convert_carControlSP()` rebuilds `lateralControl`. push16 (`FORK(CPU)`): `convert_carControlSP()` builds the same dataclasses without `to_dict()` from a plan made from the schema (`_CC_SP_NESTED`, `_carControlSP_plan`), and falls back to upstream's, renamed `convert_carControlSP_general()`, for a message with `params` or a schema it does not know (COMM-ISSUE 9.4). | 0 | auto |
| A | `openpilot/selfdrive/car/tests/test_convert_carcontrolsp_fast.py` | COMM | push16: the fast and general paths equal, type for type and bit for bit, on route 157 (when its rlogs are on the machine), the edge cases and a fuzz (12). **Removed 2026-12**: upstream hands card the capnp reader (sunnypilot #2146), so there is no conversion. `test_car_control_sp_seam.py` covers the reader. | - | new (push16) |
| A | `openpilot/selfdrive/car/tests/test_car_control_sp_seam.py` | B (+A) | Every nested `CarControlSP` struct, and the firmware fields, through the capnp→dataclass seam (1 test). | 0 | new→moved |
| M | `openpilot/selfdrive/controls/controlsd.py` | B (+C) | Subscribes `carStateSP`, calls `LaC.set_linbus_gateway(present, actuating)` before `LaC.update()`, and calls `run_ext(sm, pm, lac_log, LaC)`. Round 8 review (2026-10-20, area C, `FORK(HONDA_ACCORD_9G_AU)`): `self.elesys_pid_floor = CP.brand == 'honda' and elesys_pid_floor_applies(CP, CP_SP)`, and after `get_pid_accel_limits()` the floor `elesys_pid_accel_min(CP, CP_SP, calibrated_pose pitch)`: on a climb lowered by g*sin(pitch), never below -4.0, -4.0 without a pose (CAR doc 7.12). push14 (CF, `FORK(CLOSE-FOLLOW)`): `hudControl.leadDistanceBars = lead_distance_bars(personality, selfdriveStateSP.closeFollowOneBar, self.four_bars)` (`distance_bars.py`: 4 / 3 / 2 / 1 on the Elesys Accord with openpilot longitudinal outside stock ACC mode, upstream's personality + 1 everywhere else). | 0 | CONFLICT |
| A | `openpilot/selfdrive/controls/lib/accel_boost.py` | UP | 2026-10-30: commaai/openpilot#39015's `AccelBoost` as merged, except that `update()` takes the planner's `is_e2e` for upstream's `experimentalMode` (its gate until #39097 removed chill): a press counts only if the model was a candidate and the limit on the frame before it (a press already counting finishes if DEC goes to acc, as upstream's does if experimental mode is switched mid-press). **2026-12: upstream's file**, a boost by personality; the gas-override boost is gone upstream (#39306). The fork only gates it: never called on `HONDA_ELESYS` unless `ElesysAccelBoost` is set. | - | new (2026-10-30) |
| M | `openpilot/selfdrive/controls/lib/desire_helper.py` | B+C+HUD | B: `update(..., driver_torque_stale=False)` last, by keyword. C: `NUDGE_FIRM`, `NUDGE_HOLD_FRAMES` and `DesireHelper(car_fingerprint)`. HUD (2026-10-12, the lane-block sign): `nudge_refused` - a nudge that would have started the change (`torque_applied` after the stale guard and `NUDGE_FIRM`) but for a block, held until the wheel has been let go for `NUDGE_RELEASE_FRAMES` (4; frames with a stale torque do not count as let go), only in preLaneChange; `refusal_armed`/`release_frames` re-armed by a new blinker or a change that starts. After the review (same day): it rises at most once in `NUDGE_REFUSED_GAP_FRAMES` (40, 2 s; `refusal_gap`, counted every frame whatever the state) - a nudge inside it is refused silently (`refusal_announced` False) and must be let go before the next one counts; the limit is here, not in selfdrived, because the chime and the sign's flash both follow this flag's rising edge. The refusal itself is untouched. push13 (C, the lane-change floor, `FORK(HONDA_ACCORD_9G_AU)`): `LANE_CHANGE_SPEED_FLOOR` (`HONDA_ACCORD_9G_AU`: 52 km/h) and `LANE_CHANGE_FLOOR_HYST` (1 km/h); `__init__` sets `lane_change_speed_min` and `lane_change_speed_drop` (both upstream's `LANE_CHANGE_SPEED_MIN` on any other car); in `update()` upstream's `below_lane_change_speed` compares with the first, preLaneChange is dropped under the second (`below_lane_change_drop_speed`), and the start from preLaneChange also needs `not below_lane_change_speed` (always true on other cars). laneChangeStarting is upstream's. Three marked places. | 0 | CONFLICT |
| M | `openpilot/selfdrive/controls/lib/drive_helpers.py` | C | `should_stop(v_ego, a_target, v_ego_stopping=None)`: a per-car stopping speed; `None` keeps upstream's 0.3. | 0 | added in the merge |
| M | `openpilot/selfdrive/controls/lib/latcontrol.py` | B | Adds `LINBUS_I_CARRY_MAX`, `LINBUS_I_HOLD_TAU`, `set_linbus_gateway()`, `_linbus_integrator_gate()` and `integrator_frozen`. | 0 | auto |
| M | `openpilot/selfdrive/controls/lib/latcontrol_torque.py` | B | `freeze_integrator ... or linbus_hold`. | 0 | auto |
| M | `openpilot/selfdrive/controls/lib/longcontrol.py` | C | Stopping-exit debounce (`STANDSTILL_SPEED`, `STOPPING_EXIT_DEBOUNCE`), keyed on `HondaDynamicTuningEnabled`; the stopping ramp from `STOPPING_DECEL_RATE`. | 0 | CONFLICT |
| M | `openpilot/selfdrive/controls/lib/longitudinal_mpc_lib/long_mpc.py` | CF | push13, `FORK(CLOSE-FOLLOW)`: `set_weights(..., jerk_factor=None)` and `update(..., t_follow=None)` - an override of the personality's jerk factor and follow time for close follow's own MPC; `None` (every existing caller) is upstream's. The solver is not regenerated: the follow time was already a runtime parameter (p[4]). | - | new (push13) |
| M | `openpilot/selfdrive/controls/lib/longitudinal_planner.py` | C+CF+LBA+UP+SG | Passes `v_ego_stopping=STOPPING_SPEED.get(CP.carFingerprint)` to both `should_stop()` calls. 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: `hasLead = real_lead(leadOne)`, so a held lead (radard's clutter guard, `held_lead.py`) shows no lead on the dash, in 0x500 or to shadow_learn (CAR doc 5.3). Round 8 (2026-10-20), `FORK(HONDA_ACCORD_9G_AU)`: `self.reentry_ramp = ReentryRamp(dt) if reentry_ramp_applies(CP, CP_SP) else None` in `__init__`, and after the candidates' `min()` `output_a_target = self.reentry_ramp.update(...)` with the MPC's plan and the minimum of its trajectory, the gas and `lead_decel()` of the leads (`reentry_ramp.py`; `None` on every other car and in stock ACC mode, upstream's plan bit for bit; CAR doc 10.8). push13, `FORK(CLOSE-FOLLOW)`: `self.close_follow` (`close_follow.py`; `None` on every other car and in stock ACC mode; since release13 built with `read_mode(params)` of the user's `CloseFollow` switch and the `Params` handle it re-reads every 3 s and at every engage) and three calls - `update_mpc()` after the MPC solve and FCW (live: the trajectories it returns), `update_lift()` once the cruise candidate is known (live: the e2e candidate it returns), `finish()` after the candidates' `min()` - and `publish_deferred()` (release13, the push13 review's low: plannerd calls it after `driverAssistance`), which runs `run_deferred()` then `publish()`. In shadow (the switch off) the three calls only record their arguments and hand back the plan's own values; `run_deferred()` runs them once every message controlsd acts on is out, so close follow's second MPC solve never delays one. leadbrake (2026-10-24), `FORK(LEAD-BRAKE)`: `self.lead_brake = lead_brake_planner(CP, CP_SP, dt)` in `__init__` (`None` on every other car, in stock ACC mode and with `LeadBrakeAssistMode` 0); the MPC gets `radar_state` from `lead_brake.before_mpc()` (radarState itself in mode 1, the projected leadOne in mode 2; it is also handed `modelV2`, the camera's lead, and radarState's `logMonoTime`), and the re-entry ramp's `lead_decel()` reads the same (since lead-0101 also the lead `lead_brake.still_braking()` returns); after the candidates' `min()`, `lead_brake.after_plan()` with every candidate (the MPC's first: a different one than its own solution gives means another layer changed it, and the comparison is skipped); `publish()` ends with `lead_brake.publish()` (`customReserved13`). Merged with close follow (release13): close follow's `update_mpc()` is handed the same `radar_state` (`radar_state=radar_state`), so its MPC sees the lead the plan's own MPC saw. 2026-12, `FORK(HONDA_ACCORD_9G_AU)`: `self.mpc_radar_only = CP.carFingerprint in HONDA_ELESYS` in `__init__`, and `mpc_model = None if self.mpc_radar_only else sm['modelV2']`: on this car the MPC gets no model leads, so upstream's model/radar lead fusion (#39445, #39525) is off and `process_lead()` takes its radar-only path, push20's. Close follow's MPC and the lead brake's comparison are handed the same `mpc_model`. The owner's choice for now; upstream's on every other car (`test_radar_only_lead_elesys.py`). 2026-10-30, `FORK: commaai/openpilot#NNNNN` (UP): `A_CRUISE_MIN = -0.5` (#39060); `get_cruise_accel(..., a_cruise_prev, a_target_prev, ...)` with the falling bound from `min(a_cruise_prev, a_target_prev)` and `a_target_prev = self.output_a_target` taken before `update_targets()` (#39127); `self.accel_boost = AccelBoost()`, `output_a_target_e2e = self.accel_boost.update(..., is_e2e)` after the cruise candidate and before close follow's `update_lift()` (which lifts from the boosted accel), and `longitudinalPlan.accelBoost` (#39015). push19 (2026-11-11), `FORK(HONDA_ACCORD_9G_AU)`: `self.e2e_stop = E2EStopEntry(self.v_ego_stopping) if e2e_stop_applies(CP, CP_SP) else None` after `v_ego_stopping`, and after `is_e2e`, before cruise and the candidates, `output_should_stop_e2e = self.e2e_stop.update(...)` (the e2e candidate's stop flag only) with its `e2estop` cloudlog line; `FORK(STOP-GAP)` (SG): `self.stop_gap = StopGap(self.v_ego_stopping, dt) if (... stop_gap_applies(CP, CP_SP)) else None` after `lead_brake`, and after the re-entry ramp, before `output_should_stop`, `output_a_target = self.stop_gap.update(...)` with its `stopgap` cloudlog line. Both `None` on every other car, in stock ACC mode and with `HondaDynamicTuningEnabled` off. 2027-01-01, `FORK(HONDA_ACCORD_9G_AU)`: `self.speed_hold = SpeedHold(Params(), dt) if self.accel_boost_off and speed_hold_applies(CP, CP_SP) else None` at the end of `__init__`, and after the accel boost, before close follow's `update_lift()`, `output_a_target_e2e = self.speed_hold.update(...)` (`speed_hold.py`, CAR doc 10.9). | 0 | added in the merge |
| M | `openpilot/selfdrive/controls/plannerd.py` | SL+CF+BENDS+LBA | 2026-10-06, `FORK(SPEED-LIMIT)`: `sla.update_buttons()` also gets `selfdriveStateSP.buttonsPressed`, so the planner can date a press by when it went down (the confirm grace, `speed_limit_assist.py`). One marked line. sla-flash (2026-10-19): `sla.update_now_consumed()` with `carStateSP.speedLimitNow` beside it. push13, `FORK(CLOSE-FOLLOW)`: the PubMaster also carries `customReserved10` (close follow's log; sent only where close follow runs), and, `FORK(BENDS)`, `customReserved11` (the bend ease's log; sent only on HONDA_ELESYS with openpilot longitudinal) - one line, each with its marker. In `publish()` the bend ease's message goes out with `longitudinalPlanSP`, before shadow close follow's solve. release13 (`FORK(CLOSE-FOLLOW)`, the push13 review's low): `longitudinal_planner.publish_deferred(pm)` after `driverAssistance` is sent - close follow's deferred solve and `customReserved10` - so `driverAssistance` no longer waits for it. Upstream file. leadbrake (2026-10-24), `FORK(LEAD-BRAKE)`: `customReserved13` joins the PubMaster only when the planner built the lead brake assist. 2026-12: `customReserved15` for `customReserved10`. | 0 | new (2026-10-06) |
| M | `openpilot/selfdrive/controls/radard.py` | C | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: imports `elesys_radar_guard`; `get_lead(..., clutter_guard=None)` filters the camera match's candidates through `match_candidates()` and the low-speed override's tracks through `clutter_guard.override_confirmed()`, and with no lead turns a refused in-path track into a held lead (`hold_track()`, `hold_lead()`); `RadarD.clutter_guard` is an `ElesysRadarGuard` on `HONDA_ELESYS` (else `None`), updated once per frame (`update_tracks()` with `recv_frame['radarTracks']` and `v_ego_hist[0]`, `update_camera()`) and passed to both `get_lead()` calls. `None` is upstream's path, byte for byte (CAR doc 5.3). Round 8 (2026-10-20): `get_lead(..., long_range=False)`; with `long_range` and a guard, `clutter_guard.long_range_track()` after the match may replace a fallback to the camera's lead with a confirmed stationary track; `long_range=self.long_range` on the leadOne call only, `RadarD.long_range` = `long_range_applies(CP, CP_SP)` (op long, not stock ACC mode; round 8 review). | 0 | new |
| A | `openpilot/selfdrive/controls/tests/test_accel_boost.py` | UP | 2026-10-30: `AccelBoost` against upstream's as merged (random runs, with `experimentalMode` for `is_e2e`) and its rules - 0.05 a press over 2 s, the 0.2 cap, eligibility latched before the press, chill and DEC's acc phases, the disengage, the speed scale, the fade - and the real planner: presses raise the plan and `accelBoost`, never past the MPC or the cruise accel, chill bit for bit; its constants against upstream's literals (13 tests). **Replaced 2026-12** by the tests of that gate. | - | new (2026-10-30) |
| A | `openpilot/selfdrive/controls/tests/test_cruise_accel.py` | UP | 2026-10-30: the cruise accel's jerk bound (#39127) and its -0.5 floor (#39060): a set speed lowered behind a braking plan, rising unchanged, the SCC-V trap, through the real planner (8 tests). | - | new (2026-10-30) |
| A | `openpilot/selfdrive/controls/tests/test_stopping_debounce.py` | C+SG | The debounce and the stopping tune (17 tests); push19 `TestStopHelpersBuildGate` (3, through the real planner and MPC): both stop helpers built only under the soft stop's gate, the red-light entry changing the stop flag only, the governor's first lift within its allowance; the review's 3: reset_state reaching both, the governor reading the pitch not the roll, the planner's stop flag the toggle-off planner's at rest once the model's flag drops (23 tests). | 0 | new→moved, then rewritten |
| A | `openpilot/selfdrive/controls/tests/test_elesys_pid_floor.py` | C | Round 8: the real `LongControl` with this car's -3.2 PID floor (opendbc `interface.py`): the windup at full brake stops at the floor, the same full brake, a quicker release, bit-identical above the floor; since the round 8 review on a climb the floor follows the pitch with the brake as full as with -4.0, and the controlsd hunk pinned (6 tests; CAR doc 7.12). | - | new (round 8) |
| M | `openpilot/selfdrive/locationd/calibrationd.py` | UF | 2027-01-01, `FORK(UPSTREAM-FIX)`: #39701's buffer on calibrationd's own `sm.all_valid()`. #39701 leaves it out, and one invalid `cameraOdometry` on the cycle calibrationd sends (one in five) then makes `extrinsicsCalibration` invalid for 250 ms: five bad cycles in locationd, which its own buffer must not hide, and `vehicleParameters` invalid with it. Alive and frequency checks as before. If #39701 lands without it, keep these lines. | 0 | new (2027-01-01) |
| M | `openpilot/selfdrive/locationd/helpers.py` | UP | 2027-01-01, commaai/openpilot#39701 (open): `update_msg_invalid()` and its limit and recovery, in one place for locationd and calibrationd (the pull request has them in `locationd.py`). | 0 | new (2027-01-01) |
| M | `openpilot/selfdrive/locationd/locationd.py` | UP | 2027-01-01, commaai/openpilot#39701 (open): `inputsOK` goes False on the third invalid cycle in a row (100 ms after the first; valid and invalid in turn 400 ms) and not on the first. It starts at the limit, so the start is as before; `if valid:` before `handle_log()` is untouched. Three lines. On the merge that brings #39701 take upstream's. small-0101: commaai/openpilot#39732 (open), two lines: the count of rejected observations stops at its limit, so that `inputsOK` is back 10 s after a fault however long it was. On the merge that brings it take upstream's. | 0 | new (2027-01-01) |
| M | `openpilot/selfdrive/locationd/torqued.py` | C (+B) | `FORK(HONDA_ACCORD_9G_AU)`: the initial `latAccelOffset` is `CP.lateralTuning.torque.latAccelOffset` when the tuning is torque, else 0.0 (2026-10). `configure_torque_tune()` sets 0.0, so only `HONDA_ELESYS` (-0.43) differs from upstream. Since 2026-10-04 also the shadow speed-split factor (`lat_speed_split.py`): one guarded import (if it fails, a stand-in `make_lat_speed_split()` returns None and torqued runs as upstream), `self.lat_split` built in `__init__`, each point torqued accepts handed to it in `handle_log()`, and its once-a-minute `tick()` in `main()`; four marked places, nothing it computes is read back. Round 8 (2026-10-20): the shadow's v2 places - each `carState`'s `steeringTorque` to `add_driver_torque()`, `add_point()` with torqued's override window, the shadow's own non-blocking SubMaster (`make_submaster()`, `observe()` once per loop) in `main()`, and torqued's window with each `tick()`; and this car's factor floor, a guarded import of `torque_floor.py` (a stand-in returns upstream's floor) and one line after `min_lataccel_factor` (CAR doc 2.4). | 0 | new |
| A | `openpilot/selfdrive/locationd/test/test_lagd_elesys.py` | C | The lag fallbacks on this car are 0.38 s (`steerActuatorDelay` 0.18 + 0.2), and a learned cache survives the change (5 tests). | 0 | new |
| A | `openpilot/selfdrive/locationd/test/test_msg_validity.py` | UP+UF | The real `main()` of locationd and calibrationd on the real `SubMaster`, fed by hand at 20 Hz: the start as before, one and two bad cycles no fault and never in the filter, a real fault after 100 ms, never a fault on a good cycle, the failed-observation counts untouched, one dropped frame on each of calibrationd's five phases shown nowhere, a service that stops told at once (10 tests). small-0101: a fault of 0.5, 5 and 60 s shows with its tenth observation, stays for as long as it lasts and is gone 10 s after its end (11 tests). | - | new (2027-01-01) |
| M | `openpilot/selfdrive/locationd/test/test_locationd_scenarios.py` | UP | small-0101 (2027-01-01), commaai/openpilot#39732's own test: the gyroscope spikes go on for twice as long and clear as fast. | 0 | new (2027-01-01) |
| A | `openpilot/selfdrive/locationd/test/test_torqued_elesys.py` | C (+B) | The car's own prior and offset seed in torqued, the cache reset a changed prior forces, a reported 0 adds no point, the seed through the EnforceTorqueControl / NNLC re-run; round 8: the 1.10 floor, only here, only raising, the relaxed toggle, the module missing, the old cache kept and sliding up (17 tests; 11 before). | 0 | new |
| M | `openpilot/selfdrive/modeld/modeld.py` | B+C+HUD | Subscribes `carStateSP`, calls `DesireHelper(CP.carFingerprint)` and passes `driver_torque_stale=` into `DH.update`. Since 2026-10-12 (HUD) one more line: `mdv2sp_send.modelDataV2SP.laneChangeNudgeRefused = DH.nudge_refused` after `laneTurnDirection`. | 0 | modify/delete |
| M | `openpilot/selfdrive/monitoring/policy.py` | COMM | push12: `DriverMonitoring` keeps one `Params` handle (`self._params`) for its life; the lockout's `DriverLockoutCount` put used `Params().put()` on a temporary, whose destructor waits for the write (COMM-ISSUE 3.4). Upstream file, three marked lines. | 0 | new (push12) |
| M | `openpilot/selfdrive/monitoring/test_monitoring.py` | COMM | push12: `TestLockoutWriteDoesNotWait` (a temporary handle's put waits out a held params lock; the lockout's does not). | 0 | new (push12) |
| M | `openpilot/selfdrive/pandad/pandad.py` | A | Adds `flash_if_requested()` before `./pandad`, `watch_for_request()` after it, and `skip_panda_reset`. BLR-v1 (push11, 2026-10-21, `FORK(BRAKE-LAMP-RELAY)`): the window asks the lamp board too, only if the EPS ran no session (GATEWAY-UPDATE 13.3). | 0 | CONFLICT |
| M | `openpilot/selfdrive/pandad/pandad.cc` | C | 2026-10-19 (KTuner): `is_car_safety_mode()` (the panda's), `ELESYS_PARAM_BITS`, `poll_car_bus_guard()` (fix 2's latch, its `LOGE` and `CarBusOffStock`, put back while latched if the manager cleared it); `send_panda_states()` and `process_panda_state()` take `diag_stock` and the guard, and `should_close_relay` also closes for `stay_stock && is_car_safety_mode(mode)`; `pandad_run()` seeds the guard from `CarBusOffStock`. Since 2026-10-20 (review fixes) `process_panda_state()` returns the poll's ignition (it was `void`) and `pandad_run()`'s 10 Hz block calls one new function, `process_panda_safety()` (`getDiagToolStock()`, `process_panda_state()`, `configureSafetyMode(is_onroad, stay_stock, ignition)`), which `tests/test_pandad_stock.cc` drives. | 0 | new |
| M | `openpilot/selfdrive/pandad/panda_safety.cc`, `openpilot/selfdrive/pandad/pandad.h` | C | 2026-10-19 (KTuner): `configureSafetyMode(is_onroad, stay_stock = false, ignition = true)` returns after `updateMultiplexingMode()` and before `fetchCarParams()` while stock or (since 2026-10-20) on a poll that read the ignition off, and re-arms after leaving the car mode; `getDiagToolStock()`; `stock_held_` for one `LOGE`; `pandad.h` declares `process_panda_safety()`. `setSafetyMode()` and `fetchCarParams()` are unchanged (`test_stock_wiring.py` pins them). | 0 | new |
| A | `openpilot/selfdrive/pandad/car_bus_guard.h`, `openpilot/selfdrive/pandad/tests/test_car_bus_guard.cc`, `openpilot/selfdrive/pandad/tests/test_pandad_stock.cc` | C | 2026-10-19: `CarBusGuard`, header-only (`<cstdint>` only), bus-off only and cleared at key-off since 2026-10-20, and its native test; 2026-10-20: `test_pandad_stock`, the real `pandad.cc` / `panda_safety.cc` linked against a fake panda defined in the test (its own object files, `tests/test_pandad_stock_*.o`, so the `pandad` program's are untouched). `SConscript` builds both under `extras` (on by default on a PC; not on the device, in a release or with `--minimal`), `.gitignore` ignores the binaries, `openpilot/test_native.py` runs them. | 0 | new |
| M | `openpilot/selfdrive/selfdrived/selfdrived.py` | B+C+HUD+COMM | Subscribes `carStateSP`, which `mads.py` reads. Since 2026-10-01 also builds `EpsLatchAlert` and, in `update_events()` after the car events, adds its events to `events_sp` from `carStateSP.linbusGateway` and `self.active or self.mads.active`. Since 2026-10-03 (C, `FORK(HONDA_ACCORD_9G_AU)`) also builds `VsaFaultAlert`; in `update_events()`, after the car events and right before the latch alert, calls `vsa_fault_alert.update(self.sm['carStateSP'], self.events.has(EventName.accFaulted))`, adds its first list to `events` (`carNotReady`, which refuses engagement while the VSA holds a fault) and its second to `events_sp`, and calls `self.eps_latch_alert.reset()` on the frame the VSA's fault clears (`vsa_fault_alert.cleared`); and in `update_alerts()`, once both alert lists are made, `alerts, alerts_sp = self.vsa_fault_alert.adjust_alerts(alerts, alerts_sp, self.AM, self.sm.frame, callback_args)` before `AM.add_many()`. Since 2026-10-12 (B, `FORK(LKAS-GATEWAY)`) upstream's `steerSaturated` block calls `self.steer_saturated.update(..., frame=self.sm.frame)` (`steer_saturated.py`; the conditions are upstream's, moved, not changed) and `self.last_steering_pressed_frame` is gone: a merge that changes upstream's block must change `steer_saturated.py` instead. Since 2026-10-12 (HUD, the lane-block sign) also builds `LaneBlockAlert`; after 'Handle lane change' adds `lane_block_alert.update(modelV2.meta.laneChangeState, modelDataV2SP)` to `events_sp`; in `update_alerts()`, right after the VSA's `adjust_alerts()`, `alerts, alerts_sp = self.lane_block_alert.drop_block_alerts(alerts, alerts_sp)`; and reads its param in `params_thread` (`read_params(self.params)`). Four marked lines and one import. Since 2026-10-19 (C, KTuner) also builds `CarStockAlert(self.CP)`; right after the pandaStates loop (before `num_events`) adds `car_stock_alert.update(self.events, self.sm['pandaStates'], self.mismatch_counter, self.enabled or self.mads.active, self.mads.enabled and not CS.standstill)` to `events_sp` (the last argument since 2026-10-20: a MADS paused while moving) (it may replace an expected `controlsMismatch` in `events` with `carNotReady`); in `update_alerts()`, right after the VSA's `adjust_alerts()`, `alerts, alerts_sp = self.car_stock_alert.adjust_alerts(...)`; reads its two params in `params_thread`. Four more marked lines and one import. Since push12 (COMM, `FORK(COMM-ISSUE)`) builds `self.params_writer = ParamsWriter("selfdrived_params")`, and the loop's blocking writes go through it: `DriverTooDistracted`'s put and remove, and the `Offroad_DriverMonitoringUncertain`, `Offroad_Recalibration` and `Offroad_ExcessiveActuation` alerts (COMM-ISSUE 3.3); `run()`'s `finally` flushes the writer (`FLUSH_AT_EXIT_S`) before joining `params_thread`. One import and seven marked places; `__init__`'s writes are upstream's. push14 (CF, `FORK(CLOSE-FOLLOW)`, `distance_bars.py`): builds `self.distance_bars = DistanceBars(CP, CP_SP, params)` (push15: `DistanceBars(CP, CP_SP, params, self.params_writer)` - the press writes through the writer, `press(personality)`); upstream's distance-button block moves unchanged into `distance_button(CS)` (called where it was), which on the Elesys Accord steps the four dash bars under their lock (`DistanceBars.press()`) and elsewhere is upstream's; upstream's personality read in `params_thread` moves into `read_personality()`, the same split (on this car under the lock, with CloseFollow and CloseFollowOneBar, and never undoing a press whose write has not landed - since push15, while it is in flight in the writer); `selfdriveStateSP.closeFollowOneBar` is published; the personality alert's name is "close follow" at 1 bar. 2026-10-31, `FORK(BRAKE-LAMP-RELAY)`: `self.brake_lamp_alert = BrakeLampAlert(self.CP, self.params)` in `__init__`, and in `update_events()` right after the EPS latch alert `for e in self.brake_lamp_alert.update(self.sm['carStateSP'], CS, self.active or self.mads.active): self.events_sp.add(e)` - selfdrived itself names no board field and no `Blr*` param. | 0 | CONFLICT |
| M | `openpilot/selfdrive/selfdrived/tests/test_alertmanager.py` | UF | `test_duration` sets the duration on a copy of each alert it picks (2026-10-27, `FORK(UPSTREAM-FIX)`). It set it on the alert in `EVENTS` itself - a module object that `create_alerts()` hands out as it is and every later test in the process shares - and left up to 99 random alerts shortened. When controlsMismatch's immediate-disable alert was left at 1-9 frames (1 run of `test_duration` in 30), a CI worker that ran `test_car_stock_alert.py` after it failed `test_mads_paused_while_moving_is_disengaged_and_told_why` with `(1, [5, 6])` (push15's CI). New `test_duration_leaves_events_alone`: every alert in `EVENTS` keeps every attribute (2 tests). Upstream has the same code; offer upstream. | 0 | new (2026-10-27) |
| M | `openpilot/selfdrive/ui/mici/layouts/settings/software.py` | UPD | `CheckUpdateButton`: the progress label from `download_label()` (via `_download_label()`) while `UpdaterState` is "downloading..." - after a tap, and also in IDLE for updated's own background download, where it takes precedence over "failed to update" and "download update" - and the "download update" highlight (`DOWNLOAD_READY_GREEN`, `_set_download_ready`, `_handle_background`, `_draw_content`), on only while that text waits for its tap. | 0 | new |
| M | `openpilot/selfdrive/ui/mici/layouts/settings/toggles.py` | HUD+CF | push13 (2026-10-24): a "radar dots" `BigParamControl` on `HudRadarDots`, after "use metric units", refreshed with the page's other toggles (sunnylink may set it); no restart needed. Three `FORK(HUD)` lines. release13 (`FORK(CLOSE-FOLLOW)`): a "close follow" `BigParamControl` on `CloseFollow` after "experimental mode", refreshed the same way and shown only for `HONDA_ELESYS` with openpilot longitudinal (`ui_state.CP`, `has_longitudinal_control`); plannerd reads it within 3 s. push14 (`FORK(CLOSE-FOLLOW)`): it reads "close follow at 1 bar", and the personality picker's `select_callback` (`_on_personality`, a tap only) clears `CloseFollowOneBar` when it is set - a picked personality leaves the 1-bar mode (sunnylink's app and a backup restore do the same since the review, `sunnylink/utils.py`). push15's review: that clear goes through the personality toggle's own Params handle (`self._personality_toggle._params`), so it is queued ahead of the toggle's write of the personality and lands first (Params queues per handle; on `ui_state.params` either could land first in a stall); still non-blocking. **2026-12: upstream deleted the page.** The fork's rows are in `driving.py`. 2026-12-27 (the page is `driving.py` now): a "car and distance bars" `BigParamControl` on `HudDistanceBars` after "radar dots", off by default, with a long-press description; it may change while driving. | 0 | new (push13) |
| M | `openpilot/selfdrive/ui/mici/widgets/button.py` | UF | small-0101 (2027-01-01), sunnypilot pull request 2180 (open), `FORK(UPSTREAM-FIX)` in `BigMultiParamToggle._load_value()`: a saved number with no option showed no screen at all. The nearest option is shown, as selfdrived takes the value (the pull request shows the default); nothing is written. | 0 | new (2027-01-01) |
| M | `openpilot/selfdrive/ui/mici/onroad/alert_renderer.py` | HUD | Imports `hud_alerts`; in `_render()` the standstill prompt, and since 2026-10-04 the named compact alerts, can be drawn compact (`hud_alerts.draw_compact()`, which keeps the confirm fade running) before the stock background; in `_draw_icons()`, after the turn-signal blink update, the confirm arrow could be the pending limit until round 5 removed that hunk (`draw_pending_limit()`, 2026-10-09). The hook answers False with its setting off, and the stock drawing runs. Since 2026-10-12 (the lane-block tile, now a sign) the 'changing lanes' arrow in `_icon_helper()` takes its side from `modelV2.meta.laneChangeDirection`, falling back to the last icon's side: after a block there is no 'steer left / right' before the change, and the arrow was missing or on another change's side (an upstream bug too: after today's road-edge alert, which has no icon, the arrow is missing). Behavior after a 'steer left / right' is unchanged. 2026-12-26: the standstill prompt is no longer a banner - `draw_compact()` answers True and draws nothing for it, and the steering limit's banner comes from the same call. | 0 | new |
| M | `openpilot/selfdrive/ui/mici/onroad/augmented_road_view.py` | HUD | Hands its alert renderer to the HUD renderer (`self._hud_renderer.alert_renderer`). Imports and builds `CloseFollowMark(confidence_ball)` (`FORK(CLOSE-FOLLOW)`, 2026-12-27; `HudRail` before) and renders it just before the confidence ball. 2026-12-27 (`hud_bar.py`): `self._hud_renderer.bar.update(show_navigation)` before the MAX number's gate asks, and `bar.render(column, drawing_top_icons())` right after `_render_left_panel()`, in that panel's own rect. Since 2026-10-04 imports `hud_alerts` and lets the stock MAX number show while a compact "set speed changed" draws nothing: `set_can_draw_top_icons(alert_to_render is None or hud_alerts.frees_top_icons(alert_to_render))` (False with the setting off: stock); since 2026-12-27 `show_navigation` asks the same instead of `alert_to_render is None`, so such an alert leaves the map up, and `set_show_under_alerts(True)` in `_render_left_panel()` keeps the driver's face beside it. push13 (radar dots): `self._model_renderer.radar_dots.draw()` right after the bottom fade's `draw_texture_ex`, inside the scissor and before the alerts, one `FORK(HUD)` line, so near tracks are not darkened by the fade; with `HudRadarDots` off it draws nothing. **2026-12-26: D8 (a) is gone** (`_panel_on_right()`, the `HONDA_ELESYS` import, the `hidden` column): the 72 px black side panel is on the left on this car too, with upstream's face, longitudinal indicator and wheel in it, and `_render_left_panel()` is upstream's own but for that one line. The ball and close follow's mark are drawn inside the content rect (x 72..536), in its last 72 px. Four hooks for that: `hud_alerts.before_alerts()` just before the alert renderer (which alert is up this frame, and where the ball's strip starts; none while navigation has the ball hidden), `hud_alerts.covers_road()` for the ball and the mark (an alert drawn small or as nothing leaves them up; upstream hides the ball for every alert, and all settings off is that), until 2027-01-01 `lane_block_right()` (a right lane-block tile had that corner; now `self._confidence_ball.gives_way(sign)`, and close follow's mark is away while the sign has a `right_tab`) and `radar_dots.draw(hud_draw.occupied.turn())` (no dot under what the HUD draws). 2026-12-27: `self._model_renderer.draw_stop_bar()` between the bottom fade and the dots, one `FORK(HUD)` line: the planned stop's bar is not darkened by the fade. 2027-01-01: hands the sign to the model renderer's `road_edge_lines` in `__init__()`. | 0 | new |
| M | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/confidence_ball.py` | HUD | `ConfidenceBallSP.hud_box`: where the ball was last drawn, for the radar dots and close follow's mark to keep off, and since 2027-01-01 `gives_way(sign)`: hidden where the 'no lane change there' sign's tab would meet it, back once it is 24 px clear. `_hud_place()` repeats the radius and the margin that are literals in upstream's `_render()`; `test_hud_cluster.py` fails if upstream changes them. Upstream's own `mici/onroad/confidence_ball.py` has no fork line any more (2026-12-27: the rail that held the ball down is gone). | 0 | new |
| M | `openpilot/selfdrive/ui/mici/onroad/long_indicator.py` | HUD | 2026-12-27: one import and one argument, both `FORK(HUD)`: the icons' weight is `bars_shown()` (`hud_panel.py`: openpilot has the pedals and `HudDistanceBars` is on) instead of `long`, so the car and its distance bars fade with the setting and are hidden as installed. The speed dial (no openpilot longitudinal), navigation's column and everything else are upstream's; with the setting on, or unreadable, so are the bars. | 0 | new |
| M | `openpilot/selfdrive/ui/mici/onroad/model_renderer.py` | C+HUD | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: `_update_leads()` and `_update_model()` skips a held lead through `held_lead.real_lead()` (radard's clutter guard, CAR doc 5.3): no chevron, and no path cut, at its made-up distance. push13 (HUD): the radar dots - the `RadarDots` import, `self.radar_dots = RadarDots()` and `self.radar_dots.update(...)` (the layout) after `_draw_path()` at the method's own level (engaged or not), each `FORK(HUD)`; the road view draws them after its fade; with `HudRadarDots` off nothing is laid out. 2026-12-27: `_stop_bar_hidden()` (the sync's D9) and its `HONDA_ELESYS` import are gone, so the planned stop's bar is drawn on every car - with four things of ours, `FORK(HUD)`: it is faint while openpilot does not brake for that stop (`StopPoint.update_braking()`, `STOP_FAINT`, `STOP_BRAKE_SHARE`, `STOP_BRAKE_HOLD`; `_update_lead_bars()` feeds it), on a bend it lies across the path (upstream draws it straight ahead of the car), once up it holds its place on the road while the plan hovers around a stop (`STOP_HOLD_SPEED`, `StopPoint._slowing`), and `_draw_lead_indicator()` leaves it to `draw_stop_bar()`, which the road view calls after its bottom fade and which draws nothing on a frame that laid no bar out; see area HUD. 2027-01-01: in `_draw_lane_lines()` each road edge's color comes from `road_edge_lines.color(self, i, color)` (`hud_road_edge.py`) and an edge of no strength is skipped; upstream's own color goes in and comes back unchanged with `HudLaneBlock` off. | 0 | new (2026-10-09) |
| M | `openpilot/selfdrive/ui/onroad/model_renderer.py` | C | The same two lines as the mici `model_renderer.py`. | 0 | new (2026-10-09) |
| M | `openpilot/selfdrive/ui/sunnypilot/layouts/settings/vehicle/brands/honda.py` | C | `HondaSettings`: toggle, learned values (gas law on the Accord AU only, engaged time per drive mode, brake gain) and reset of the brake gain only (`LEARNED_DEFAULTS`, `RESET_KEYS`, `MODE_SLOTS`, `GAS_LAW_PARAM`, `GAS_LAW_PLATFORMS`, `car_platform`, `gas_law_applies`, `gas_law_label`, `mode_minutes`, `reset_learned_values`). Since 2026-10-04 the "Stock ACC (testing)" toggle (`STOCK_ACC_PARAM`, offroad only); batch 3 (2026-10-05) the pump rule (offroad only, kept in sync through `_synced_toggles`); the pump rule's toggle is "Quiet pump at stops" (`PUMP_C1B_PARAM`) since 2026-10-06, "Quieter brake pump" (`PUMP_V6_PARAM`) before. Round 5 (2026-10-09) removed batch 3's "Measured brake law (testing)" toggle with the law, and the comma 3X Cruise panel's copy of the learning toggle: `layouts/settings/cruise.py` is upstream's file again, and this panel, the mici page and sunnylink are where `HondaDynamicTuningEnabled` is set. | 0 | moved |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/layouts/board.py` | A | Settings > gateway page: `BoardLayoutMici`, `UpdateBoardButton`, `board_page_visible`, `bundled_firmware`. push9 (2026-10-13): the update screen, `GatewayFlashDialog` - the flasher's phases (`flash_view()`, pure), the 5-4-3-2-1 countdown large (`flash_countdown()`), a progress bar, Cancel where the flasher takes it (`FlashCancelButton`, `EpsLkasFlashCancel`) - opened by the confirm, which also clears a stale Cancel; the slider says 'engine off'; the sub-label shows the countdown and `cancelled` (GATEWAY-UPDATE 3.6). BLR-v1 (branch `blr`): the lamp board's card (`LampBoardInfo`) and button (`UpdateBoardButton(BLR)`), each board's params (`BOARD_KEYS`) and screen words, `_busy()` across both boards, `bundled_offer()` (GATEWAY-UPDATE 13.4). | 0 | new→moved |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/layouts/maps.py` | SL | Settings > maps: `MapsLayoutMici`, `MapDataInfo` (one card per data set), `UpdateOsmButton` (offroad only, Always Offroad with the car on included; writes `OsmDbUpdatesCheck`), the "update weekly" toggle. | 0 | new |
| M | `openpilot/selfdrive/ui/sunnypilot/mici/layouts/settings.py` | A+C+SL | Adds a "vehicle" row (C) and a "gateway" row (A) with `items.insert(2, ...)` and `items.insert(3, ...)`, a form two tests pin, and a "maps" row (SL) with `items.insert(4, ...)`. The gateway tile's icon is `icons_mici/gateway.png` (HUD, 2026-10-03; it was `offroad/icon_software.png`), loaded by `gateway_icon()`, which falls back to `icon_software.png` if it raises or loads empty - the tile is built at UI start - and the `cloudlog` import it logs with. | 0 | CONFLICT |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/layouts/vehicle.py` | C (+B) | mici vehicle page: `VehicleLayoutMici`, `car_brand()`, `HondaLearnedInfo` (the gas law from the next drive with the brake gain - only the brake on another Honda - and engaged minutes per drive mode, since 2026-10); and (B) the fast-wheel rows, "off on swerve" and "swerve at", the rate (`FastWheelRateToggle`). Since 2026-10-04 the "stock acc (testing)" toggle, offroad only; batch 3 (2026-10-05) the pump rule ("quiet pump at stops" since 2026-10-06, "quieter brake pump" before), offroad only, and until round 5 (2026-10-09) "measured brake law (testing)". | 0 | new→moved |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_alerts.py`, `hud_bar.py`, `hud_close_follow.py`, `hud_draw.py`, `hud_model.py`, `hud_panel.py`, `hud_settings.py` | HUD | The comma 4 HUD as it is since 2026-12-27 (what each piece was before is in the section above and in the changelog). **`hud_settings`**: the eleven toggles, read at most once a second; `FIELDS` are the nine that default on (unreadable = off, the stock screen), `KEYS` all of them; `HudDistanceBars` is the one that reads as on when it cannot be read. **`hud_model`** (what is shown, no drawing, so testable without a window): the coming limit - `resolver_map_limit()`, `approach_now()` (mapd's published `speedLimitAhead*` only, within `next_window_m()` = 15 s or 500 m, never at a standstill, for a car-sourced limit, or in `nswZone.state` 4 or 7), `ApproachState` (the distance counts down by `vEgo` between the 1 Hz messages and takes a jump back up only beyond a period's run-down + `APPROACH_JUMP_M`; once the look-ahead stops giving a limit that was reached it is held as 'now' until the resolver takes it, `APPROACH_HOLD_S` (3 s) at most; further out it runs on as a distance for `APPROACH_GAP_S` (2 s), never a jump to 'now'; `waiting_limit()`: the limit plannerd is holding back for a second drops any other announced one), `approach_text()`, `NowDelay` ('now' is drawn once it has lasted `NOW_AFTER_S`, 0.2 s); `plan_assist()`, `flash_speed()` and `arm_flash()` (0.4 s lit, 0.2 s dim, 1.67 Hz, under the 3 Hz photosensitivity line); `CurveState` / `CurveFrame` (smart cruise control entering or turning while it is the limiting target and that target is under the car's speed; 0.3 s on, 0.5 s off; gone on the frame the driver takes the speed back; 5 km/h or 5 mph steps with a margin), `bend_target()`, `curve_left()` (the model frame is z down: positive yaw = right); the compact alerts (`COMPACT_LIMIT`/`COMPACT_QUIET`/`COMPACT_DISENGAGE`/`COMPACT_TURN` by event name, each under its one recorded event type in `COMPACT_TYPES`; `compact_kind()`: only a listed name under that type AND `AlertStatus.normal` AND `VisualAlert.none` AND not an 'openpilot Unavailable'), `PROMPT_TYPES` (the two take-control prompts drawn small, each only as it is raised today: `manualRestart`, nothing over the road and the orange wheel, and `steerSaturated`, `STEER_LIMIT_ALERT` = "banner" or "wheel"), `frees_top_icons()`; `CameraState`; `CloseFollowCue`. `confirm_lower()` only tells `frees_top_icons()` whether the confirm names a key. **`hud_panel`**: `bars_shown()`, `middle()` (the panel's middle in screen px, also in navigation's wider column) and `free_area()` (the same, or None while the bars or the speed dial are there). **`hud_bar`**: `bar_item()` (pure: the one thing shown this frame), `coming_distance()`, `HudBar` (`update()` before the HUD draws, `render()` after the side panel; `takes_max()`: a question in navigation's column), `draw_item()`; every place and size is a constant at its top. **`hud_close_follow`**: `CloseFollowMark` at x 470..528, bottom right on the picture. **`hud_alerts`**: `frame_alert` (`FrameAlert`: this frame's alert from the alert renderer's `will_render()`, looked up once a frame for every fork question), `before_alerts()`, `covers_road()`, `banner_up()`, `small_prompt()`, `frees_top_icons()`, `BallStrip` (where the ball's strip starts), `draw_compact()` (the banners; nothing for a set-speed change or for the confirm, which the side panel asks - but a banner for the confirm of a car whose own cruise keeps the set speed). **`hud_draw`**: ink-box text, condensed digits, the banners, the curve and close-follow glyphs, the camera badge, `stamp()` / `draw_stamp()` (a glyph kept as a coverage mask with a tight dark edge, for what lies on the camera picture) and `occupied` (`Occupied`: where the HUD drew this frame). | 0 | new |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_lane_block.py` | HUD | The 'no lane change there' sign (2027-01-01; `HudLaneBlock`; the lane-block tile of 2026-10-12 before it). `lane_block()`: the block selfdrived acts on, in its order (carState's blind spot, then modelDataV2SP's road edge), only in preLaneChange and only from this drive's messages, with `laneChangeNudgeRefused`. `LaneBlockSign`: `update()` once a frame from `HudRendererSP._update_state()`; cut at once by any alert but the lane change's own and those drawn as nothing (`cuts_sign()`), by a warning on the wheel (`warned`), by openpilot no longer steering, by the setting off; while cut a refused nudge has no flash; 0.2 s in and out, the black first; `MIN_S`, `GAP_S`; nothing old after 0.25 s undrawn; one flash (`flash_lit()`: two of 0.18 s) per rising edge of the refusal, at full strength. `draw_tab()`: the tab on either side (`right_tab`: the right one's place), `edge(i)` for the road edges. | 0 | new |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_road_edge.py` | HUD | `RoadEdgeLines.color()` (2027-01-01; `HudLaneBlock`): which road edges the comma 4 draws and how - none in normal driving, green where the lane line is hardly seen (soft), white and flashing orange on the side the sign says 'edge' about. Off: the color upstream gave. | 0 | new |
| A | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/radar_dots.py` | HUD | The radar dots (push13, 2026-10-24; `HudRadarDots`). `lead_marks()`: what radard made of each track from `radarState` - leadOne's track `LEAD`, leadTwo's (another track) `LEAD2`, a held leadOne's track `HELD` (`held_lead.held_track_id()`), vision-only leads nothing. `track_arrays()` + `place()` (`layout()`): each finite track ahead at `dRel + RADAR_TO_CAMERA` (1.52 m, radard's), `-yRel` plus the camera offset, on the model path's height there plus the camera height, through the model renderer's car-space transform; off-screen tracks have no dot; the unmarked drawn first. `TracksSocket`: its own conflated `radarTracks` socket, read without a poller. `RadarDots`: the hooks - `update()` from the model renderer (the layout) and `draw()` from the road view after its bottom fade, which draws only what `update()` laid out since the last draw; `HudRadarDots` off: no socket, nothing laid out or drawn; on: one socket, a layout only when an input changed, no dots once the radar has been silent for `STALE_S` (0.5 s: a SubMaster's alive for `radarTracks`, 5 periods of the ELESYS radar's 10 Hz) or card marked the message invalid; off again closes the socket. White dots, cyan leads, a cyan ring for a held track, each with a dark rim, 2.6-5.2 px. 2026-12-26: `draw(keep_off)` leaves out a dot that would touch a place the HUD drew at on the frame before (`touches()`). | 0 | new (push13) |
| M | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_renderer.py` | HUD | sunnypilot's `HudRendererSP`, over upstream's `mici/onroad/hud_renderer.py`, which is untouched. As of 2026-12-27: it builds `bar` (`HudBar`; the road view updates and renders it), the 'no lane change there' sign (`lane_sign`, 2027-01-01: updated in `_update_state()`, drawn in `_render()`, which hides the steering arc while the left one is up beside the map) and the camera ahead (`FORK(NSW-CAMERAS)`: `_draw_camera()`, `_camera_place()`: at x 300, y 12, right of the MAX number's place, so neither moves for the other; under navigation against the picture's right edge, waiting while MAX is up). `_draw_set_speed()` is upstream's MAX number and driving-personality popup, gone at once under a banner, or a question in navigation's column (`bar.takes_max()`); with close follow's 1-bar mode in effect the popup says 'close follow' at `CLOSE_FOLLOW_SIZE` 64 instead of 72, which would reach the ball, by swapping upstream's module-level `FONT_SIZES` for that one call. `_occupy_max()` keeps the radar dots off it. `_draw_steering_wheel()`: under a take-control prompt drawn small, upstream's wheel gets a `PromptStatus` in place of its `_status`, in which long only and override count as engaged, so it turns orange there too; disengaged it stays upstream's. It overrides upstream's private `_draw_set_speed()` and `_draw_steering_wheel()` and reads `_set_speed_alpha_filter`, `_personality_alpha_filter`, `_show_personality`, `_personality`, `_set_speed_changed_time`, `_can_draw_top_icons`, `_status`, `_wheel_critical_filter`, `is_cruise_set`, `CRUISE_DISABLED_CHAR`, `KM_TO_MILE`, `SET_SPEED_PERSISTENCE` and `FONT_SIZES`: see the auto-merged files to review. | 0 | new |
| M | `openpilot/selfdrive/ui/sunnypilot/ui_state.py` | HUD | 2026-10-12: `modelDataV2SP` in `sm_services_ext` (the road edge and the refused nudge, for the lane-block sign). One marked line. push9 read `SpeedLimitOffsetType` / `SpeedLimitValueOffset` here for the number in 'press - to set N'; sla-flash removed them again (the planner's offer carries the number). release13: `customReserved10` (`FORK(CLOSE-FOLLOW)`, close follow's mark). | 0 | new |
| M | `openpilot/selfdrive/ui/sunnypilot/onroad/chevron_metrics.py` | C | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: `draw_lead_status()` skips a held lead through `held_lead.real_lead()` (radard's clutter guard, CAR doc 5.3). | 0 | new (2026-10-09) |
| M | `openpilot/selfdrive/ui/sunnypilot/onroad/developer_ui/elements.py` | C | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: `LeadInfoElement.get_lead_status()` skips a held lead through `held_lead.real_lead()` (radard's clutter guard, CAR doc 5.3). | 0 | new (2026-10-09) |
| A | `openpilot/selfdrive/ui/tests/test_eps_lkas_flasher.py` | A | Flasher protocol, image checks and trace; since push9 `TestFlashScreen` - the whole flasher against `SimBoard` (a simulated firmware + bootloader on a fake clock): the phases, the countdown, every cancel point (since the push9 review a Cancel in the countdown's last instant too), the engine/ignition gate with nothing sent (and the engine started in the countdown, and no `0x17C` through the panda), ABORT awaiting its echo and ACK, only v1 frames, the 0x70B fields, the census; since the re-review the gate going blind in the countdown (`0x17C` gone, the ignition off: ABORT) and the bench / a short gap going on; BLR (branch `blr`): `test_eps_wire_transcript_is_frozen`, the EPS update's frames, phases and log lines in 16 scenarios hashed against literals captured before the two-board refactor (42 tests). | 0 | new→moved |
| A | `openpilot/selfdrive/ui/tests/test_blr_flasher.py` | BLR | The flasher's BLR target (GATEWAY-UPDATE 13.5): its literals and the firmware's headers (when reachable), the image trailer against the firmware's own `blr_hostlib`, the cross-refusals, `BlrSim` (bootloader and app on a fake clock): a full update, pacing, the class check, every cancel point, the engine gate, NAK 5/8/9/10, lost frames, a resident bootloader, the VARIANT read back, a truncated image at FINISH, an ECC repair, the trace; since the review a resident bootloader taken at its ENTER ACK, a lost FINISH ACK asked again, INFO's slot size, and the same runs against the shipping bootloader (`blr_boot_main.c` through the firmware's `blr_boot_bridge.c`, built with gcc, when the firmware tree is reachable); since the push11 review a lost HELLO after the knock knocked once more, the gate read before it, and the EPS still knocking once (41 tests; since push11 bundles `blr_appslot.bin` none skips, its 3 bundled-image twins included). | 0 | new (blr) |
| A | `openpilot/selfdrive/ui/tests/test_eps_lkas_wire_errors.py` | BLR | H1's second half (GATEWAY-UPDATE 13.5): 22 EPS error paths - CEND NAKs and lost ACKs, BEGIN/ENTER/FINISH refusals and a lost FINISH ACK, HELLO byte 7, an ENTER ACK before the HELLO, INFO's slot, the wrong commit, the images the EPS warns about or refuses - and each run's trace file, hashed against literals captured on `nsw-live`'s flasher with H1's `SimBoard` (3 tests, branch `blr`). | 0 | new (blr) |
| A | `openpilot/selfdrive/ui/tests/test_eps_lkas_hook.py` | A | pandad hook ordering, the onroad refusal and param registration; since push9 the Cancel read before it is cleared, the watcher dropping a cancelled request without stopping pandad, the phase/cancel wiring; BLR-v1 `TestTwoBoards`: one session per window from pandad's own statement, each board's own params (25 tests). | 0 | new→moved |
| A | `openpilot/selfdrive/ui/tests/test_gateway_board_settings.py` | A (+B) | DBC, capnp, params, page and button gates (25 tests), including `test_lat_ready_means_lateral_is_enabled_not_merely_possible` (B). BLR (branch `blr`): four adjusted to read through the flasher's targets (titles, glyphs, the marker constants, the confirm). | 0 | new→moved |
| A | `openpilot/selfdrive/ui/tests/test_gateway_flash_screen.py` | A | push9: the update screen's words, countdown and Cancel per phase (`flash_view()`), the endings, and that the confirm opens it and clears a stale Cancel (5 tests). | 0 | new (push9) |
| A | `openpilot/selfdrive/ui/tests/test_gateway_lamp_board.py` | A | BLR-v1 (branch `blr`): the lamp board's screen words, card, last drive and `bundled_offer()`; the page driven in a headless window - the pair hidden until the board has spoken, the EPS pair unchanged, `_busy()` across both boards, the confirm writing only its own params; since push11 the real bundled image offered and then `up to date`, and `no image` on a missing path (20 tests). | 0 | new (blr) |
| A | `openpilot/selfdrive/ui/tests/test_honda_dynamic_settings.py` | C | Params, UI, sunnylink and statsd in sync with the tuner and the gas law; no retired key named anywhere; RESET keeps the mode times; the gas-law readout gated to `HONDA_ELESYS`; since batch 3 the pump and brake-law settings registered, handed to the hook, offroad only on both screens and in sunnylink; since 2026-10-06 the pump rule's key is `HondaElesysPumpC1b` and the retired `HondaElesysPumpV6` may not be named where a setting is read, written or shown (26 tests). 2027-01-02: `HondaElesysSoftLetGo` registered off, handed to the hook, offroad only in sunnylink, and its text naming the price (28 tests). | 0 | new→moved |
| M | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_settings.py`, `hud_model.py`, `hud_draw.py`, `hud_renderer.py`, `openpilot/selfdrive/ui/sunnypilot/ui_state.py`, `mici/layouts/maps.py` | NSW-CAMERAS | push13: `HudCameraAlerts` (the tenth toggle, on by default), `hud_model.CameraState` (customReserved12 fresh this drive, a camera ahead, its distance run down by vEgo for one period, nothing after 2.5 s without a message), `hud_draw.camera_badge`, `HudRendererSP._draw_camera` (top, right of MAX's place, gone under any alert that draws over the road), `customReserved12` in the UI's SubMaster, and the maps page's attribution line credits OpenStreetMap. | - | new (push13) |
| A | `openpilot/selfdrive/ui/tests/test_hud_camera.py` | NSW-CAMERAS | `CameraState`'s rules, and the badge drawn on the real road view headless: its place right of MAX's, nothing with the setting off, under a critical alert, with none ahead or a silent mapd - pixel-identical to no camera (10 tests). 2026-12-27: 12 tests; the same place whatever the side panel shows, and never touching MAX, the ball or a tile; under navigation against the picture's right edge, and waiting while MAX is up. | - | new (push13) |
| M | `openpilot/cereal/custom.capnp`, `openpilot/cereal/services.py`, `openpilot/common/params_keys.h`, sunnylink `visuals.yaml` / `settings_ui.json`, `test_hud_cluster.py` | NSW-CAMERAS | push13: `CustomReserved12` filled (state, kind, distance, osmId, directionKnown, deadReckoning, cameras, osmDate, reason) and the `customReserved12` service (logged, 1 Hz, every message in the qlog); `HudCameraAlerts` (PERSISTENT, BACKUP, BOOL, "1"); "Camera Alerts" in sunnylink Visuals > HUD; the settings count 10. | - | new (push13) |
| A | `openpilot/selfdrive/ui/tests/test_hud_cluster.py` | HUD | The HUD's rules without a window. The settings: registered, backed up, on by default (but for Radar Dots and Car and Distance Bars), read once a second; `TestRetiredKeys`: no removed `Hud*` key in any `.py`, `.h`, `.cc`, `.yaml` or `.json` under `openpilot/`, and a value the device or a sunnylink backup still has for one does no harm (the manager clears it at its next start, a restore skips it). The coming limit: `approach_now()` (window, lower and higher, standstill, tunnels by state, car-sourced and held limits, missing and stale messages, the run-down, imperial) and `ApproachState` (the hold and its ends, a gap far out, a red light replayed second by second, a new value replacing, a jump beyond the run-down, one answer a frame). `flash_speed()` and the flash's pattern. The curve: its states and the limiting source, only while its target is under the car's speed, the steps, the debounce, the driver taking the speed back, the arrow's direction, missing and stale messages. The compact alerts with the SAFETY walk of every event in `EVENTS` and `EVENTS_SP` (a listed alert is normal, LOW or below, no visual; no critical, steer-required, AEB or FCW alert is ever compact; a listed name raised otherwise is stock; the two take-control prompts are the only alerts above normal ever drawn small). Close follow's mark: its debounce, and gone on the frame close follow drops out. The side panel's hooks, `bars_shown()`, `middle()`, `free_area()`, `PromptStatus`, sunnylink's section, the `FORK(HUD)` markers and fall-throughs, the upstream names the renderer relies on, that upstream's confidence ball has no fork line, that nothing of the cards and the rail is left, that the stop bar's three corrections and its strength are the only other HUD lines in the mici `model_renderer.py` and the road view draws that bar over its bottom fade and under everything else, and that `FEATURES-elesys.md` says that a bright bar does not promise the whole stop. limit-1227 (SL): two of `TestApproachRules` say another coming number twice, as the shared `ComingLimit` now asks. | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_hud_lane_block.py` | HUD | The 'no lane change there' sign and the road edges (2027-01-01; 42 tests; the lane-block tile's of 2026-10-12 before them): which block (selfdrived's order, preLaneChange only, old messages), the fades and how long it stays, one flash per refused nudge, what cuts it in every state it can be in and what leaves it up, the road edges' colors over time, also with a number the model could not give (NaN), the marked hooks, and the real view in a headless window (child process): the wheel on every frame pixel-identical to a second drive's without the sign, whatever openpilot's status, the sign gone on the frame of every alert that draws something, the sign in its place and nowhere else, by day, by night and beside the map, no road between it and the black panel, the two flashes with the road edge, the ball making way, the road edges, and the screen pixel-identical without a block and, with the setting off, to upstream's. | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_hud_render.py` | HUD | The real `AugmentedRoadView` in a headless raylib window (child process; skips where no window opens). Its `CHILD` text up to `out = {}` is the harness of every other `test_hud_*` file that draws. Every setting off (and Car and Distance Bars on) equals the stock drawing pixel for pixel. The compact alerts: 'set speed changed' and the confirm pixel-identical to no alert over the road, the banners top left with nothing below them, a critical alert stock from its first frame, each group's setting off exactly stock. No two of the HUD's places touch on any frame drawn, the fades and hand-overs included, and nothing is drawn away from those places. A stop with the prompt is the stop without it but for the orange wheel; the steering limit's banner, and the wheel alone with the constant switched; the wheel orange for the small prompts whatever openpilot's status. Close follow's mark (`FORK(CLOSE-FOLLOW)`): only at the strip's foot, the ball pixel for pixel where it is without it, its debounce and fade, gone while the ball is down there. The car and distance bars, hidden and switched back on while driving; the speed dial left alone; the personality popup's 'close follow'. | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_hud_bar.py` | HUD | 2026-12-27: the side panel's middle. `bar_item()` without a window: every state of the design, their order, each setting, no set speed, the units. Drawn on the real road view: every state's parts and places in km/h and mph with two- and three-digit numbers, nothing outside the panel and nothing over the road, the number alone flashing (0.4 s lit, 0.2 s dim, lit from its first frame) and steady whenever nothing flashes, a number that changes under a question lit again, whole approaches (coming, box, held press, sign, question, taken, not taken, a raise by itself, the look-ahead lost), the curve and the question's order, a critical alert beside it, and the same drawing on a black patch over the distance bars, the speed dial and navigation's column, where it and MAX never overlap and the map stays up with every alert that draws nothing. 'now' never blinks up before the box (`TestNowDelay`, and frame by frame on the road view); the screen's 'now' and the planner's on the same messages, through plannerd's own loop, with a limit held back (`TestWithThePlanner`); and with controlsd's part of that loop, that the number in the box and the one on the dash flash together, or neither does. limit-0101: the box and its flash go at once when the question's number is out of date. | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_hud_road.py` | HUD | 2026-12-27: the same harness with a road under the HUD. A synthetic `modelV2`, `radarState`, `radarTracks` and calibration on the comma 4's two cameras, so the path, both of upstream's bars (behind the car ahead, and across the lane where the driving model would stop) and the radar dots are really drawn; no scene of `test_hud_render.py` has a calibration, so none of it was ever on the screen there. Every setting off is the stock screen with them too, the HUD changes nothing of them, and none runs under a part of the HUD; the coming limit, the question and the curve change no pixel of the road (2026-12-27). The stop bar's corrections: on bends, on both cameras, with and without lane lines and with a camera offset, it runs from lane line to lane line; and with a plan that hovers around 1 m/s it comes up once and stays where it is on the road (upstream's rule: five times), never comes up by the hold alone, and goes as soon as upstream's when the light turns green or its place is passed. Its strength: bright while openpilot brakes for the stop, faint in eight other cases, in the same place in all of them and with every setting on or off; faint within 0.3 s of the driver taking the pedals; no flicker while the plan hops for a quarter of a second; and always a soft change. And what of it is on the picture: on both cameras, 3 to 20 m ahead, every braking bar is brighter than any other, and none is drawn on a frame with no calibration. | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_mads_fast_wheel_settings.py` | B | The fast-wheel settings in agreement across `params_keys.h`, `mads.py`, the mici page and sunnylink (15 tests). | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_settings_unknown_values.py` | UF | small-0101 (2027-01-01): ten of the comma 4's pages with the real Params, in a headless window: every number they read, saved as 99, -1 and "x", and no page raises; the personality shown is the one selfdrived drives with, and the file is as it was (2 tests). A new page: add it to the list there. | - | new (2027-01-01) |
| A | `openpilot/selfdrive/ui/tests/test_maps_settings.py` | SL | The maps page contract: gates, confirm flow, dates, glyphs (source-parsing tests). | 0 | new |
| A | `openpilot/selfdrive/ui/tests/test_radar_dots.py` | HUD | The radar dots (push13; 33 tests): `HudRadarDots` registered, backed up and off by default, read with the HUD keys once a second, on the comma 4's toggles page and in sunnylink's HUD section (json equal to the yaml); the lead marks (lead, second lead, held, vision-only, not present); where a dot lands (a pinhole transform: the radar offset, left positive, the path's height, the camera offset, the rect origin, nothing for a non-finite, behind or off-screen track, the draw order and sizes); the subscription (off: no socket and no work; on: one socket read every frame; off again closes it; stale, invalid and unseen tracks draw nothing; a new layout only when an input changed; only what this frame laid out is drawn; `radarTracks` not in the shared SubMaster) and the real socket against a `PubMaster`; the `FORK(HUD)` hooks - the layout after the path at the method's own level, the draw after the road view's fade, under the alerts, inside the scissor; and the pixels, in a headless raylib child - the real mici `ModelRenderer`: off not one pixel and no socket, on the three dots where the projection puts them, white, cyan and a hollow cyan ring, and on a light grey sky each dot's dark rim all round (review finding 2); the real mici `AugmentedRoadView`: tracks at 8 and 9 m on the fade's ~200/255 rows drawn at full strength, nothing else changed (review finding 1). 2026-12-26: 35 tests; no dot where the HUD draws. | 0 | new (push13) |
| A | `openpilot/selfdrive/ui/tests/test_software_update_button.py` | UPD | The real `CheckUpdateButton` in a headless raylib window, in a child process: the label per phase, a background download's label, the highlight on and off, the tap's signal, onroad (6 tests; skipped where no headless window opens). | 0 | new |
| M | `openpilot/sunnypilot/mads/mads.py` | B+C | C (2026-10-04, stock ACC mode only, `elesys_stock_acc` from `HondaFlagsSP.ELESYS_STOCK_ACC`): strips `belowEngageSpeed` on every frame, so MADS turns on at any speed, openpilot engaged or not; after MADS's own state machine puts back, on the frame stock ACC drops out by itself, upstream's `speedTooLow` or `cruiseDisabled` (`_stock_acc_drop_alerts`), so the alert is the one MADS-off gets and lateral stays, and on a refused `pcmEnable` frame `belowEngageSpeed` (`_stock_acc_refused`), so the refusal shows. B: Pauses on a gateway driver override (`LINBUS_REASON_DRIVER_OVERRIDE`, `_gw_paused`), holds the pause in `should_silent_lkas_enable()`, and also fires on the frame MADS is turned on. Since 2026-10-06 the pause ends only on a fresh `0x70B` frame (`grantSeq` moved: `_gw_grant_seq`) that is not an override, or after `GATEWAY_SILENT_RESUME_FRAMES` (300, 3 s) with no new frame (`_gw_silent`; one `cloudlog.warning`), not when the last override frame goes stale. Adds the fast-wheel disable (`EMERGENCY_STEER_RATE` 200, `EMERGENCY_STEER_FRAMES` 2), which applies to **every** car; since 2026-09-30 a setting (`MadsEmergencySteerDisable`, default on; `MadsEmergencySteerRate` 150/200/250/300, default 200), read in `__init__` and `read_params()`. | 0 | CONFLICT |
| A | `openpilot/sunnypilot/mads/tests/test_mads_honda_stock_acc.py` | C | MADS and selfdrived in stock ACC mode, frame by frame through the real `CarEvents` and `StateMachine`: MADS at any speed (also while engaged), `pcmEnable` and its refusal's alert, the drop-out's alerts below and above 37.8 km/h, a brake cancel (14 tests). | - | new |
| M | `openpilot/sunnypilot/mads/state.py` | B | DISABLED branch: an ENABLE that arrives with `silentLkasDisable` goes to `paused`. | 0 | added in the merge |
| A | `openpilot/sunnypilot/mads/tests/test_mads_gateway_pause.py` | B | The gateway pause, resume, brake modes, emergency and enable-frame cases, and the fast-wheel settings; since 2026-10-06 `TestGatewayPauseNeedsAFreshFrame`: a resume only on a fresh released frame, override gaps of 0.3-2.99 s held, the 3 s fallback and the re-pause after it, lost release frames, a silent board, the brake holding the fallback, route 121's frames (55 tests). | 0 | new→moved |
| A | `openpilot/sunnypilot/mapd/nsw_zones/cameras.py` | NSW-CAMERAS | push13: the OSM camera layer - `OVERPASS_QUERY` and `fetch()` (CI only, never on the device), `parse_overpass()` (what counts as a speed / red-light / school camera, what is left out, which way each one checks, duplicates), `CameraHold` (mapd: the camera ahead held through a short gap, never past it, and dropped at once when the matcher is sure of the road and searched it past the camera - the car turned off). Pure stdlib. | - | new (push13) |
| M | `openpilot/sunnypilot/mapd/nsw_zones/build_index.py`, `matcher.py` | NSW-CAMERAS | push13: `--cameras` (an Overpass answer) snaps every camera onto its TfNSW line(s) - for a camera with a direction also the other line of a divided road drawn twice (`_divided_twin`: same limit and type, nothing between; never a street beside the road) - and stores the `c_*` arrays and `cameras_json` in the index (format 2 unchanged); a missing or implausible fetch carries the previous index's cameras over and never fails the build; the OSM credit in the attribution, manifest and `ATTRIBUTION.txt`. The matcher's `camera_ahead()`: the nearest camera within 400 m along the same walk as the look-ahead (`_live_path` / `_dr_path`, split out of it unchanged), on one of its home lines, in the direction of travel; `camera_*` result keys (`camera_walk_m`: how far the search looked, at most 400 m, counted only for a walk that starts along the GPS course). | - | new (push13) |
| M | `openpilot/sunnypilot/mapd/live_map_data/nsw_map_data.py` | NSW-CAMERAS | push13: a second publisher, `customReserved12`, filled once a tick from the matcher's camera ahead through `CameraHold`; its failures are counted and logged and never stop `liveMapDataSP`. release13 (the push13 review's low): nor do they change the NSW limits - the camera's PubMaster is made in a try of its own after the NSW setup (a failure used to disable NSW for the boot), and `CameraHold.update` runs in a try of its own after the matcher's, clearing only the camera (a failure used to set the tick's state to ERROR, publishing OSM). Two tests in `TestCameraMessage`, both failing on push13's file. | - | new (push13) |
| A | `openpilot/sunnypilot/mapd/nsw_zones/tests/test_cameras.py` | NSW-CAMERAS | The Overpass parsing (kinds, exclusions, direction sources, duplicates), snapping (junction approach, carriageway, school zone by TfNSW; `TestBesideOtherRoads`: a street beside the road, a line between two of the same limit, a divided road with a service road outside it, a One Way camera nearer the other carriageway), the camera ahead (direction, other carriageway, side road, continuation, distance and the 400 m edge, waiting at a light, turning off before it, a walk that leaves the car's course not counted as searched, a tunnel by dead reckoning, no layer, the limit look-ahead unchanged), `CameraHold` (also: dropped when matched on another road, kept through hysteresis, a short walk or no heading), and the builder CLI with, without and with a broken camera file (38 tests). `test_nsw_map_data.py` gains `TestCameraMessage` (6). | - | new (push13) |
| M | `openpilot/sunnypilot/mapd/mapd_manager.py` | SL | Marked lines: runs `OsmAutoUpdater` each tick and clears `OsmLastCompleteDate` with the maps; `update_osm_db(request_allowed=True)` acts on `OsmDbUpdatesCheck` only when `OsmAutoUpdater` checked it this tick (upstream's call, with no argument, is unchanged). | 0 | new |
| A | `openpilot/sunnypilot/mapd/osm_auto_update.py` | SL | `auto_update_due()` (pure) and `OsmAutoUpdater`: weekly refresh when parked (no ignition on any panda) on unmetered wi-fi/ethernet, once per boot; `record_completion()` writes `OsmLastCompleteDate`; `answer_request()` clears an `OsmDbUpdatesCheck` (button, OSM panel, sunnylink) that is onroad, has no region or arrives mid-download, before `update_osm_db()` sees it. `is_offroad()`/`is_parked()` are shared with the NSW downloader. | 0 | new |
| A | `openpilot/sunnypilot/mapd/tests/test_osm_auto_update.py` | SL | The refresh decision and the completion recorder, and the request gate (`TestRequestGate`, `TestUpdateOsmDb`). | 0 | new |
| M | `openpilot/sunnypilot/modeld_v2/modeld.py` | B+C+HUD | The same three edits as `modeld.py`. Since 2026-10-12 also its `laneChangeNudgeRefused` line (HUD). | 0 | CONFLICT |
| A | `openpilot/sunnypilot/selfdrive/assets/icons_mici/gateway.png` | HUD | The gateway tile's icon, option "B, inline bridge" (128×88, white on transparent, the harness stubs at 50%). A plain git object, not Git LFS like the other PNGs here: `.gitattributes` exempts it (see that row). The update dialog keeps `icon_software.png`. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/locationd/lat_speed_split.py` | C | SHADOW speed-split lateral factor (2026-10-04, owner decision 9, A_synth L3): torqued's own TLS fit below and above 70 km/h from six running moments per half (`SplitHalf`, `tls_fit`), logged as a `latsplit` line once a minute; applies nothing. Elesys Accord, live (not decimated) estimator only; never raises. Round 8 (2026-10-20, `latsplit v=2`): nine cells instead of two halves - hands (off / on / hard: under 300, 300-1199, 1200+ counts of driver torque in torqued's own override window) x speed (54-70, 70-90, 90+ km/h) - each with the controller's integrator and the roll term (`Cell`, `ctl_stats`, `hands_class`, `band_of`), from a non-blocking SubMaster of its own (`SHADOW_SERVICES`); every line tagged `commit=` `board=` `win=`. | - | new (2026-10-04) |
| A | `openpilot/sunnypilot/selfdrive/locationd/torque_floor.py` | C | Round 8 (2026-10-20): `lataccel_factor_floor()`, `ELESYS_LATACCEL_FACTOR_FLOOR` 1.10 - torqued's factor floor on the Elesys Accord with torque tuning (window 1.10-1.625), only ever raising, never above the prior, not under the relaxed toggle; any failure returns torqued's own floor (CAR doc 2.4). | - | new (round 8) |
| A | `openpilot/sunnypilot/selfdrive/locationd/tests/test_lat_speed_split.py` | C | The moment fit equals `estimate_params()`, moments combine exactly across drives, the split, only torqued's points, `lateralTorqueParameters` identical with and without it, the gating, the log cadence, never raising, torqued running as upstream when the module cannot be imported; round 8: the cells from torqued's override window, the controller sums only while fresh, the shadow's SubMaster never blocking and torqued's own unchanged, the build tags (17 tests; 10 before). | - | new (2026-10-04) |
| M | `openpilot/sunnypilot/selfdrive/car/car_specific.py` | C | 2026-10-04, `FORK(HONDA_ACCORD_9G_AU)`: `STOCK_ACC_ANNOUNCE_FRAMES`; `CarSpecificEventsSP` raises `hondaElesysStockAcc` for the first 5 s of car events of a stock ACC drive only. Upstream file. | 0 | new |
| M | `openpilot/sunnypilot/selfdrive/car/cruise_ext.py` | SL | `update_speed_limit_assist_pre_active_raise_blocked(button_type, v_cruise_kph_prev)` (2026-10-04, narrowed 2026-10-05), a new method; `update_speed_limit_assist_pre_active_confirmed()` is upstream's again. True while the confirm prompt is up (preActive, this or the previous frame) on non-PCM cruise when a `+`/`-` press the OTHER way than asked has RAISED the set speed (route 114: `-` under the gas, 50 to vEgo 72.5 km/h; `+` during a `-` prompt), and `cruise.py` then keeps the set speed it had. A wrong-way press that lowers the set speed or leaves it is upstream's set-speed change (115: `-`, 60 to 59; SET under the gas below the set speed), so for the prompt's `PRE_ACTIVE_GUARD_PERIOD` (5 s, re-armed by every limit change) the driver can still lower it. Neither confirms (the planner takes only the asked-for button). Outside preActive, and on PCM cruise, nothing changes; brake, cancel, main and the gas pedal are untouched. Owner decision 5, narrowed. Since 2026-10-06 the confirm grace: `update_speed_limit_assist_pre_active_confirmed(button_type, held_frames=0)` also swallows the asked-for press that went down within `PRE_ACTIVE_CONFIRM_GRACE` (1.0 s) of card seeing the prompt time out, on the same limit, and sets the set speed to the limit (`_sla_confirm_grace()`, `_sla_grace_confirm()`; the state in `update_speed_limit_assist()`); the rest of that press stays swallowed (`_sla_grace_press`). Non-PCM cruise only. sla-flash (2026-10-19): `_sla_now_consume()` - a press's first action on the key the plan offers at 'now' (`assist.nowKey`, the plan still arriving: `update_speed_limit_assist(..., plan_alive)`) is swallowed and counted (`now_consumed_*`, `_sla_now_press` for the rest of it); `write_speed_limit_now()` puts the count on carStateSP for plannerd. limit-1227 (2026-12-27): what a `+`/`-` press is for is settled as its key goes down (`KeyPress`, `speed_limit_key_down()`): the number asked for on that key (`askKey`/`askTarget`), nothing (the other key while a press is held for the sign; the same key within `SAME_KEY_QUIET_FRAMES`, 1 s, of the press that set a limit), or an ordinary step. A press whose number has changed or gone by the time it acts does nothing. `+` is kept from raising the set speed in all 6 s of a `press -` question and for the whole of a press begun in it. `update_speed_limit_assist_v_cruise_non_pcm()` no longer writes the limit again when the planner catches up a frame late (`echo`). limit-0101 (2027-01-01): `_question_stale` - the plan's question without a number (`askTarget` 0): the asked key does nothing, a press of it that is down is spent. `_plus_steps`: `+` is an ordinary step in a `press -` question that is quiet for one of `QUIET_PLUS_STEPS` (first limit since cruise on, far above it). | 0 | new (2026-10-04) |
| A | `openpilot/sunnypilot/selfdrive/car/blr_board.py` | BLR | `BlrBoardParams`: card's `stage()` (notes only, 100 Hz) and `write()` (`params_thread`) of `BlrBoardVersion`, `BlrBoardBuild`, `BlrBoardSeenAt` and `BlrLastDrive` from `carStateSP.brakeLampRelay`; never raises into card (push11, 2026-10-21). | - | new (2026-10-14, `blr`) |
| A | `openpilot/sunnypilot/selfdrive/car/honda_stock_acc.py` | C | 2026-10-04: the stock ACC mode's settings snapshot (`HondaElesysStockAccSaved`) and restore, `preserve_long_settings()` (setup_interfaces) and `LongSettingsRestore` (card's params thread, `SETTLE_S`); "deleted" includes back-at-default after manager's default loop; every step guarded. | - | new |
| M | `openpilot/sunnypilot/selfdrive/car/interfaces.py` | C | `FORK(HONDA_ACCORD_9G_AU)` in `_initialize_torque_lateral_control()`: keeps `latAccelOffset` across the EnforceTorqueControl / NNLC re-run of `configure_torque_tune()`, which resets it to 0.0 (2026-10). Only `HONDA_ELESYS` carries a nonzero seed (-0.43); every other car ends where upstream leaves it. Since 2026-10-04: `preserve_long_settings()` before `_cleanup_unsupported_params()` in `setup_interfaces()`, and `HondaElesysStockAcc` in `initialize_params()` (stock ACC mode). Batch 3 (2026-10-05): the pump rule's key and `HondaElesysBrakeLawV2` in `initialize_params()`; the pump rule's key is `HondaElesysPumpC1b` since 2026-10-06 (`HondaElesysPumpV6` before). 2027-01-02: `HondaElesysSoftLetGo` too. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_honda_elesys_soft_let_go.py` | C | 2027-01-02: the LET GO trial (`HondaElesysSoftLetGo`, default off, flag 128) reaching `_initialize_honda()` through `initialize_params()`; off identical to no setting, an unreadable value off, never in stock ACC mode or on another Honda (4 tests). | - | new |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_honda_elesys_pump_brake.py` | C | Batch 3 (2026-10-05): the pump rule (since 2026-10-06 `HondaElesysPumpC1b`, default on, flag 64) reaching `_initialize_honda()` through `initialize_params()`; off identical to no setting; never in stock ACC mode or on another Honda; the retired keys - `HondaElesysPumpV6` and, since round 5 (2026-10-09), `HondaElesysBrakeLawV2` - are neither registered nor handed over, and their files, "0" or "1", set no flag (7 tests). | - | new |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_blr_board.py` | BLR | Twins of the gateway identity tests for the BLR, the params' lifetimes and types, writes only from `params_thread`, `BlrBoardParams` against real Params, and E.7 on the source: `brakeLampRelay` and the `Blr*` params nowhere near selfdrived, controls, MADS, the C++ pandad, opendbc's car code or safety (19 tests, branch `blr`). Since 2026-10-31 the guard allows exactly one reader on a controls path, `brake_lamp_alert.py`, and `TestTheOneSelfdrivedReader` holds it to raising ET.WARNING events only, naming only its five events, writing nothing it reads, and having its events read by nothing on a controls path, with selfdrived touching it exactly twice (23 tests). | - | new (blr) |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_honda_stock_acc.py` | C | The param reaching the hook, the snapshot and restore (the UI's race at every tick before the settle, a reboot in between, a drive that ends early, a left-over snapshot, a broken one), the banner (15 tests). | - | new |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_speed_limit_confirm_buttons.py` | SL | The buttons while asked: a wrong-way press that would raise the set speed is ignored (114's `-` under the gas, `+` during a `-` prompt, SET under the gas just above the set speed, short and long), one that lowers it works (115's `-`, repeated `-`, a long `-`, SET under the gas below the set speed); the right press confirms as before, also after a wrong one; outside preActive, at the limit and on a PCM car nothing changes (12 tests; 5 fail on the code before batch 2, and 5 on the unnarrowed rule of 2026-10-04). | - | new (2026-10-04) |
| M | `openpilot/sunnypilot/selfdrive/controls/controlsd_ext.py` | B | Fills `CC_SP.lateralControl` from `lac_log` and `LaC`; since 2026-10-12 also `steerSaturated` (selfdrived's `steerSaturated` decision, `0x500 OP_SATURATED`) through `self.steer_saturated`. sla-flash (2026-10-19, SL): subscribes `longitudinalPlanSP` and fills `CC_SP.speedLimitNowFlash` from `assist.armedSpeed` (`now_flash_speed()`, `NowFlashHold`). limit-1227 (2026-12-27): from `assist.flashSpeed`, the held press or the open question. | 0 | auto |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/close_follow.py` | CF | push13: close follow in queues, shadow; release13: live behind the user's switch. `close_follow_applies()` (the re-entry ramp's gate), `read_switch()` / `read_mode()` (`CloseFollow`, unreadable = shadow), the safe limit (`close_t_follow()`: `schedule_t_follow()` at `schedule_speed()` = max(vEgo, vLead + 2 s x (aLeadK - 0.3)+) since the release13 review (max(vEgo, vLead) before), never more than `GAP_DEFICIT_MAX` 1 m (0.85 m since round 3) of gap under the personality's, `close_jerk_factor()` = max(1.0, the personality's), `speed_weight()`, `lift_speed_weight()`, `CF_FADE_SPEED` 22 km/h), the trips added in release13 (`lead_hard_now()` and the 3 s hold, the filtered pitch's downhill, `time_to_collision()` / `ttc_short()`), `CloseFollowSwitch` (activation: wanted whenever engaged), `GapGuard` (the closer gap's authority: 0 on any trip and, since the review, at the hand-back; 1 s hold, 0.5/s rise), `LeadSpeedWindow` (leadOne's own 0.5 s speed slope, because aLeadK trails a braking lead), `LeadFollowLift` (zoompilot's Lead Follow Assist adapted, MIT notice in the docstring) and `CloseFollow`, the planner's handle: its own `LongitudinalMpc` (seeded from the plan's, run only while eligible; in shadow only after the plan is sent, `defer`/`run_deferred()`), the blend, the lift, `set_mode()` / `_poll_switch()` (the switch every 3 s and at every engage), `raised` (its candidates' min() against the plan's own: what it does to the plan), `tightening` (the HUD mark: live, engaged and `raised` >= 0.02 since the review), `gap_closer`, `customReserved10` and the `closefollow` cloudlog line (at most one per 10 s, error level, with the slowest solve and step, the switch, the share tightened and the most it raised the plan); any exception inside it is logged once and turns it off for the drive, handing back the plan's own values. Round 2 (release13's verification): the real gap (`real_weight()`, `realDeficit` - the radar gap against the personality's own desired gap, filtered over 0.5 s per car - nothing raised from `REAL_GAP_MAX` 0.9 m short (0.8 m since round 3), faded over the 0.25 m before; it scales the gap and the lift), the pull-away (leadOne's aLeadK over 0.3 m/s^2 for 0.5 s: a soft trip for both), `CF_SPEED_IN_BP` (the closer gap in over 3.6-7.2 km/h), the 1 m cap at the schedule speed, `T_FOLLOW_FALL` (0.1 s per s), a radar track swap as a new car in `GapGuard`, the hand-back resetting the lift too, no `tightening` at a standstill, `rmax` in the summary line. Round 3 (round 2's verification): `GAP_DEFICIT_MAX` 0.85 m and `REAL_GAP_MAX` 0.8 m (the real gap had run 1.03-1.15 m short of push12's), `rraw` in the summary line (the unfiltered deficit while the gap is in and `REAL_RAW_TAIL_S` after). push14: live only in the dash's 1-bar mode - `CloseFollow(..., one_bar_gate=True)` (the planner's) reads `selfdriveStateSP.closeFollowOneBar` every plan (`read_one_bar()`, `_poll_mode()`, `_wanted_mode()`: the switch on AND the 1-bar mode), shadow until its first plan, and since its review the switch re-read on the plan the 1-bar mode comes on; `customReserved10.oneBar` and `bar=` in its two cloudlog lines; `close_follow_applies()`, `read_switch()` and `SWITCH_PARAM` moved to `close_follow_gate.py` and re-exported. 2026-12: `update_mpc(..., mpc_model=None)`, what the plan's own MPC got for the model's leads (`None` on this car), never `sm['modelV2']`. | - | new (push13) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/close_follow_gate.py` | CF | push14: where close follow runs (`close_follow_applies()`) and its switch (`read_switch()`, `SWITCH_PARAM`), moved unchanged out of `close_follow.py` so `distance_bars.py` - in selfdrived and controlsd - does not load close follow's MPC. | - | new (push14) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/distance_bars.py` | CF | push14: the Elesys Accord's four dash bars - `lead_distance_bars()` (controlsd), `next_mode()` (the four-step cycle and, with the switch off, upstream's three), `DistanceBars` (selfdrived's handle: the press, the params thread's read and the lock; push14's `PENDING_READS` became, in push15, the press writing through selfdrived's `ParamsWriter` and the read keeping its value while `in_flight()`), `four_bars_apply()` = `close_follow_applies()`; since its review `personality_picked()` (a personality picked in sunnylink's app or restored from a backup - `sunnylink/utils.py` - leaves the 1-bar mode: cleared before it lands, only on a change); since push15's review `DistanceBars.read_params()` also leaves the 1-bar mode itself on a read that sees a personality no press wrote (`_last`, `_leave_one_bar()`: `CloseFollowOneBar` False through the writer), for a setting that read the flag stale during a stall or has no clear of its own. The HUD_DISTANCE evidence from the owner's drives (stock-only since the review) is in its docstring. | - | new (push14) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_distance_bars.py` | CF | push14: the four steps and the wrap, the switch off (upstream's three; a remembered 1-bar mode stepping to 4 and cleared), what a press writes (only what changes; the params thread's reads nothing), persistence across drives, the first press after the update, the long press unchanged, every other car and mode upstream's - all through `SelfdriveD.distance_button()` / `read_personality()` and `CruiseHelper` - the lock and a read before the write lands; on the wire, through the real Honda CarController: `HUD_DISTANCE` 0 / 3 / 2 / 1 for 4 / 3 / 2 / 1 bars with every other frame (the SCM_BUTTONS stand-down among them) the same in all four modes, no ACC_HUD in stock ACC mode whatever the bars, a Nidec Civic personality + 1. The review (`TestASettingLeavesTheOneBarMode`, 6): a sunnylink pick leaves the 1-bar mode and aggressive picked there afterwards is 2 bars, the personality in effect picked again changes nothing, the flag is cleared before the personality lands, a backup restore never enters it (not BACKUP), sunnylink cannot write it, every other car writes nothing. push15 (`TestASlowDisk`, 7, four failing on `67c9ebae2`): a `SlowDisk` holding both of selfdrived's write paths (its handle's non-blocking FIFO and the real `ParamsWriter`'s thread) with reads never held - 1 bar holding while its write waits, three presses back to the disk's stale value, the backlog draining without a flicker, a write landing during a read, a setting applying once nothing of the press's is in flight, every other car upstream's write and read, and route 157's own 51 presses, two stalls and five comma 4 page picks; every press writes through a real `ParamsWriter`. push15's review (5 more, 35 in all; 4 fail on `040f3e244`): page picks and a sunnylink pick while the press's 1-bar write waits (the True replaced in the writer's queue, or followed by the False), a personality written with no clear at all, two presses landing before a read (no clear), and `TestTheComma4Page` (the page parsed: its clear and its personality on one handle, clear first). | - | new (push14) |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/dec/dec.py` | C | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: the lead filter skips a held lead through `held_lead.real_lead()` (radard's clutter guard, CAR doc 5.3); a held lead would switch DEC to ACC and drop e2e's stop. **Removed 2026-12** with upstream's DEC. The planner reads `real_lead()` itself. | 0 | new (2026-10-09) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_hold.py` | C | 2027-01-01: `SpeedHold`, the set speed on an open road on `HONDA_ELESYS` (CAR doc 10.9): the model's request raised by at most 0.50 / 0.25 / 0.17 m/s² by personality, from 38 km/h and in full from 45, and the model's own on every frame it asks for a shut gas pedal or less (`PEDAL_SHUT_*`) or the car is over the set speed by more than 1 km/h. Fades out from 10 to 15 km/h under the set speed (`MISSING_BP`) unless the set speed was raised (`_far_asked()`), which counts only with no car nearer than `ASKED_CLEAR` (5 s), and ends with 10 km/h lost since (`RAISE_LOST`) or a speed limit under the highest one since the raise (`known_limit()`, from `change_hold.py`'s `speed_limit_final_last`). Behind a car no nearer than `LEAD_TIME` s + `LEAD_ROOM` m (about 2 s), or `LEAD_NEAR` (3 s) at 50 km/h and under. Second version 2027-01-02; the first gave at most 0.30 / 0.15 / 0.10 above 50 km/h and went out at a request of -0.10. `speed_hold_applies()` (the re-entry ramp's gate), `read_switch()` (`ElesysSpeedHold`, unreadable = off), `HOLD_*` and `*_BP` its numbers. | - | new (2027-01-01) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_speed_hold.py` | C | 2027-01-01: the rule in the real planner (53 tests since 2027-01-02, 23 before); `test_planner_hook_order.py` pins its place, `test_driving_settings.py` its switch and the numbers in its texts. | - | new (2027-01-01) |
| M | `openpilot/selfdrive/ui/mici/layouts/settings/driving.py`, `openpilot/selfdrive/ui/sunnypilot/personality_text.py` | C | 2027-01-01: "hold set speed" (`ElesysSpeedHold`) after close follow's switch, visible with it; its eight cards say where it works, what a raised set speed does, how near it gets to a car, that the car can reach a light or a slower car faster, and to be ready to brake (2027-01-02); the personality text says what the personalities do to it. | 0 | auto |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/follow_time.py` | C | 2026-12: `get_t_follow()`, relaxed 1.75 s on `HONDA_ELESYS`, upstream's table elsewhere. The plan, close follow and the lead brake read it. | - | new (2026-12) |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/longitudinal_planner.py` | C | 2026-12, `FORK(HONDA_ACCORD_9G_AU)`: `NoStopHold` in place of upstream's `StopHold` on `HONDA_ELESYS` (`tests/test_stop_hold_elesys.py`). Earlier fork hunks are under SL and BENDS. | - | auto |
| A | `openpilot/sunnypilot/selfdrive/car/initial_cruise.py`, `torque_v0.py` and their tests | C | 2026-12: two one-time steps on `HONDA_ELESYS`, called from `interfaces.py`: `InitialCruiseSpeedKph` 105 over upstream's default, and `TorqueControlTune` 0.0. Each records itself in a param and never runs again. | - | new (2026-12) |
| M | `openpilot/sunnypilot/models/helpers.py`, `manager.py`, and both models settings pages | - | 2026-12: `Offroad_DrivingModelReset` when an update drops the selected model (`models/tests/test_model_reset_alert.py`). Every car. | - | new (2026-12) |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/e2e_alerts_helper.py` | C+UF | 2026-10-09, `FORK(HONDA_ACCORD_9G_AU)`: `has_lead` skips a held lead through `held_lead.real_lead()` (radard's clutter guard, CAR doc 5.3). small-0101 (2027-01-01), sunnypilot pull request 2135 (open), `FORK(UPSTREAM-FIX)`: no chime in P, R or N, or with the gear not known (`NOT_FORWARD_GEARS`). The pull request asks for D or `CarInterface.DRIVABLE_GEARS`, which on a Honda is S alone, not L. | 0 | new (2026-10-09) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_e2e_alerts_helper.py` | UF | small-0101 (2027-01-01): both chimes in each of the ten gears, this car's lever positions through its own `CarState`, and one chime on leaving P with the road open (3 tests). | - | new (2027-01-01) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/e2e_stop.py` | C | push19 (2026-11-11): `E2EStopEntry`, `e2e_stop_applies()`, `plan_comes_to_rest()`, `grade_ok()`: the red-light stop entry - the e2e candidate's stop flag also on below 0.8 m/s with the model's accel under 0.1, its plan under 0.1 m/s 2 s out (0.3 in the design; 0.1 after the review's give-way finding, 2026-11-12) and the pitch in -0.044..+0.0175 rad, latched while that rule holds; at rest (below 0.1 m/s) the model's own flag decides, no new latch; the model's own flag passed through; one `e2estop on` line per engagement, never at rest; this car with op long, not stock ACC mode, `HondaDynamicTuningEnabled` on (RED-LIGHT-STOPS-2026-11.md 4). | - | new (push19) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/elesys_radar_guard.py` | C | 2026-10-09: radard's clutter guard on `HONDA_ELESYS`. A track under 3 m/s matches the camera's lead only if the camera is at most 3 m/s faster (0.15 m/s per meter beyond 20 m, up to 10 m/s); the low-speed override takes a moving track as upstream (1 m/s for 3 radar updates, latched, or `vLeadK` 1.5 m/s for 2, each only if the track's own range moves away at 0.7 m/s and half its radar speed), and any other only with a confident camera lead (prob above 0.55, until it falls to 0.5) within 1.5 m or 1 m/s; with no lead at all, a refused in-path track holds the plan (a lead at the car's speed and the MPC's desired distance, marked `radarTrackId` -2 - the track's id, for the MPC only); the odometer skips a non-finite `vEgo` (CAR doc 5.3). Round 8 (2026-10-20): `long_range_track()` / `long_range_agrees()` and `LR_*` - for leadOne, on a frame where radard fell back to the camera's lead, a stationary track (under 1.5 m/s) within 20% of the camera's range and 1 m of its side, with the car above 5 m/s, the camera's lead 50 m or more away at filtered prob 0.9 or more, once the same track has held 6 frames (0.3 s); since the round 8 review not while a moving track (over 3 m/s) sits within 30% of the camera's range and 1.5 m of its side (`long_range_moving_near()`, `LR_V_MOVING`, `LR_MOVING_*`), and only with op long outside stock ACC mode (`long_range_applies()`). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/reentry_ramp.py` | C | Round 8 (2026-10-20): `ReentryRamp`, `reentry_ramp_applies()`, `lead_decel()`: for 1.5 s after a gas override (the gas pressed within 0.5 s; an engagement is upstream's since the round 8 review) the plan may fall at most 1.5 m/s^3 from `min(aEgo, 0)`; skipped on FCW, the MPC's crash flag, an MPC plan or trajectory under -2.0, any plan under -2.0 or a lead braking harder than -2.0 (the last three since the review); at 3 m/s or more; `HONDA_ELESYS` with op long, not stock ACC mode; one `reentryramp` line per re-entry where it bound (CAR doc 10.8). | - | new (round 8) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/smart_cruise_control/bend_ease.py` | BENDS | push13: `BendEase`, `BendTune` (`ELESYS_TUNE`), `bend_tune()`, `plan_curvature()`: the bend ahead from modelV2's plan (curvature per point, SCC-V's 97th-percentile spike guard), an episode from 1.0 m/s^2 for 0.3 s to under 0.9 at the start speed for 1 s (leaky counters), the brake curve to 1.1 m/s^2 held (falls at once, rises 0.3 m/s per s), never under 55 km/h, 15 km/h off the start or 0.6 m/s^2 under vEgo, at most 0.5 m/s^2 over it; gas and 2 s after, not steering, long off, lane changes. Its other pieces: `LongitudinalPlannerSP` builds it, calls `update()` after SCC, `apply()` after its `min()` over the targets (live only: a lower bend speed takes over as sccVision, the chosen source's accel kept for the MPC; upstream's targets dict untouched) and `publish()` after longitudinalPlanSP (`sunnypilot/.../longitudinal_planner.py`, one import and four marked places); `plannerd.py` adds `customReserved11` to its PubMaster; `custom.capnp` `CustomReserved11` @0-@10 (`vGoal` @10 and the line's `goal=` / `slow=` since the review); `services.py` `customReserved11` (20 Hz, qlog 1 in 2); `params_keys.h` `BendEaseMode`; sunnylink `vehicle.yaml` honda section (and the compiled `settings_ui.json`). 2026-10-30 (UP): a docstring note - the planner's floor is -0.5 since #39060, so live the ease gets 0.5 m/s^2 at most, and its replay was made with -1.2. | - | new (push13) |
| M | `openpilot/selfdrive/ui/sunnypilot/mici/onroad/hud_model.py` | BENDS | push13 review: `BEND_SERVICE`, `BEND_LIVE`, `bend_target()`; `curve_target()` shows the bend ease's `vGoal` while `customReserved11` says live, limiting and in an episode and the planner's source is sccVision, ahead of SCC-V's own rule; the docstring's message list. One marked branch. | 0 | new (push13) |
| M | `openpilot/selfdrive/ui/sunnypilot/ui_state.py` | BENDS | push13 review: `customReserved11` in `sm_services_ext`, first in the list (NSW-CAMERAS adds `customReserved12` after `modelDataV2SP`). One marked line. | 0 | new (push13) |
| A | `openpilot/selfdrive/ui/tests/test_hud_bend.py` | BENDS | push13 review: the curve item and the bend ease - its `vGoal` while live and limiting whatever SCC-V's state, the stock rule in shadow, off, between episodes, not limiting, stale or absent, only with sccVision as the source, as the curve in 5 km/h steps and not for the accel cap, and the UI's subscription (6 tests). | - | new (push13) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/smart_cruise_control/tests/test_bend_ease.py` | BENDS | push13: the rule on plain inputs (start, end, the brake curve, the hold, the caps, every gate), the param, the service, the struct, plannerd's PubMaster, the sunnylink item, and the real planner and MPC: shadow and off bit-identical to the planner without it, live easing at 0.6 m/s^2 at most through sccVision, a lower SCC-V or SLA target left alone, the MPC started from the chosen source's accel, behind a lead a rise only where the planner's own speed has eased, every other car and stock ACC mode upstream's and silent. Since the review also the hold restarting after the gas, the leaky end counter, `vGoal` and the line's `slow=` against the accel cap (44 tests). 2026-10-30 (UP): live, the ease gets the planner's cruise floor, 0.5 m/s^2 since #39060, not its 0.6 (`test_live_eases_through_scc_vision_at_0_6_at_most`). | - | new (push13) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/lead_brake_assist.py` | LBA | 2026-10-24: `LeadBrakeAssist` (the projection of leadOne: the raw decel, henryopen hcop c3aba1e72/ec47d05ad/628dad62c adapted; the tau attack, CarrotPilot carrot-wip `lead_dynamics.py`; both MIT), `LeadBrakePlanner` (the planner's hooks: `before_mpc()`, `after_plan()` with the second MPC solve from the planner's warm start, `publish()` of `customReserved13`, the `leadbrake` cloudlog line), `lead_brake_applies()`, `read_mode()` (`LeadBrakeAssistMode`, once at plannerd start; in `lead_brake_mode.py` since `lead-0101`), `lead_brake_planner()`, `camera_slowing()`. Mode 1 (shadow) was the default until `lead-0101`. After the review (2026-10-24): 60 m, the camera or a second sample, a fall resting on one reading needs a second, the tau factor given back when the lead stops falling, radarState's time, the comparison skipped when another layer changed the MPC's candidate, the second MPC's warnings tagged (`leadbrake: second mpc`), episodes merged instead of dropped, `customReserved13` only on frames that matter plus 1 Hz. 2026-12: `before_mpc(..., mpc_model=None)` for the comparison solve (`None` on this car); `model` is still modelV2, the camera's lead as evidence. lead-0101 (2027-01-01): mode 2 (live) is the default (`MODE_DEFAULT`; `MODE_FALLBACK` shadow for a setting that cannot be read), `cam_only` (nothing acts unless the camera sees the same car slowing, on every frame; `RADAR_TO_CAMERA`, 4 m or 20%, 2 m across), `still_braking()`. | 0 | new (leadbrake) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/lead_brake_mode.py` | LBA | `lead-0101` (2027-01-01): the light half of `lead_brake_assist.py`, which re-exports it: `PARAM`, the modes, `stored_mode()` (0, 1, 2, shadow for anything else that is stored, `None` for nothing) and `read_mode()` (the default for nothing, shadow when the store fails). Shared by the planner, `params_migration.py` and `sunnylinkd.py`, so that none of them loads the MPC for it. | - | new (2027-01-01) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/held_lead.py` | C | 2026-10-09: the mark on a held lead (`HELD_ID_BASE` -2, `held_id()`, `is_held()`, `held_track_id()`) and `real_lead()`, the test every `leadOne` reader but the MPC uses (CAR doc 5.3). No dependencies. | 0 | new (2026-10-09) |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/latcontrol_torque_ext_base.py` | B | `update_output_torque()` also freezes on the owning controller's `integrator_frozen`. | 0 | added in the merge |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/latcontrol_torque_v0.py` | B | The same integrator hold as `latcontrol_torque.py`. | 0 | auto |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/longitudinal_planner.py` | SL+BENDS | Passes `resolver.map_limit_frozen` into `SpeedLimitAssist.update()`. Since round 5 (2026-10-09) the resolver's output goes through `SpeedLimitChangeHold` (`self.limit_hold`) before SLA, and the held limit is what `longitudinalPlanSP.speedLimit.resolver` publishes (limit, last, final, final last, valid flags, offset; distance and source stay live), so card, selfdrived and the UI see the limit SLA sees. push9: `update_now_window()` feeds `sla.now_confirm` each frame with what the HUD's `ApproachState` reads (liveMapDataSP's look-ahead run down by vEgo, the held map limit, carState), before SLA; since the push9 review also `enabled` (`sla.now_card`, `HudApproachingLimit`), the resolver's offset and the car's `pcmCruiseSpeed`. sla-flash (2026-10-19): publishes `assist.nowKey`/`nowLimit`/`nowTarget` (`sla.now_offer`) and `armedLimit`/`armedTarget`/`armedSpeed`/`armSeq`/`armEnd`. limit-1227 (2026-12-27): publishes `assist.askKey`/`askTarget` (`sla.ask`) and `assist.flashSpeed`/`flashQuiet`. push13, `FORK(BENDS)`: builds `BendEase(CP, CP_SP)` (inert on every other car); `update()` right after SCC, `apply()` right after the min over the targets (live only: a lower bend speed takes over as `sccVision`, the chosen source's accel kept), and `customReserved11` sent after `longitudinalPlanSP`. limit-1227: `update_now_window()` also passes the limit the change hold is holding back (`pending`). limit-0101 (2027-01-01): `update(..., limit_waits=)` tells Speed Limit Assist that the hold is holding another limit back. | 0 | new |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/speed_limit_assist.py` | SL | With `SpeedLimitMapStrict`: prompts only for a real new limit (`_last_nonzero_limit`), no prompt when engaging on a carried or frozen limit, PCM ADAPTING with no limit goes ACTIVE. Since 2026-10-06 (ungated) the confirm grace: `PRE_ACTIVE_CONFIRM_GRACE` = 1.0 s; `update_buttons(release_toggle, pressed=0)` dates each press by when it went down; the non-PCM timeout opens the grace (`_start_confirm_grace()`), INACTIVE confirms a release of the asked-for button that went down by its deadline on the same limit (`_confirm_grace_open`, `_get_button_release(..., down_by=)`), and any other state closes it. Round 5 (2026-10-09, ungated): `apply_confirm_speed_threshold` also asks when `not pcm_op_long` and the new limit is below the set speed, whatever its value (a higher one still raises the set speed by itself); the 1 s change hold is fork-owned, in `change_hold.py` (fix round 1 moved it out of this file, which is upstream's again but for the hunks above). push9 (2026-10-13, ungated, non-PCM only): a '+'/'-' release during 'now' (`now_confirm.py`) arms that coming limit (`_now_confirm_presses()`: engaged on this and the frame before, SLA active or inactive); when exactly that limit comes into force, ACTIVE stays active and INACTIVE goes straight to active (`_now_confirm_take()`), so card sets it on that frame with no prompt; any other limit is the prompt as before. push9 review: `now_card` (`HudApproachingLimit`, read with the other params), and the PCM path drops the queued releases each frame. sla-flash (2026-10-19): `update_now_consumed()` takes card's report (`carStateSP.speedLimitNow`) and `_now_confirm_presses()` arms exactly that (never the limit in force the frame before); the releases only disarm (the other key); `now_offer` - `NowConfirm.offer()` under the guards above - is what the planner publishes as `assist.nowKey`/`nowLimit`/`nowTarget`; `armEnd` reasons on every disarm. limit-1227 (2026-12-27): `ask` - the key and the set speed being asked for, at 'now' and in the prompt alike (`_asked()`, `question_target`). The question is one 6 s box (`question_open`: the 5 s prompt and its grace), a new limit inside it starts its own 5 s, no 'now' offer while it is open or for `LIMIT_SET_QUIET` (1 s) after a limit was taken, no question where the set speed goes up by itself, a press confirms only the number that was on the last two plans when its key went down (`_number_asked()`; none after `PLAN_LATE`, 0.3 s, without a plan, except in the prompt's 5 s: card may have made that press a step), and a key that is down already cancels a press held on the other one. The dash: `_update_flash()` decides, as a question opens or gets a new limit, whether the cluster flashes it (`flash_target`), and if not why (`flash_quiet`, `QUIET_*`: the first limit since cruise came on, more than 25 km/h above it, cancelled in the last 15 s, `SpeedLimitDashFlash` off); a held press flashes whatever the setting. 2027-01-01 (`camfix-1231`): ACTIVE no longer goes inactive on the frame a new limit begins, the only one that shows it, but asks for that limit, and a higher one does not raise a set speed that is still moving (`_set_speed_moving`). The PCM machine is upstream's. limit-0101 (2027-01-01): while the change hold holds another limit back (`_limit_waits`, `_question_stale`) `ask` is `(key, 0)`: no box, no flash, and no press takes the old number. And `QUIET_PLUS_STEPS`, `_plus_in_quiet_question`: such a `+`, down with that number in the box (`_plus_beside`), ends the question. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/change_hold.py` | SL | Round 5 (2026-10-09, ungated, D5.2): `SpeedLimitChangeHold` passes a different limit only on its 20th consecutive plannerd frame (1 s, upstream's unused `SPEED_LIMIT_CHANGED_HOLD_PERIOD`), and the first limit, losing it and the same limit coming back at once. Fork-owned so the upstream file stays small. limit-1227: `pending_last`, the limit being held back. | - | new (2026-10-09) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/now_confirm.py` | SL | push9 (2026-10-13, owner, route 137): `NowConfirm` - the 'now' window, the comma 4's own (the live look-ahead under 'Near', or held after it ended within reach for `APPROACH_HOLD_S`), a press in it arming exactly that limit in its direction, a press the other way disarming, the arm lapsing `ARM_KEEP_S` (2.5 s) after 'now' closes unless the change hold is holding; `NEAR_M`, `reached()` & co, which `hud_model` imports from here. push9 review (2026-10-14): `ComingLimit` - the coming limit's whole state machine (look-ahead, run-down, the count-down-only hysteresis, the 15 s / 500 m window, the hold and the drop), on plain values - is the one the HUD's `ApproachState` and `NowConfirm` both run, so they cannot disagree about 'now' (they did on routes 10f/112/129/12a); `confirm_target()` (limit + offset, clamped as the confirm stores it) decides the key and the number of `NowConfirm.offer()`, which the screen's box shows; `update(enabled=)` - nothing with `HudApproachingLimit` off. push9 re-review: `track()` - presses that took the set speed past the armed target disarm, so the limit coming into force cannot turn it back. sla-flash (2026-10-19): `arm()` (card's report) arms, `press()` only disarms the other key, `offer()` gives the key card may take, `last_end`/`arm_seq` (`END_*`) for the logs, and `NowFlashHold` - controlsd's 2-cycle hold of the cluster flash. limit-1227 (2026-12-27): `ComingLimit` takes a different number only from its second map message in a row (`_said_twice()`), and with `pending`, the limit plannerd's change hold is holding back, no other one is announced (the screen works the same limit out itself, `hud_model.waiting_limit()`); a held press is dropped as soon as the map has settled on another limit (`END_OTHER_LIMIT`). | - | new (push9) |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/speed_limit_resolver.py` | SL | With `SpeedLimitMapStrict`: `MAP_HOLD_TIMEOUT` (drop a carried map limit after 10 s untagged with good GPS), GPS-loss freeze held until the road name changes or `MAP_GPS_SETTLE_TIME` after GPS returns, `map_limit_frozen`. `sm.valid` is read only in strict mode. | 0 | new |
| M | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_assist.py`, `test_speed_limit_resolver.py` | SL | The existing suites run with strict on (base) and off (subclasses). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_confirm_grace.py` | SL | 2026-10-06: card's `VCruiseHelper`, selfdrived's `ButtonStateTracker` and the planner's `SpeedLimitAssist` together, with lags: the asked-for press 0-0.95 s late confirms in both directions with no set-speed step, a long press confirms and never walks, after 1.0 s / the wrong button (short or held) / a changed limit / a new prompt it is an ordinary step, wrong then right confirms, inside the prompt as before, card and planner never disagree from 0.80 to 1.20 s late, no card grace on PCM cruise (31 tests). limit-1227: `+` in the second after a `press -` prompt does nothing (limit-0101: but a step for the first limit since cruise came on). | - | new (2026-10-06) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_map_strict.py` | SL | Resolver + SLA + cruise on the non-PCM path: carried limit, junction gap, engage untagged, tunnels, PCM contrast. Since round 5 the `Drive` harness has plannerd's change hold between the resolver and SLA. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_drop_prompt.py` | SL | Round 5 (2026-10-09): card + selfdrived + the change hold + SLA (the confirm grace's `Rig`): 110 -> 100 and 100 -> 90 are prompts and the set speed stays the driver's, '-' confirms with no 109 on the way, '+' inside the prompt does nothing, a second drop prompts again, a rise still raises the set speed by itself (1 s later), a flicker inside the hold never counts, route dd's 2 s flip-flop (two prompts, set speed untouched), engaging above a lower limit unchanged; the threshold rule for non-PCM and PCM op-long; `SpeedLimitChangeHold` alone; plannerd publishing the held limit (19 tests). | - | new (2026-10-09) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_now_confirm.py` | SL | push9: card + selfdrived + SLA + mapd's 1 Hz look-ahead (the grace test's `Rig`): the window is the screen's 'now' (one definition), a press at 'now' sets the limit within two planner frames of it coming into force with no prompt, the wrong way / further out / another limit / a phantom / cruise off / PCM change nothing, and the key and the number offered; since the push9 review also the HUD's `ApproachState` and `NowConfirm` fed the same frames (lost far out, the bounce over 50 m, walking pace), the key with an offset, and the coming limit switched off; since the re-review pressed past the target (disarmed, never raised back) and onto it (still the confirm) (24 tests). sla-flash: no change at the press and one at the sign (both keys, SLA active or inactive), a long press taken whole, a walk begun before 'now' left alone, the same key again while armed, the other key, a higher limit SLA raises itself, '-' under the gas, every place the feature cannot apply, the hand-over race over every plan/button lag, the arm/offer/end rules, `NowFlashHold`, card's side and its report on the builder (76 tests). limit-1227: the other key only cancels; another number said twice ends the arm. | - | new (push9) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/speed_limit_chain.py`, `test_speed_limit_question.py` | SL | limit-1227 (2026-12-27): `Chain` / `Signs`, a drive past speed signs through the real code of card (`Car.state_update`), selfdrived's `ButtonStateTracker`, controlsd (`state_control_ext`), the honda CarController (the `CRUISE_SPEED` byte of every ACC_HUD) and `plannerd.main`'s own loop with `LongitudinalPlannerSP`; only sockets, hardware, the driving models and the clock are replaced. The tests on it: what is asked (`askKey`/`askTarget`) before and after the sign, with an offset, with a press held, with cruise off; the dash's 0.4 s / 0.2 s. With the button and map fixes: every made-up drive the design was checked with (`CASES`), each also with a plan 30 and 60 ms on its way; the box second by second; `ComingLimit` and `NowConfirm` on plain values; and random drives held to the rules in `check_the_set_speed()`. With the dash: when it flashes and when not, to the byte on the bus; the setting; cruise off and a dead planner end it; `check_the_dash()` on every drive. A planner that stops for a moment and goes on (`plan_dead_from`, `plan_back_at`, `plannerd_stuck`): one change for one press, and no answer lost. limit-0101: `TestTheStaleQuestion`, and in `check_the_set_speed()` that nothing takes a number the map has left. `TestPlusInAQuietQuestion`. | - | new (limit-1227) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/steer_saturated.py` | B | 2026-10-12: `SteerSaturatedAlert`, upstream selfdrived's `steerSaturated` conditions (saturated, no steering press in 2 s, desired lat accel over 1.0, undershooting by 1.2, not `notCar`) in one place, for selfdrived and for `0x500 OP_SATURATED` (`controlsd_ext.py`). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/stopping_tune.py` | C | `STOPPING_SPEED` and `STOPPING_DECEL_RATE`, keyed by fingerprint. | 0 | added in the merge |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/stop_gap.py` | SG | push19 (2026-11-11): `StopGap`, `stop_gap_applies()`, `landing_accel()`, `roll()`: the queue-stop governor - below 2.5 m/s behind a stopped, radar-tracked, camera-confirmed lead the plan raised by at most 0.30 m/s^2 toward a 5.2 m rest, the catch at 4.7 m, the 3 s hazard hold and the trips; never defers the stop (the v2b design's dormant hold deleted); one `stopgap end=` line per engagement, also one ending at rest or above 2.5 m/s (`end=standstill` / `end=fast`; the end reasons are listed in the module); the same gate as `e2e_stop.py` (DRIVES-17F-183-2026-11.md 3c). | - | new (push19) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/fixtures/elesys_radar_guard_frames.json.gz` | C | 2026-10-09: the guard test's logged frames (routes 10f, c8, c0, c9, 07, 06; radar points at 1/64 m/s and whether each frame is a new radar update, `modelV2` leads, `vEgo`). 104 KB, stored by column (whole-ms times, float32 values as their shortest text, radar points in DBC steps and only on new updates) under CI's 120 KB limit; the test's `load_windows()` decodes it to the logged values exactly. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/fixtures/elesys_long_range_frames.json.gz` | C | Round 8 (2026-10-20): the long-range rule's logged frames in the same format (143's stopped car at night, t=168-171; c8 t=1157.8-1158.3 and c9 t=1104.6-1105.0, a moving car followed with a stationary return near it; since the round 8 review 0e1 t=884.8-888.8, a moving car radard set aside on range with clutter short of it). 34.4 KB. | - | new (round 8) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/fixtures/e2e_stop_frames.json.gz` | C | push19: modelV2 frames (vEgo, desiredAcceleration, velocity.x, shouldStop, pitch) of the three rlog red-light stops and of 161 126.9, the crawl that kept rolling; since 2026-11-12 also 130 111.4-116.4 s, the give-way the 0.1 m/s plan rule no longer latches at. | - | new (push19) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_e2e_stop.py` | C | push19: the rule, the latch and its release, the grade band, the model's flag passed through, never raising, one log line per engagement that cannot change the output, the gate, and the replay of the logged approaches; the review's at-rest rule (13 tests); the 0.1 m/s plan rule: 161 147.6 the model's own stop, the 130 give-way not latching (14 tests). | - | new (push19) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_elesys_radar_guard.py` | C | 2026-10-09: the guard on logged frames, on and off; the gate and constants, the tolerance, the override, the hysteresis, the range-backed moving latch in radar updates, the hold, its stop below 0.8 m/s through the real MPC, the mark and its readers (`hasLead`, DEC), a non-finite `vEgo`; the night give-up pinned; round 8: the long-range rule (each limit, the run, the fallback condition, leadTwo and other cars, 143 taken, c8/c9 kept, c0's 5 filled-in frames) (34 tests; 26 before). leadbrake: the `hasLead` test reads the `longitudinalPlan` message, since the planner also publishes `customReserved13`. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lead_brake_assist.py` | LBA | The projection (samples, the raw decel and each gate, held/vision/stationary/oncoming/far leads left out, a track change or dropout restarting, the tau attack's two-sample confirmation, never prolonging an acceleration), the mode and gate, the log struct, and through the real planner and MPC: mode 1 bit for bit mode 0 while logging what mode 2 does, mode 2 braking sooner, the second solve reproducing the planner's own, a failure turning it off. After the review: the camera or a second sample, the falling-sample gate, a fall resting on one reading, 60 m, the logged glitches of routes fd, c8 and 12a, the tau release, radarState's time, the skip when another layer changes the MPC's candidate, mode 2 ending a re-entry ramp, the second MPC's tag, merged log lines and the engaged flag, the publish rule, the sunnylink setting. lead-0101: nothing acts unless the camera sees the same car slowing (ten cameras that do not), its match by range and place, it starts and stops with the camera, never less braking than without it on the same frame, without the camera the plan of mode 0, a touch of the gas after it acted, the default and the fallback; with the real settings store a value that cannot be read is shadow for the planner, its log and the app (46 tests). | - | new (leadbrake) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lead_brake_close_follow.py` | LBA | The merge guard with close follow, run since release13 (it skipped until `close_follow.py` was in the tree): behind a lead braking at -4 from 4.5 m/s (inside the safe limit; the planner started at that speed, the switch saying the mode under test; 8 m/s on the branch), close follow's MPC gets the projected lead, close follow has no authority on any frame the projection is active and the comparison is never skipped, and shadow is bit for bit with close follow in either mode (2 tests; run on a scratch merge of `closefollow` d34ccbb70). | - | new (leadbrake) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lead_brake_speed_hold.py` | LBA | The merge guard with the speed hold (`next-0104`), through the real planner: behind a car 50 m ahead that brakes at -4 while the hold is pulling up to the set speed, the lead brake's comparison gets the model's request with the hold's lift and is never skipped, the lift is 0 on every frame the projection is active (the hold is out at radard's aLeadK -0.8, the raw decel starts under -1.0), the hold does the same with the lead brake off, shadow and live, shadow is bit for bit off, and live brakes sooner (2 tests). | - | new (next-0104) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_radar_only_lead_elesys.py` | C | 2026-12: the MPC follows radarState's leads alone on this car. Through the real planner, four very different model predictions for the lead change nothing exactly (lead trajectory, obstacle, solution, `aTarget`, `shouldStop`, FCW) behind radar, camera-only, long-range stopped and held leads; they do move another car's plan, and this one's with the condition off; each of the plan's three MPCs gets no model (7 tests). Goes with `mpc_radar_only`. | - | new (2026-12) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_reentry_ramp.py` | C | Round 8: the re-entry ramp alone (window, rate, start, the exceptions, the speed gate, a new override, the engagement, non-finite inputs, the log line, the gate) and through the real planner and MPC (here only, every frame outside the window bit-identical); since the round 8 review the gas gate, the plan, trajectory and lead exceptions and `lead_decel()` (27 tests). | - | new (round 8) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_stop_gap.py` | SG | push19: each gate, trip, pause and the catch, the stop entry ending it (and no hold state in the module), one log line per engagement, never raising, and a closed-loop point mass; the review's 10: every constant pinned, the camera's probability, a range jump on the same track, a new id within and outside SWAP_TOL, the crash count and engaging starting the hazard hold, the queue moving off on speed alone, the profile cap, the except path, the line at rest and above V_ARM, and the catch test closing in on a continuous range (27 tests). | - | new (push19) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_close_follow.py` | CF | release13 (86 tests since round 3, which added 7 for what round 2's mutations showed no test pinned - the real deficit's vLead term, its filter and its restart per car, the pull-away counted per car, a held leadTwo, the lift reading close follow's own follow time, the mark's standstill rule, `rraw`'s window - and changed 10 for the new limits and texts, 13 failing on `65209b69e`; 79 tests since its verification's round 2, which added 15, each failing on `5a778e077`: the real gap (`real_weight`, 0.9 m short raises nothing and logs `realGap`), the pull-away (in `GapGuard`, the lift and the real planner), the fade-in over 3.6-7.2 km/h, the 1 m cap at the speed the queue is heading for, the follow time shortening at most 0.1 s per s, a radar track swap as a new car, the hand-back resetting the lift and the lift reading the look-ahead, no mark at a standstill, the settings' texts, and two closed-loop cases on the real planner - a gentle pull-away from a crawl and four stop-and-go waves - each at most 1 m of real gap; 64 before it; 57 before its review, which added: the 2 s look-ahead behind a lead speeding up, the 1 m cap on the gap deficit, the hand-back resetting the authority - in `GapGuard` and through the real planner, a queue pulling away and a lead easing off past the hand-back - the mark only while close follow raises the plan, `raised` / `gapCloser` and the summary's `up`, and `TestAcceleratingQueue`, the review's case closed loop on the real planner with a plain plant: out when the lead brakes, at most 1 m of gap given up against the planner without close follow): the safe limit (the schedule, its hand-backs at 17.2 / 19.0 / 21.6 km/h, read at the lead's speed, the jerk factor, the lift's window and its zero from the hand-back), the three new trips (a hard-braking lead and its 3 s hold, the downhill on the filtered pitch - a brake's nose dive is not one - and a time to collision under 3 s) through the real planner, the switch (default on, re-read every 3 s and at an engage: off at once, on from nothing; unreadable = shadow), tightening and the log, and plannerd sending `driverAssistance` before close follow's deferred work. push13: the schedule and fade, every gap and lift trip on its own frame, the speed window, never past the MPC or cruise (and a 20,000-frame random property), and through the real planner: mode 1 bit-identical to mode 0 on every frame while its log says it would act, mode 2 taking close follow's candidates and the plan's own MPC on the frame a lead brakes, nothing built elsewhere, the summary line, and an exception inside close follow (its MPC, its lift, its deferred step) leaving push12's plan on every frame. After the review: the lift's 3 s lockout after a hard trip, the live ramp blended by the gap's authority, an FCW or close-MPC crash flag holding the gap and the lift out 5 s, shadow solving only after `longitudinalPlan` is sent (and logging what it would inline), its solve and step times; big outputs compared frame by frame so a failure reports in seconds. push14's review: `TestFourDashBars.test_the_master_switched_on_at_a_remembered_1_bar` (live on the plan the 1-bar mode comes on, and never on the mode alone with the switch off) and the settings test's details texts. | - | new (push13) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_nudge.py` | C (+B) | `NUDGE_FIRM` rules; a stale torque confirms nothing; `driver_torque_stale` comes after the road edges (9 tests). | 0 | new→moved |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_nudge_refused.py` | HUD | `DesireHelper.nudge_refused` (18 tests): once per nudge into a road edge or blind spot, held while the nudge lasts (route 120's 50 ms dip), re-armed after a release, at most once in 2 s (`NUDGE_REFUSED_GAP_FRAMES`; route d8's wobble, a pulsing hand), a push the board fell silent under still one push, never for an allowed change, without a block or from a stale torque, NUDGE_FIRM's hold, a new blinker, other cars. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_speed_floor.py` | C | push13: the lane-change floor (16 tests): the table is exactly `HONDA_ELESYS` at 52/51 km/h; other cars keep 20 mph with no hysteresis; below, at and above 52 km/h; a blinker held up through the floor arms nothing; the 51-52 km/h band (a waiting change kept, nothing started in it, a nudge there not a refused one, no chatter); dropped under 51; a running change finishes; 300 random drives 19.8 km/h faster give this car the states another car has at upstream's minimum; the auto lane change; an engagement with the blinker on; both modelds pass the fingerprint. | - | new (push13) |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_latcontrol_gateway_hold.py` | B | The hold through the torque-controller extension with Lateral Jerk on (4 tests). | 0 | added in the merge |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_latcontrol_reported_torque.py` | B | The zero torque the Honda `CarController` reports while the board is not actuating keeps `_check_saturation` from firing (closed loop through the real `CarController`, both torque controllers), and a real saturation still alerts while actuating; since 2026-10-12 also under the board's blinker ceiling, through `steerSaturated` to `0x500 OP_SATURATED` (11 tests). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_steer_saturated.py` | B | 2026-10-12: `steer_saturated.py` against a verbatim copy of upstream's selfdrived block (each condition, the 2 s window, a 20 000-frame fuzz), selfdrived calling it, and `controlsd_ext` filling `steerSaturated` rather than the raw timer (9 tests). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/pandad/eps_lkas_appslot.bin` | A | Board app-slot image: 49,960 bytes, marker `APL1`, origin `0x08004000`, commit `7fd409a3` (board `engage-at-once`, 2026-11-01, on `883a3cd1`: the hand-back armed only while the board steers or engages, a fresh engagement ramped in over 0.4 s; SHA-256 `b8b5b243…`). Before it 49,740 bytes, commit `883a3cd1` (board `push9`: `b5f08583` - no lane-change cap, driver fade only against the driver - plus the no-hand ceiling alarm inside the quiet period, counted only against an alarm that started with the run, and stock-until-comma after a knock; `d995bc95` was the last image driven on 10f-121, `c8221c29` on 12d/130, `b5f08583` on 134-137 and 139), SHA-256 `0753b9f6…`, flags `0x04` (INCAR_TEST). | 0 | new→moved |
| A | `openpilot/sunnypilot/selfdrive/pandad/blr_appslot.bin` | BLR | The BLR-v1 lamp board's app-slot image. Since push18 (2026-11-01) live `e8854f9e`, frame layout 2: 23,384 bytes, SHA-256 `8f0eb24f…`, flags `0x30`, from `blr-v1` `e8854f9`; its first CAN update from the comma is the first run of the BLR's CAN bootloader on hardware. Before it (push11, 2026-10-21): 23,832 bytes, marker `BLR1`, origin `0x08004000`, commit `42524898`, flags `0x30` (VARIANT 3 live, clean), the `BLRT` length/CRC-32 trailer, SHA-256 `a344e72b…`. Live drives the lamp output (PB10, U4, the brake-lamp relay's coil) from openpilot's `0x1FA` `BRAKE_LIGHTS`; the code is the firmware review round 2's (`6f9e2ec`), the hash moved for one OpenOCD line. Bundled by the firmware's `blr/tools/bundle_blr_appslot.py live` from EPS-LKAS `blr-v1` `d4b974b`; never re-bundled with the EPS image, nor the EPS image with it. Board #1 has run it since its SWD install on 2026-10-21, so there its button reads `up to date`; the first CAN update from the comma, with a later bundle, is the first run of the BLR's CAN bootloader on hardware (GATEWAY-UPDATE 13). | - | new (push11) |
| A | `openpilot/sunnypilot/selfdrive/pandad/eps_lkas_flasher.py` | A | Portable bootloader protocol, `PandaTransport` (ELM327), `BenchTransport`, and the steering/vibration trace. push9: the gate before any frame (`PandaTransport.ignition()`, `moving()`, the median `0x17C` rpm against `ENGINE_OFF_MAX_RPM` = 400), `HOLD_BEFORE_DATA_S` 8 -> 5 s, `run_flash(phase=, should_cancel=)` with Cancel before the knock and in the countdown (ABORT), `0x70B` in the trace (`decode_grant()`, `st`/`eer`/`cam`), `CENSUS_OWN` = `0x700`-`0x70F` + `0x711`. push9 re-review: the countdown stops (ABORT) on the panda's ignition reading off and on `0x17C`, seen at the gate, gone for `ENGINE_LOST_S` (1 s); the bench, with none from the start, goes on. BLR (branch `blr`): a `Target` per board (`EPS`, `BLR`, `TARGETS`) and `target=` on `Flasher`, `run_flash`, `check_app_slot_image`, `image_identity`, `load_bundled_image`, `describe_hello` (EPS by default, its wire frozen); the BLR's IDs `0x628`-`0x62A`, `BLRBOOT`, board class 2, marker `BLR1` (shadow/live, clean, the bootloader's vector rules, the `BLRT` length/CRC-32 trailer: `blr_trailer_problem()`), 400 DATA frames/s, retries on NAK 1/3/6 only, HELLO's `eccFixed`, the post-install VARIANT check, `_summarise_blr()`, `--target` (GATEWAY-UPDATE 13.2); since the review the BLR's FINISH asked again after 4 s of silence, INFO's slot compared, a resident bootloader's ENTER ACK to the knock taken as the session (`finish_retry_s`, `check_slot`, `knock_enters`; off for the EPS); since the push11 review a knock no HELLO answers is sent once more on the BLR, the gate read first (`knock_again`; off for the EPS). | 0 | new→moved |
| A | `openpilot/sunnypilot/selfdrive/pandad/eps_lkas_hook.py` | A | pandad glue: `flash_if_requested()`, `watch_for_request()`. push9: `EpsLkasFlashPhase` / `EpsLkasFlashCancel` (read, then cleared), `_finish()`, `cancelled`. BLR-v1 (branch `blr`): per-board params (`KEYS`), `target=`, `flash_if_requested()` returns whether it ran a session, the watcher watches both (GATEWAY-UPDATE 13.3). | 0 | new→moved |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/eps_latch_alert.py` | B | `EpsLatchAlert`: the "restart the car" alert for an EPS latched until key-off. Debounced on fresh `0x70B` frames only (1 s to confirm, 3 s of fresh "not latched" to clear, stale frames count for neither); the announcement once per latch, held until a WARNING can be shown; then a silent reminder every 5 minutes. Since 2026-10-03 (C) also `reset()`, which selfdrived calls when the VSA's own fault clears: the EPS follows the VSA, so a latch the board reported during the VSA fault has to be confirmed again from fresh frames. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/brake_lamp_alert.py` | BLR | 2026-10-31, `FORK(BRAKE-LAMP-RELAY)`: `BrakeLampAlert(CP, params)`, the brake-lamp board's warnings ([BRAKE-LAMP-RELAY.md](BRAKE-LAMP-RELAY.md) "Onroad alerts"), HONDA_ELESYS with openpilot longitudinal only: offline (2 s without a 0x620 once heard; 10 s from the start when `BlrBoardVersion` is set, `BlrBoardSeenAt` is under 14 days old and the board is not heard), latched (1 s), not lighting (1 s of a request with no output, the output on with `D_LAMP_DARK`, `D_COIL_OPEN` at idle, or no valid 0x1FA for 150 ms; a frame where openpilot is not braking cannot tell, so a fault seen only while braking is one episode), stuck on (5 s of lamps lit, no output, no pedal, no parking brake or CMBS, above 5 m/s). A stale 0x620 counts towards offline only; a clear after 3 s of evidence the other way; one announcement per confirm, the most important first, each after the last's 6 s; `Priority.LOWER`; a silent reminder every 5 minutes. | - | new (2026-10-31) |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/lane_block_alert.py` | HUD | `LaneBlockAlert` (2026-10-12): with `HudLaneBlock` on and on a comma 4 only (`IS_MICI`), `drop_block_alerts()` removes the `laneChangeBlocked` and `laneChangeRoadEdge` alerts before the AlertManager (no orange alert, no chime when a block appears; the events are still raised and logged), and `update()` raises `laneChangeNudgeRefused` on the rising edge of `modelDataV2SP.laneChangeNudgeRefused` in preLaneChange (at most once in 2 s: DesireHelper's `NUDGE_REFUSED_GAP_FRAMES`). Off, unreadable or another device: upstream. | 0 | new |
| M | `openpilot/sunnypilot/selfdrive/selfdrived/events.py` | B+C+SL+HUD | SL (2026-10-04): `speed_limit_pre_active_alert()`'s comma 4 text picks '+' or '-' with `compare_cluster_target(set_speed * KPH_TO_MS, ...)` - the confirm's own comparison - instead of upstream's `round(set_speed * MS_TO_KPH)` of a value already in km/h, which said "Press -" whenever "+" was needed; one import, one hunk, `FORK(SPEED-LIMIT)`; offer upstream. B+C: `EVENTS_SP` entries for the two events: `ET.WARNING` only. Announcement: "Steering Fault" / "Turn the car off and on to clear it", userPrompt, mid, `Priority.LOW` (below driver monitoring's MID stage 2, which a tie with a newer alert would hide), `AudibleAlert.prompt`, 6 s. Reminder: "Steering Off Until Restart", normal, small, `Priority.LOWEST`, silent, 4 s. Since 2026-10-03 (C) also `vsaFault` (IMMEDIATE_DISABLE "Stability Control (VSA) Fault", NO_ENTRY "VSA Fault: Brakes Degraded", a silent `Priority.LOWER` PERMANENT banner), `vsaStoredFault` (callbacks `vsa_stored_fault_no_entry_alert` and `vsa_stored_fault_permanent_alert`, "Clears Above 35 km/h" / 22 mph, or `vsaFault`'s two texts while `carStateSP.vsaFault` is set (`_vsa_fault_live`); NO_ENTRY and PERMANENT only) and `vsaFaultAnnounce` (PERMANENT, `Priority.LOW`, `AudibleAlert.prompt`, 3.5 s), and `VSA_CLEAR_SPEED_TEXT`, `VSA_LIVE_NO_ENTRY_TEXT`, `VSA_LIVE_BANNER_TEXT`. Since 2026-10-04 (C) `hondaElesysStockAcc`: PERMANENT only, "Stock ACC Mode" / "Car's cruise does gas and brake, openpilot steers", normal, mid, `Priority.LOW`, silent, 1 s. Since 2026-10-12 (HUD) `laneChangeNudgeRefused`: WARNING only, no text, `AlertSize.none`, `Priority.LOWER` (above `steerOverride`'s LOWEST, which restarts on every new steeringPressed and would cut the chime short; below every alert drawn on screen, whose place it never takes), `AudibleAlert.prompt`, 0.2 s - one chime for a nudge a block refused. Since 2026-10-19 (C, KTuner) `diagnosticToolStock` (PERMANENT "Diagnostic Tool Connected" / "openpilot paused, car is stock", `Priority.LOW`, silent; NO_ENTRY), `carBusOffStock` (PERMANENT "Car Bus Error" / "car is stock, openpilot off until restart", `Priority.LOWER`, silent; NO_ENTRY "Car Bus Error: Restart Car"), `carBusOffAnnounce` (the same words, `Priority.LOW`, `AudibleAlert.prompt`, 3.5 s) and `carBusOffDisengage` (IMMEDIATE_DISABLE "Car Bus Error: Car Is Stock" only); all static, none on the comma 4 compact list. 2026-10-31 (BLR): `brakeLampBoardOffline`, `brakeLampBoardLatched`, `brakeLampsNotLighting`, `brakeLampsStuckOn` (ET.WARNING only, userPrompt mid, `Priority.LOWER` - under steerSaturated's Take Control - `AudibleAlert.prompt`, 6 s) and `brakeLampBoardReminder` ("Brake Light Fault", small, `Priority.LOWEST`, silent, 4 s). limit-0101 (2027-01-01, SL): `speed_limit_pre_active_alert()` has no text (`AlertSize.none`) while the question's number is out of date (`askTarget` 0). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_speed_limit_pre_active_alert.py` | SL | The confirm text: routes 114/115's cases, imperial, a grid (8-145 km/h in 0.1 steps, metric and imperial limits) against `compare_cluster_target` and `VCruiseHelperSP.req_plus/req_minus`, the arrow's own formula (equal but for exact .5 ties), the unset-cluster fallback, the PCM text and the alert itself unchanged (7 tests; 5 fail on the code before). limit-0101: no text for a number that is out of date (8 tests). | - | new (2026-10-04) |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_eps_latch_alert.py` | B | The debounce, the stale-frame pattern of routes fc/fd, the deferral, the reminder, warnings only, the text against the mici alert renderer's sizing with the real fonts, the AlertManager path (including that driver monitoring's stage 2 keeps the screen) and selfdrived's wiring (19 tests). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_brake_lamp_alert.py` | BLR | 2026-10-31: every condition at and just under its threshold; a synthetic healthy drive (the board's min-on, the analog lag, the relay letting go, pedal presses with `D_LAMP_WITHOUT_US`, 30 s of brake hold at a stop) raising nothing; a fault seen only while braking over 60 brakes as one episode, cleared only by 3 s of lit braking; the idle coil-open; installed lately and on this car only; stale frames counting towards neither; the held, ordered and spaced announcements; the reminder; warnings only, `Priority.LOWER` under Take Control and driver monitoring, the texts on the comma 4, the AlertManager path and selfdrived's wiring (32 tests; 22 mutations of the module each fail one). Replayed over the four drives with the board (15e-161) it raises nothing; with a fault injected mid-drive, exactly that fault's alert, once. | - | new (2026-10-31) |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_lane_block_alert.py` | HUD | `LaneBlockAlert` through `create_alerts` and the AlertManager (16 tests): no block alert and no chime with the sign on, one chime per refused nudge with nothing drawn, none while a speed limit is asked about or was just set, LOWER never hides an alert at LOW or above and `steerOverride` does not cut it short, upstream with the sign off or on a comma 3X, the event's shape, and the wiring in selfdrived and both modeld. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_vsa_fault_alert.py` | C | The VSA fault alert: the helper's events and filter, the event classes (live adds nothing `accFaulted` does not; stored is NO_ENTRY and PERMANENT only), the texts (no "restart", the mici renderer's fit with the real fonts), selfdrived's state machine and MADS (stored refuses both, never disables), the AlertManager path and its sounds, the onset with `vsaFault` one frame late (`late_alerts()`), a live fault with CAN invalid, the EPS-latch alert across route 113's clear, selfdrived's and card's wiring, and the `CarStateSP` capnp/dataclass agreement and round trip (47 tests). | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/vsa_fault_alert.py` | C | `VsaFaultAlert`: a live VSA fault (`carStateSP.vsaFault` with upstream's `accFaulted`) keeps `accFaulted`'s disengagement and adds `vsaFault`, whose texts replace `accFaulted`'s; a held one (`vsaStoredFault`, or `vsaFault` without `accFaulted`) adds `carNotReady` to `events`, refusing openpilot and, deliberately, MADS until the VSA clears it; `adjust_alerts()` drops from both alert lists the upstream alerts these replace (and, while either is up, `steerUnavailable`'s banner and no-entry and the EPS-latch alerts) and adds `late_alerts()`, vsaFault's disengagement or no-entry alert when upstream's `accFaulted` one is already up because `vsaFault` arrived a frame late; `cleared` (one frame) makes selfdrived reset the EPS-latch alert; `vsaFaultAnnounce` once per fault. The MADS decision is in its docstring and `CAR-HONDA-ACCORD-9G-AU.md` 10.6. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/selfdrived/car_stock_alert.py` | C | 2026-10-19 (KTuner): `CarStockAlert`, armed on `HONDA_ELESYS` only: the expected `controlsMismatch` while the car is stock on purpose becomes `carNotReady` (nothing engaged - since 2026-10-20 a MADS paused while the car moves counts as engaged unless a diagnostic tool is the reason -, every panda in `noOutput`/`elm327`, a reason or a 0.5 s / 2 s edge, no other mismatch cause), the four SP events, `adjust_alerts()` with `late_alerts()` (the `vsa_fault_alert` pattern). `CAR-HONDA-ACCORD-9G-AU.md` 16.5. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/car/diag_tool_guard.py` | C | 2026-10-19 (KTuner): `DiagToolGuard`, pure Python: tester requests on src 0 only, 2 in 1 s while parked and idle to enter; 10 s of quiet heard on the car bus, parked, to leave - since 2026-10-20 30 s, then 60 s, for a tool back within 2 minutes of a release (the back-off). `CAR-HONDA-ACCORD-9G-AU.md` 16.3. | 0 | new |
| A | `openpilot/sunnypilot/selfdrive/car/tests/test_diag_tool_guard.py`, `test_card_diag_hook.py`, `test_diag_tool_guard_replay.py`, `tests/fixtures/ktuner/*.npz`; `openpilot/sunnypilot/selfdrive/pandad/tests/` (`__init__.py`, `test_car_bus_guard.py`, `test_stock_wiring.py`, `fixtures/ktuner/*.npz`); `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_car_stock_alert.py`; `openpilot/sunnypilot/tools/ktuner_fixtures.py` | C | 2026-10-19 (KTuner): the tests and the replay fixtures (each under 120 KB), and the dev-only script that builds the fixtures from the parquet exports (pyarrow). Since push15's CI (2026-10-27) `test_car_stock_alert.py` runs every scenario on copies of `EVENTS` and `EVENTS_SP` taken when it is imported (`pin_events()`), so what another test in the same worker left in the shared tables cannot reach it; `TestTablesArePinned` reproduces that CI failure on the table the worker had and shows the pin undoes it (38 tests). | 0 | new |
| M | `openpilot/sunnypilot/sunnylink/athena/sunnylinkd.py` | C+NSW+CF+LBA | `FORK(HONDA_ACCORD_9G_AU)` (2026-10-04): `OFFROAD_ONLY_PARAMS` = `HondaElesysStockAcc`, and since batch 3 fix round 1 the pump rule's key (`HondaElesysPumpC1b` since 2026-10-06; `HondaElesysBrakeLawV2` too until round 5); `saveParams()` skips them unless `IsOffroad` is set, so the device enforces what sunnylink's `offroad` macro only advises. `FORK(NSW-ZONES)` (round 5, 2026-10-09): `NswZonesStatus` and `NswZonesVersion` in `BLOCKED_PARAMS` (the device writes them); and `saveParams()` writes `ParamsVersion` as the INT it is - upstream wrote `str(current + 1)`, which raised `TypeError` inside a bare `except`, so the counter never moved on this device (fix round 1; an upstream bug, offer upstream). `FORK(CLOSE-FOLLOW)` (push14's review): `CloseFollowOneBar` in `BLOCKED_PARAMS` - only the distance button enters the four dash bars' 1-bar mode. `FORK(LEAD-BRAKE)` (`lead-0101`, 2027-01-01): `getParams()` answers `LeadBrakeAssistMode` with `lead_brake_mode.read_mode()`, what the planner makes of it; a value that cannot be read went out as the default, live. 2027-01-02 (C): `HondaElesysSoftLetGo` in `OFFROAD_ONLY_PARAMS`. Upstream file. | 0 | new |
| M | `openpilot/sunnypilot/sunnylink/athena/tests/test_sunnylinkd.py` | C | `test_saveParams_offroad_only` appended (2026-10-04); `test_saveParams_pump_rule_offroad_only` (batch 3 fix round 1; `..._pump_rule_and_brake_law_...` until round 5); `test_saveParams_bumps_params_version` (round 5 fix round 1, real Params); 2027-01-02 `HondaElesysSoftLetGo` in the pump rule's test. Upstream file. | 0 | new |
| M | `openpilot/sunnypilot/sunnylink/settings_ui.json` | C+B+HUD+BENDS+NSW-CAMERAS+LBA+CF | Compiled output of the YAML files below. | 0 | auto, then recompiled |
| M | `openpilot/sunnypilot/sunnylink/settings_ui_src/pages/cruise.yaml` | C+SL | `honda_dynamic_learning` read-only info section (C); the "Strict Map Speed Limits" toggle in the speed limit settings (SL); the OSM weekly update and "update now" toggles in the speed limit settings, and since round 5 (2026-10-09) the `nsw_speed_zones` section "NSW Speed Zones": the NSW mode (moved out of the speed limit settings), update now, weekly, and the info rows "Installed NSW data" (`NswZonesVersion`) and "Last NSW check" (`NswZonesStatus`) (NSW-ZONES, see NSW-SPEED-ZONES.md). limit-1227 (2026-12-27): "Flash the Dash for a New Limit" (`SpeedLimitDashFlash`) after it (SL). | 0 | moved |
| M | `openpilot/sunnypilot/sunnylink/settings_ui_src/pages/steering.yaml` | B | MADS Settings: "Turn Off Steering on a Fast Wheel" (`MadsEmergencySteerDisable`) with "Fast Wheel Threshold" (`MadsEmergencySteerRate`) under it. | 0 | new |
| M | `openpilot/sunnypilot/sunnylink/settings_ui_src/pages/vehicle.yaml` | C+BENDS+LBA+CF | `honda` section with three toggles: dynamic learning, the gas law (`HondaElesysGasLawV2`), and since 2026-10-04 "Stock ACC (testing)" (`HondaElesysStockAcc`, the `offroad` macro, never `longitudinal`); batch 3 (2026-10-05) the pump rule - "Quiet pump at stops" (`HondaElesysPumpC1b`) since 2026-10-06, "Quieter brake pump" (`HondaElesysPumpV6`) before - the same way. Batch 3's "Measured brake law (testing)" (`HondaElesysBrakeLawV2`) was removed in round 5 (2026-10-09). push13 (BENDS, `FORK(BENDS)`): "Ease Off for Bends" (`BendEaseMode`: Off / Shadow / Live), last in the section and not offroad-only (plannerd reads it every 3 s). leadbrake (2026-10-24, LBA, `FORK(LEAD-BRAKE)`): "Brake Sooner for a Hard-Braking Car" (`LeadBrakeAssistMode`, a multiple_button Off / Shadow / Live, the `offroad` macro), before Stock ACC. release13 (CF, `FORK(CLOSE-FOLLOW)`): "Close Follow" (`CloseFollow`, a toggle, not offroad-only: plannerd reads it every 3 s) just before it; its review corrected the text (at most 1 m closer than the personality's gap, about 1 m closer at a stop, the mark only while it is following closer); its verification's round 2 leads with what holds on every personality - never more than 1 m closer than your personality's gap, the gap the radar measures - and says it keeps the personality's gap stopping, standing and pulling away, and never shows the mark at a stop (the 'about 1 s behind at 15 km/h' was aggressive's only); round 3 leads with 'About 1 m closer than your personality's gap at most', names the one case of about 2 m (a car braking hard just after a stop and a launch) and says the mark goes within a few seconds once the traffic ahead pulls away. push14's review: Close Follow's details - another personality picked here or on the comma 4, or a restore, leaves the 1-bar mode and only the button enters it; the switch applies within a second. 2027-01-01 (C): "Hold the Set Speed" (`ElesysSpeedHold`, a toggle, not offroad-only: plannerd reads it every 3 s) after Close Follow. 2027-01-02 (C): "Softer end of firm stops (testing)" (`HondaElesysSoftLetGo`, offroad only) after the pump rule. | 0 | auto |
| M | `openpilot/sunnypilot/sunnylink/settings_ui_src/pages/visuals.yaml` | HUD+NSW-CAMERAS+CF | The `hud_comma4` section, "HUD" (visible for `device_type` mici only), a new section between `hud_elements` and `developer_ui`, with the eleven `Hud*` toggles, each standing alone: Small Take Control Prompts (`HudStoppedBanner`), Approaching Limit, Camera Alerts (`FORK(NSW-CAMERAS)`), the three Compact items, No Lane Change Sign (`HudLaneBlock`; until 2027-01-01 Lane Change Block Tile), Curve Speed, Close Follow Mark (`FORK(CLOSE-FOLLOW)`), Radar Dots and Car and Distance Bars (the last two off by default). 2026-12-27: Stop Timer, Planned Stop and Limit Change Style are gone, and the texts say what the black panel shows. | 0 | new |
| M | `openpilot/sunnypilot/sunnylink/statsd.py` | C | Reports `HondaDynamicTuningEnabled`, `HondaDynBrakeGain`, the three `HondaDynModeSec*` totals, `HondaElesysGasLawV2` and `HondaElesysStockAcc`; batch 3 adds the pump rule's key (`HondaElesysPumpC1b` since 2026-10-06; `HondaElesysBrakeLawV2` too until round 5); 2027-01-02 `HondaElesysSoftLetGo`. | 0 | auto |
| M | `openpilot/sunnypilot/sunnylink/utils.py` | CF | push14's review (`FORK(CLOSE-FOLLOW)`): `save_param_from_base64_encoded_string()` - behind sunnylink's saveParams and the backup restore - calls `distance_bars.personality_picked()` before it writes `LongitudinalPersonality` (a local import, for that key only): a change of the personality there leaves the four dash bars' 1-bar mode, as the comma 4's picker does. Upstream file. | 0 | new (push14) |
| M | `openpilot/sunnypilot/sunnylink/uploader.py` | UF | small-0101 (2027-01-01), sunnypilot pull request 2238 (open), `FORK(UPSTREAM-FIX)`: as in `openpilot/system/loggerd/uploader.py`. | 0 | new (2027-01-01) |
| A | `openpilot/sunnypilot/sunnylink/tests/test_upload_marker.py` | UF | small-0101: the pull request's test (1). | - | new (2027-01-01) |
| M | `openpilot/sunnypilot/sunnylink/tests/test_settings_changes.py` | SL | `TestMapDataControls` appended at the end of the file, marked FORK(NSW-ZONES): the OSM items in the speed limit settings, the NSW section with the mode and its order (round 5), the info rows read-only STRINGs in `BLOCKED_PARAMS` with the mode's visibility, and real `saveParams` round trips (the request written then read back off once cleared; a write to an info row ignored). Upstream file (sunnypilot SDUI #1780, #1830): **merge hazard**. | 0 | new |
| A | `openpilot/sunnypilot/tools/brake_route_check.py` | C | Batch 3: given route folders (parquet with pyarrow, else the rlogs, one process per segment), prints the pump study's proof-plan metrics (pump2 section 4: the rule replayed against the logged pump bit, both rules replayed on the same commands, standstill bursts per stop, steady-command gain, bleed, rise response, stops, creep, the brake learner, the VSA) and the brake law's acceptance metrics (learnaudit B4), pooled over the arm, with a verdict on every abort criterion; `--baseline` routes are the other arm. Replays the controller's own pump functions. Fix round 1: a hold runs from the stop for as long as it is held, so a roll inside it is MOVED; take-overs are counted from arrivals engaged 6 s out; the final approach is pump2's pitch-corrected one; the rule match allows a burst edge one frame off; each hold shows its delivered pressure; the learner verdict is on the per-drive change; the brake law is the route's `blaw=` tag, `--rule` only when the log cannot say. 2026-10-09: a held lead (`held_lead.py`) is no lead, in both loaders. 2026-10-06: three rules (v5, the retired C1 as `v6` from flag 16, C1b from flag 64), and C1b's acceptance checks (c1weak A_synth section 4: onset error and decel time against the baseline arm with a bootstrap interval, stop distance, last-3 s error and wheel-zero decel, take-overs per braking minute, pump time per engaged hour, late standstill re-pumps, BRAKE_ERROR). Read-only (CAR doc 9.4). | - | new (batch 3) |
| A | `openpilot/sunnypilot/tools/tests/test_brake_route_check.py` | C | Batch 3: bit positions against opendbc's CANPacker, the replayed rules are the controller's, the fallback C1 transcription equals it, a synthetic route written as a real rlog end to end (rule from CarParamsSP, replay match 1.0, a hold that holds passes, one whose XMISSION_SPEED moves and a brake error abort, the CLI and its JSON), parquet equal to rlog (with pyarrow), every verdict at its threshold, rlog/qlog choice; fix round 1: a roll inside a hold as the car reports it (XMISSION, vEgo and WHEELS_MOVING up, standstill clear) aborts on a route and on 1 s / 3 s frame tables, a release or a launch is not creep, a brake take-over is an arrival, the brake law from the tags, `--rule` never overrides the log, standstill bursts judged by the delivered level; 2026-10-06: C1b from flag 64 and C1 still read from flag 16, the C1b transcription equal to the controller's, C1b against C1 in a replay, C1b's acceptance checks each at its threshold, the clean-application metrics on a frame table; fix round 1 of 2026-10-06: the error against the planner's `aTarget` with c1weak's adjustment, verdicts only for C1b against v5, C1b's light-hold bursts inside its design, c1weak's numbers reproduced on routes 120/121 when they are on the machine; 2026-10-09: a held lead is no stopped car (28 tests). | - | new (batch 3) |
| A | `openpilot/sunnypilot/tools/shadow_learn_report.py` | C | Reads the `hondashadow` and `latsplit` lines out of one or more routes (parquet `logMessage` with pandas, else the rlogs; or a text dump) and prints what the shadow learners learned, per route and combined (2026-10-04). Since batch 3 never pools different builds (the line's commit, gas law, cap, pump rule, brake law, tuner on/off; untagged v=1 lines are their own group) and marks a launch measured without the cap DISCARDED. Round 8: `latsplit` v2 lines (`report_lat2()`, `combine_lat2()`, `lat_build_key()`), each cell's fit and controller sums, pooled only within one (commit, board, torqued's window), with `LATERAL NOT POOLED` otherwise; v1 lines pool apart as before. Read-only. | - | new (2026-10-04) |
| A | `openpilot/sunnypilot/tools/tests/test_shadow_learn_report.py` | C | A route folder without pandas reads the rlogs; real `hondashadow` lines parse and combine by their counts (brake cells, the brake gain, the launch sums with and without a lead); routes whose names end alike never overwrite each other; older lines still read; (batch 3) different builds never pool, tags parse as text and untagged lines group apart, a pre-cap launch is discarded; round 8: `latsplit` v2 lines parse and report each cell, pool by summed moments only within one (commit, board, window), v1 lines still read and pool apart (11 tests; 7 before). | - | new (2026-10-04) |
| M | `openpilot/sunnypilot/sunnylink/tools/compile_settings_ui.py` | C (Other) | Reads and writes UTF-8 with an LF newline, so compiling on Windows matches CI. | 0 | moved |
| A | `openpilot/sunnypilot/system/deleter_policy.py` | ST | push16: when the deleter makes room, and how. `deletion_need` (critical below upstream's floor at any time, routine parked below 20 %), `candidates` (upstream's order and locks; for routine only segments whose qlog and qcamera comma's uploader sent, the xattr read past `xattr_cache`, and of no route `UploadHold` holds - athenad's queue listed it in the last 30 minutes, `route_of`), `remove_dir` (the largest file first, 6 s apart while driving, none below 8 %), `ParkedSummary` ("deleter parked summary" 30 s into the next drive: the deletes, /data's writes and the top writers while parked) and the "deleter deleted" line (STORAGE 3, 4). | 0 | new (push16) |
| M | `openpilot/sunnypilot/system/params_migration.py` | LBA | lead-0101 (2027-01-01), `FORK(LEAD-BRAKE)`: `_migrate_lead_brake_live()` at the end of `run_migration()` (manager start, before the defaults are written): a stored `LeadBrakeAssistMode` 1 becomes 2 one time, marked by `LeadBrakeAssistModeMigrated`; the value first, then the marker (an older version deletes the marker, and 1 becomes 2 again). On every start a stored value that cannot be read, or is none of the three, becomes 1. | 0 | new (2027-01-01) |
| M | `openpilot/sunnypilot/system/tests/test_params_migration.py` | LBA | lead-0101: `TestLeadBrakeLiveMigration` appended (8 tests): 1 becomes 2, once; Off and a later Shadow stay; after an older version in between Shadow is live again and Off is off; a value that cannot be read becomes 1; nothing stored; a failure never stops the start. | 0 | new (2027-01-01) |
| A | `openpilot/sunnypilot/system/params_writer.py` | COMM | push12: `ParamsWriter` - `put`, `put_bool`, `remove`, `offroad_alert` return at once, one daemon thread applies them with the blocking calls, newest request per key wins, nothing stranded, flushed at exit by a multiprocessing finalizer (which, unlike atexit, also runs in manager's forked children), a write over 0.3 s logged as `params writer slow write` (COMM-ISSUE 3.1, 5). push15 (CF): `in_flight(key)` - pending or being written, false once the write has finished or failed - for the four dash bars' press (`distance_bars.py`). | 0 | new (push12) |
| A | `openpilot/sunnypilot/system/sensor_snapshot.py` | COMM | push16 (`FORK(COMM)`): `SensorWorker` (a section's sensor reads on a thread of its own, `hardwared slow sensor read`), `DeviceStateGuard` (fresh up to 1.5 s, the thermal status never falls on older temperatures - the thermal snapshot's own age, `Decision.stale_names` - nothing sent past 6 s; the stall report, at most one per worker per 10 s, with cores 4-6's kernel threads, and the episode lines), `thermal_reads` / `thermal_msg` (COMM-ISSUE 9.5). | - | new (push16) |
| A | `openpilot/sunnypilot/system/sched_diag.py` | COMM | push16 (`FORK(COMM)`): `StarvationSampler`, passive, procfs only, while driving: the per-CPU kernel threads' waits and a runnable one not run, busy per CPU (`/proc/stat`) and the exact run share (`run_pct`, `/proc/schedstat` where the kernel has it), the real-time processes' and hardwared's threads' waits (`sched starvation`, `kthread runnable, not run`, `sched baseline`, `sched drive summary`; COMM-ISSUE 9.6). | - | new (push16) |
| A | `openpilot/sunnypilot/system/tests/test_sensor_snapshot.py`, `test_sched_diag.py`, `test_cpu_layout.py` | COMM | push16: the guard and the worker (27), the sampler on real and 4.9-format samples and a fake /proc (26), the core layout and hardwared's mask (6). | - | new (push16) |
| A | `openpilot/sunnypilot/system/tests/test_os04c10_exposure.py` | UP | 2027-01-01: the limits, the register pair and the frame length read from the sensor's source: no pair of exposures, cut between the two bytes, makes a frame longer than the 2360 lines that fit between two sync pulses (1 test; it holds with #39809's frame length too, and fails with 2352). | - | new (2027-01-01) |
| A | `openpilot/sunnypilot/system/storage_diag.py` | COMM | push12: `StorageReporter` ("storage report", once at start and per onroad start) and `LoopTimer` ("hardwared slow loop section", rate-limited), at error level so the qlogs keep them (COMM-ISSUE 5). push16 (ST, `FORK(STORAGE)`): the report's `ufs` (`ufs_health`: the UFS health and string descriptors where the kernel has them, else the host's entries) and `cpu` (`cpu_state`: each cpufreq policy's cap and speed, the RT throttle), and `proc_write_bytes` / `WriteSampler` for the deleter's parked summary (STORAGE 4). | 0 | new (push12) |
| A | `openpilot/sunnypilot/system/tests/test_params_writer.py`, `test_storage_diag.py`, `test_comm_issue_guards.py` | COMM | push12: the writer (15: ordering, the lock waits, the slow-write line, the exit flush in a forked and a plain process; push15: 17, `in_flight()` from the request to the end of the write, through a newer request, a stall and a failed write), the diagnostics (5), and the source guard holding hardware_thread, selfdrived's loop and the DM policy to no blocking Params write, and selfdrived to its exit flush (5). push16 (ST): the diagnostics +7 (the UFS descriptor with and without one, `cpu_state`, the per-process write sampler). | 0 | new (push12) |
| A | `openpilot/sunnypilot/system/updated/download_progress.py` | UPD | `DownloadProgress` (writes `UpdaterDownloadProgress` with blocking puts, so a `clear()` straight after a write wins; one write per second within a phase, but a phase change and a phase's 100% at once; a failed write never fails the update), `git_fetch_with_progress()` (git's Receiving/Unpacking meter; returns and raises what `run()` did, minus the meter's redraws) and `download_label()` (the page's text). | 0 | new |
| A | `openpilot/sunnypilot/system/updated/tests/test_download_progress.py` | UPD | Throttle, labels, a fake and a real `git fetch --progress`, the AGNOS weighting and chunk reports through `agnos.py`, the wiring in `updated.py`, a round trip and a clear-straight-after-set through the built `Params`, and `Updater.fetch_update()` itself with git, AGNOS and finalize patched out (27 tests). | 0 | new |
| A | `openpilot/sunnypilot/system/updated/finalize_reuse.py` | UPD | push17 (`FORK(UPDATER)`): `finalized_id()` (FINALIZED's commit and branch if its consistent flag is set, read before `fetch_update()` clears it) and `reuse_finalized()` (keep it and set the flag again when it is what a fresh copy would be, else `finalize_update()`; never raises an Exception). STORAGE.md 7. | 0 | new (push17) |
| A | `openpilot/sunnypilot/system/updated/tests/test_finalize_reuse.py` | UPD | push17: the real `check_for_update()` / `fetch_update()` / `set_params()` against real git repos with a submodule - kept when nothing is new, copied on a new commit, branch switch (also back and forth at one commit), rollback, partial or broken or touched FINALIZED (an untracked file, also hidden by `status.showUntrackedFiles=no`, or an ignored build product at the top), a failed fetch, AGNOS; a scenario identical to the always-copy path; the decision with a fake git; the wiring in `updated.py` (36 tests). | 0 | new (push17) |
| M | `openpilot/system/camerad/sensors/os04c10.cc` | UP | 2027-01-01, the exposure half of commaai/openpilot#39809 (open): `exposure_time_max` 2296 instead of 2352 lines, so that a write of the two exposure registers cut in two by the frame's end never outlasts the frame. Its shorter frame (`os04c10_registers.h`, 2360 -> 2304 lines) is not taken. On the merge that brings #39809 take upstream's, both halves. | 0 | new (2027-01-01) |
| M | `openpilot/system/hardware/hardwared.py` | COMM | push12 (`FORK(COMM-ISSUE)`): `hardware_thread` builds a `ParamsWriter` and every write of its loop goes through it (TiciSupport and the other offroad alerts on change via `set_alert`, `set_offroad_alert_if_changed` drops a hidden alert's text and takes `writer=`, GithubRunnerSufficientVoltage and NetworkMetered on change plus once a minute, IsEngaged, Uptime*, LastOffroadStatusPacket, OnroadCycleRequested); `DoShutdown` stays blocking. A `LoopTimer` marks 17 sections and a `StorageReporter` runs per start (COMM-ISSUE 3.2, 5). Upstream file: two imports, `functools`, the block after `PowerMonitoring()`, one `mark()` per section, the end-of-loop calls and a flush after the loop - on a merge, keep upstream's lines and re-apply these. push16 (`FORK(COMM)`): `main()` sets `HARDWARED_CORES` (0-3) before any thread; `hardware_thread` reads the thermal zones and the power through two `SensorWorker`s and publishes their last sweeps under `DeviceStateGuard`'s rule, and runs the `StarvationSampler`; `disk_sample` split from `thermal` (COMM-ISSUE 9.5, 9.6). | 0 | new (push12) |
| A | `openpilot/system/hardware/tests/test_hardwared_comm_issue.py` | COMM | push12: the alert dedupe, and the real `hardware_thread` with the params lock held 4 s and a storage report that takes 3 s (max deviceState gap < 1.5 s, no blocking write from the loop, the report off the loop, the two flags only on change). | 0 | new (push12) |
| M | `openpilot/system/hardware/power_monitoring.py` | COMM | push16 (`FORK(COMM)`): `calculate(..., current_power=None)` - hardwared passes its power worker's reading; `None` reads the sensor, as upstream. Upstream file. | 0 | new (push16) |
| A | `openpilot/system/hardware/tests/test_hardwared_sensor_stall.py` | COMM | push16: the real `hardware_thread` with one read stuck in open(2) on a FIFO - 4.8 s thermal / power / parked power masked (statlog and the offroad power integration on the worker's readings), 10 s stops deviceState as before, the thermal status never falls on old temperatures (past the 6 s mask too, where the temperature alert stays up) and does fall through a power stall, the sampler and workers started, told of drives and stopped (8). | - | new (push16) |
| A | `openpilot/system/hardware/tests/comm_issue/fault_injection.py`, `fscount.c`, `RESULT.json` | COMM | push12: the bench proof (F1-F3, unpatched vs patched, the real hardwared, an LD_PRELOAD fsync/flock shim) and its recorded result; not collected by the test runner (COMM-ISSUE 6.1). | 0 | new (push12) |
| M | `openpilot/system/loggerd/deleter.py` | ST+UF | push16 (`FORK(STORAGE)`): `deleter_step(onroad=None)` and `deleter_thread` ask `deleter_policy.py` whether to delete (parked: up to 20 %; driving: only below `MIN_PERCENT` / `MIN_BYTES`), which directories (`candidates`, with the thread's `UploadHold` updated every pass) and how (`remove_dir`, paced while driving), log each delete and feed `ParkedSummary`; reads `IsOffroad` and `AthenadUploadQueue`. The external-drive branch, `get_preserved_segments` and the constants are upstream's. One import, `free_space()`, the two functions' marked lines. small-0101 (2027-01-01), sunnypilot pull request 2225 (open; also commaai/openpilot#39767), `FORK(UPSTREAM-FIX)`: `_segment_closed()`; the answer "no bookmark" is remembered only for a segment that is no longer recorded. On the merge that brings it take upstream's. | 0 | new (push16) |
| M | `openpilot/system/loggerd/xattr_cache.py` | UF | small-0101 (2027-01-01), sunnypilot pull request 2225 as it is: `getxattr_uncached()` and `getxattr(..., cache_if=)`. | 0 | new (2027-01-01) |
| M | `openpilot/system/loggerd/uploader.py` | UF | small-0101 (2027-01-01), sunnypilot pull request 2238 (open), `FORK(UPSTREAM-FIX)`: an empty or too large file that is gone before its mark is written is logged. It ended the uploader before (`last_exc` does not exist there), and openpilot says "Process Not Running" then. | 0 | new (2027-01-01) |
| M | `openpilot/system/loggerd/tests/test_uploader.py` | UF | small-0101: the pull request's `test_upload_marker_failure`. | 0 | new (2027-01-01) |
| M | `openpilot/system/loggerd/tests/test_deleter.py` | UF | push16 (`FORK(UPSTREAM-FIX)`): the fake `statvfs` is patched per test and put back. Upstream assigned `deleter.os.statvfs` (`os.statvfs` itself) and never restored it, so every later test in the worker got the fake (`test_storage_diag`'s report then raised). Offer upstream. small-0101: the two tests of sunnypilot pull request 2225. | 0 | new (push16) |
| A | `openpilot/system/loggerd/tests/test_deleter_policy.py` | ST | push16: 49 tests - the thresholds and pacing, uploaded-only parked deletes (comma's xattr only, past the cache), athenad's queue and the route held 30 minutes after it (`UploadHold`), upstream's order and locks, bookmarks and boot / crash left to the floor, `remove_dir`, the real `deleter_thread` through a parking, drives above and below the floor, an emergency, the drive starting mid-way, waiting for the uploader, all locked; `ParkedSummary` (STORAGE 6). small-0101: a bookmark made after a pass below the floor is kept once parked (50 tests). | 0 | new (push16) |
| M | `openpilot/system/updated/updated.py` | UPD | `self.progress = DownloadProgress(...)`; `fetch_update()` sets the phases "code", "checkout" and "os", fetches with `git_fetch_with_progress(["git", "fetch", "--progress", ...])` and still logs "git fetch success: …", passes `progress_cb` through `handle_agnos_update()`, and clears the param before "finalizing update..." and on every return to idle. push17: `finalized_before = finalized_id(FINALIZED, run)` before the fetch clears the flag, and `finalize_update()` only when `reuse_finalized(...)` cannot keep FINALIZED (STORAGE.md 7). | 0 | new |
| M | `openpilot/test_native.py` | C | 2026-10-20 (KTuner review fixes): two `FORK(HONDA_ACCORD_9G_AU)` entries in `NATIVE_TESTS`, `openpilot/selfdrive/pandad/tests/test_car_bus_guard` and `test_pandad_stock`; skipped like upstream's when not built, and `test_stock_wiring.py` fails if they are missing while upstream's `test_pandad_canprotocol` was built. | 0 | new |
| M | `openpilot/tools/joystick/joystickd.py` | C | Passes the car's stopping speed to `should_stop()`. | 0 | added in the merge |
| M | `openpilot/tools/longitudinal_maneuvers/maneuversd.py` | C | Parses `CarParams` and passes the car's stopping speed to `should_stop()`. | 0 | added in the merge |

### opendbc: 49 files and `FORK.md`

Five of them arrived after the 2026-09 sync, with the 2026-10 work: `elesys_gas.py` and `test_elesys_gas.py` (the gas law), `elesys_stop.py` and `test_elesys_stop.py` (the soft final stop), and `torque_data/override.toml` (the car's own torque prior). Three more on 2026-10-03: `vsa_fault.py`, `test_vsa_fault.py` and its fixture `fixtures/vsa_fault_frames.json.gz` (the VSA's own fault). Batch 2 (2026-10-04) adds `shadow_learn.py` and `test_shadow_learn.py` (the shadow learners) and carries fork changes in two upstream files for the first time, `opendbc/safety/sunnypilot/mads.h` and `opendbc/safety/tests/mads_common.py` (the MADS heartbeat race, area UF). Stock ACC mode (2026-10-04) adds `car/honda/tests/test_elesys_stock_acc.py` and carries fork changes in four more upstream files: `opendbc/sunnypilot/car/interfaces.py`, `opendbc/sunnypilot/car/honda/values_ext.py`, `opendbc/safety/tests/libsafety/safety.c` and `libsafety_py.py`. Batch 3 (2026-10-05) adds `car/honda/tests/test_elesys_pump_brake_flags.py` (the two flags), and `elesys_brake.py` and `test_elesys_brake.py` (brake law v2, both removed again in round 5, 2026-10-09). The radar speed fix (2026-10-09) adds `car/honda/tests/test_elesys_radar.py`.

| St | Path | Area | What the fork changes | Upstream commits | Last merge |
|---|---|---|---|---|---|
| A | `FORK.md` | — | Short fork index; section D (branch `blr`) the BLR-v1 board's telemetry. | 0 | clean |
| M | `opendbc/car/car_helpers.py` | C | `skip_fw_query` argument on `fingerprint()` and `get_car()`. | 0 | auto |
| M | `opendbc/car/honda/carcontroller.py` | B+C | B: brake-release ceiling (`BRAKE_RELEASE_FRAMES`, `brake_release_scale`), the reported torque (`linbus_gateway_actuating()`; `new_actuators.torque = 0.0` while the board is not actuating, 2026-10; since 2026-10-12 a comment on why the board's blinker ceiling is deliberately not reported), `serial_gateway` LDW bits, `SP_HUD_STATUS` send with `lat_ready` and `op_state`, `LKAS_HUD` not sent. C: `compute_gb_honda_elesys` (dispatched from `compute_gas_brake(accel, speed, CP)`), `brake_pump_hysteresis_elesys` and `ELESYS_PUMP_*`, since 2026-10-06 pump rule C1b (`brake_pump_c1b_elesys`, `ELESYS_PUMP_C1B_*`, `self.elesys_pump_c1b`, `self.pump_level`, `self.pump_trig`) picked by `HondaFlagsSP.ELESYS_PUMP_C1B`, which replaced batch 3's rule C1 (`brake_pump_c1_elesys`, flag 16, removed), dynamic-tuner hooks (`hill_accel`/`adjust_accel`, `brake_gain`, `wind_scale`, the 32-count brake release), the soft final stop's construction and call (`ElesysSoftStop`, `HONDA_ELESYS` with the tuner on only), the NaN-`vEgo` guard in the brake block, the `CRUISE_OVERRIDE` decision comment (kept at 1), `SCM_BUTTONS` re-sent on `CAN.camera` every 4th frame when `openpilotLongitudinalControl`, `pcm_accel` computed from `adjust_accel`, and a `FORK:` comment explaining why there is no PCM crossfade. Since 2026-10-04 (C) `elesys_stock_acc`: in stock ACC mode neither longitudinal branch runs (`elif self.CP.openpilotLongitudinalControl:`), so only `0x0E4` and `0x500` go out - no cancel/resume spam, no `0xE5` - and the stand-down carries an explicit `not self.elesys_stock_acc`. Batch 3's brake law v2 call sites (`brake_law_v2_enabled()`, `law_frame()`, `self.elesys_gas.window`) were removed in round 5 (2026-10-09): those hunks are upstream's lines again, and flag 32 selects nothing, as flag 16 does. 2027-01-02 (C): `ElesysSoftStop(let_go=...)` from flag 128. | 0 | CONFLICT |
| M | `opendbc/car/honda/carstate.py` | A+B+C | A/B: registers `GW_ACTIVE`, `GW_STEER_GRANT`, `EPS_LIN_RAW`, `GW_VERSION` and `GW_BUILD` liveness-exempt (`nan`), and calls `CarStateExt.update(ret, ret_sp, ...)`. C: `update_gear_elesys` / `SPORT_DWELL` (taken only when the gearbox frame has `GEAR`; the fuzz fix of 2026-10), ELESYS `stockAeb` (and `carFaultedNonCritical = True` when stock AEB fires with `ACC_HUD.ACC_ON == 0`), `LKAS_PROBLEM` read from bus 0 inside upstream's `if not (self.CP.flags & HondaFlags.BOSCH):`, `scm_buttons`, `econ_on`; since 2026-10-03 `VEHICLE_DYNAMICS` registered liveness-exempt with the gateway frames, for the VSA fault monitor, with its counter check off (`ignore_counter`; the checksum stays); since 2026-10-04 (`FORK(HONDA_ELESYS)`) `STEER_STATUS` 1 is not a fault on `HONDA_ELESYS` at a standstill in P (the key-on/key-off frames). Since 2026-10-04 (stock ACC mode) `accFaulted` from `BRAKE_ERROR` also with `HondaFlagsSP.ELESYS_STOCK_ACC`. BLR (branch `blr`): `BLR_STATUS`, `BLR_ANALOG`, `BLR_HEALTH`, `BLR_COUNTERS`, `BLR_COUNTERS2`, `BLR_VERSION` and `BLR_BUILD` registered liveness-exempt (`nan`), `HONDA_ELESYS` only. | 0 | CONFLICT |
| M | `opendbc/car/honda/fingerprints.py` | C | `FW_VERSIONS[HONDA_ACCORD_9G_AU]`: fwdRadar `36707-T2M-Q640`, srs `77959-T2A-B110`. | 0 | auto |
| M | `opendbc/car/honda/hondacan.py` | B+C | B: `create_steering_control(serial_gateway, ldw_left, ldw_right)`, `SP_HUD_PROTOCOL_VERSION`=3, `SP_OP_STATE_*`, `SP_HUD_MAX_TORQUE`=0, `create_sp_hud_status()` (since 2026-10-12 `OP_SATURATED` = `lateralControl.steerSaturated`). C: `create_brake_command(..., is_metric=True, elesys=False)` units bit, `create_scm_buttons_no_cruise()`. | 0 | CONFLICT |
| M | `opendbc/car/honda/interface.py` | C (+B) | Gearbox `0x188` → automatic. Long tuning: `longitudinalActuatorDelay` 0.6, `stopAccel` -0.8 (the stopping speed lives in sunnypilot's `stopping_tune.py`). `steerActuatorDelay` 0.18 (both lag fallbacks add 0.2, giving the measured 0.38), `steerAtStandstill` True, `latAccelOffset` seed -0.43 (2026-10), `ELESYS_SCM_STANDDOWN` safety parameter, `minEnableSpeed` 19 mph, and its exemption from the gas-interceptor -1 in `_get_params_sp()`. Round 8 (2026-10-20, `FORK(HONDA_ACCORD_9G_AU)`): `ELESYS_PID_ACCEL_MIN` (-3.2) and `elesys_pid_accel_min(CP, CP_SP, pitch=0.0)`, the lower limit `get_pid_accel_limits()` returns in its gas-interceptor branch: -3.2 on `HONDA_ELESYS` outside stock ACC mode, upstream's `NIDEC_ACCEL_MIN` elsewhere; since the round 8 review `elesys_pid_floor_applies()` and the pitch, which controlsd passes: on a climb -3.2 - g*sin(pitch), never below -4.0, -4.0 without one (CAR doc 7.12). | 0 | CONFLICT |
| M | `opendbc/car/honda/radar_interface.py` | C | Elesys radar parser (`0x400`, `0x410`–`0x417`, `0x420`–`0x424` at 10 Hz), trigger `0x423`, `RADAR_STATE` ok in (104, 111, 125). | 0 | auto |
| A | `opendbc/car/honda/tests/test_elesys.py` | C (+B) | 130 unittest tests: gas/brake map, pump, gas curve, units bit, gear, AEB; since 2026-10 also the torque prior and offset seed, the reported torque (fake CS and `0x704` through the real `CarInterface`), the 2560 scale and the steering delay; since 2026-10-04 the key-off `STEER_STATUS` 1 (`TestElesysKeyOffSteerStatus`: real frames through the real `CarInterface`, a fault only parked); batch 3 (2026-10-05) the controller's choice of rule (`TestElesysPumpRuleSelection`, 3 since flag 16 runs v5); since 2026-10-06 pump rule C1b (`TestBrakePumpC1b`, 22, replacing C1's `TestBrakePumpC1`) and `TestElesysC1bWithTheSoftStop` (2: the hold, and the 0x1FA pump bit through the soft stop's crawl run); since 2026-10-12 the blinker ceiling NOT on the reported torque (`TestElesysBlinkerCeilingNotReported`, 2, and one more in `TestElesysReportedTorqueSeam`); push6 (2026-10-12) full brake without the aero credit (`TestElesysFullBrakeNoWindCredit`, 15, with the credit ramped out) and the `steeringPressed` debounce (`TestElesysSteeringPressedDebounce`, 9); round 8 the PID floor (`TestElesysPidAccelLimits`, 6 since the round 8 review: the floor following a climb, through the real CarController too) and the C1b tests with the soft stop's cap at 105 (136 tests with round 8); sla-flash the cluster's 'now' flash (`TestElesysNowFlash`, 7: the 4/2 `CRUISE_SPEED` pattern, solid on the take or a drop, 255 when not visible, imperial units, other Hondas byte-identical, every flashed frame allowed by the panda's tx hook) - 143 tests on push10. | 0 | clean |
| A | `opendbc/car/honda/tests/test_elesys_soft_let_go.py` | C | 2027-01-02: LET GO (CAR doc 7.8) from the setting to the frames: flag 128 its own, off / missing / unreadable byte-identical to no hook, never in stock ACC mode, without openpilot longitudinal or on another Honda; the real controller on a firm, a gentle and a hard stop (10 tests). | - | new (2027-01) |
| A | `opendbc/car/honda/tests/test_elesys_pump_brake_flags.py` | C | Batch 3 (2026-10-05): the pump and brake-law flags from `_initialize_honda()` (64 and 32 since 2026-10-06) - the contract values, both off byte-identical to no hook (missing, `"0"`, 0, `False`, `None`, `b"0"`), each setting only its own bit, the retired `HondaElesysPumpV6` and flag 16 never read or set, never in stock ACC mode or without openpilot longitudinal, never on another Honda (7 tests). | - | new |
| A | `opendbc/car/honda/tests/test_elesys_stock_acc.py` | C | Stock ACC mode: toggle-off CarParams/CarParamsSP and sends identical to no hook, the stock values (68), CarController over 1200 frames sends only `0x0E4` and `0x500`, `accFaulted`; since the merge with batch 2 (2026-10-05) `TestStockAccBesideBatch2`: with the dynamic tuner's toggle on, stock ACC mode builds no tuner and no shadow learners and still sends only `0x0E4` and `0x500` (17 tests). | - | new |
| A | `opendbc/car/honda/tests/test_elesys_radar.py` | C | 2026-10-09: the radar's `REL_SPEED` scale on logged frames of route 113 - the signal on all 13 track messages, a raw value, a stationary object through the real `RadarInterface` reading -vEgo with its `dRel` changing at `vRel`, a B-group track's range rate (4 tests; all four fail on the old 1/128 DBC). | - | new |
| M | `opendbc/car/honda/values.py` | C | `HondaSafetyFlags.ELESYS_SCM_STANDDOWN`=32, `HondaFlags.ELESYS`=8192 (1024 until 2026-12), `CAR.HONDA_ACCORD_9G_AU`, `HONDA_ELESYS` (a frozenset), `STEER_THRESHOLD` 600, `non_essential_ecus`. Since 2026-10-04 `HondaSafetyFlags.ELESYS_STOCK_ACC`=64. | 0 | CONFLICT |
| M | `opendbc/car/structs.py` | A+B+C | `CarControlSP.LateralControl`, `CarStateSP.driverTorqueStale`, `CarStateSP.LinbusGateway` (control fields and `fw*` fields; since 2026-10-06 `grantSeq`, since 2026-10-12 `blinkerCapped`, B), `CarControlSP.LateralControl.steerSaturated` (B, 2026-10-12); since 2026-10-03 `CarStateSP.vsaFault` and `vsaStoredFault` (C). BLR (branch `blr`): `CarStateSP.brakeLampRelay` / `BrakeLampRelay`, the capnp struct's twin. | 0 | auto |
| M | `opendbc/car/tests/routes.py` | C | `CarTestRoute("<device id>/00000019--dd0700eac9", HONDA_ACCORD_9G_AU)`. | 0 | auto |
| M | `opendbc/car/torque_data/override.toml` | C | `"HONDA_ACCORD_9G_AU" = [1.25, 1.25, 0.18]`, the car's own torqued prior, with a `FORK(HONDA_ACCORD_9G_AU)` comment (2026-10; 1.1 until 2026-10-03, learnable window 0.875-1.625 from the prior, which sunnypilot's `torque_floor.py` narrows to 1.10-1.625 since round 8). **Any change of the board's authority or full scale must change it.** | 0 | new |
| M | `opendbc/car/torque_data/substitute.toml` | C | A `FORK(HONDA_ACCORD_9G_AU)` comment where `HONDA_ACCORD_9G_AU = HONDA_ACCORD` was (removed 2026-10; it held torqued at its 1.18 floor). A merge must not bring the line back: `test_elesys.py` fails if it does. | 0 | clean |
| A | `opendbc/dbc/generator/honda/_gearbox_legacy.dbc` | C | `GEARBOX_AUTO` `0x188`, `GEARBOX_CVT`. | 0 | clean |
| A | `opendbc/dbc/generator/honda/_honda_elesys_base.dbc` | C | This car's modified copy of `_honda_common.dbc` (differences listed under [DBC generator includes](#dbc-generator-includes-and-can-ids)); since 2026-10-03 also the provisional `VSA_FAULT_*` signals on `VSA_STATUS` and `VEHICLE_DYNAMICS`. | 0 | clean |
| A | `opendbc/dbc/generator/honda/_lkas_hud_4byte.dbc` | C | 4-byte `LKAS_HUD` `0x33D`. | 0 | clean |
| M | `opendbc/dbc/generator/honda/_nidec_common.dbc` | C (**shared**) | `BRAKE_COMMAND` read-only signals `CMBS_BRAKE`, `CMBS_DISABLED` and `AEB_REQ_3`. They appear in every Nidec DBC. | 0 | clean |
| M | `opendbc/dbc/generator/honda/_nidec_scm_group_a.dbc` | C (**shared**) | `SCM_BUTTONS.CMBS_BUTTON` (read-only). | 0 | clean |
| A | `opendbc/dbc/generator/honda/_nidec_scm_group_a_elesys.dbc` | C | Copy of group A plus `FUEL_LEVEL`, `FUEL_SENDER`, `ODOMETER_KM`. | 0 | clean |
| A | `opendbc/dbc/generator/honda/_steering_control_e.dbc` | B+C | `0x0E4` 5-byte with `LDW_RIGHT`, `LDW_LEFT`, `SET_ME_X00_3` (B). `STEER_STATUS` `0x18F` with `STEER_CONTROL_ACTIVE` (C, read by B). | 0 | clean |
| A | `opendbc/dbc/generator/honda/_sunnypilot_blr.dbc` | BLR | The BLR-v1 board's `0x620`-`0x624`, `0x627` and `0x62F`, cut verbatim from the firmware's `blr/dbc/blr.dbc` (branch `blr`). | 0 | new (blr) |
| A | `opendbc/dbc/generator/honda/_sunnypilot_linbus_gw.dbc` | A+B | `0x500 SP_HUD_STATUS`, `0x700 EPS_LIN_RAW`, `0x704 GW_ACTIVE` (since 2026-10-12 with `INH_BLINKER`) and `0x70B GW_STEER_GRANT` (B). `0x707 GW_VERSION` and `0x70F GW_BUILD` (A). | 0 | clean |
| A | `opendbc/dbc/generator/honda/honda_accord_au_2015_can.dbc` | C | Generator top file: the 9 imports plus `ECON_STATUS` `0x221`; since 2026-10-03 also `VSA_1AA` (`0x1AA`) and `VSA_3D9` (`0x3D9`), provisional VSA-fault frames carstate does not read. BLR (branch `blr`): a tenth import, `_sunnypilot_blr.dbc`, after `_sunnypilot_linbus_gw.dbc`. | 0 | clean |
| A | `opendbc/dbc/honda_accord_2015au_radar.dbc` | C | Elesys radar DBC (hand-written, not generated). `REL_SPEED` is 1/64 m/s on all 13 track messages since 2026-10-09; it was 1/128, which halved every radar `vRel` (CAR doc 4.8). | 0 | clean |
| M | `opendbc/safety/modes/honda.h` | C (+B) | `ELESYS_SCM_STANDDOWN` (param 32): TX lists with `0x1A6` on bus 2 and `0x500` on bus 0 (B), and **without** `0x33D`; AEB bit 43; the `pcm_gas` 198 exception; blocking `0x1A6` bus 0→2; `honda_bosch_init()` resets `honda_elesys_scm_standdown = false`. Since 2026-10-04 `ELESYS_STOCK_ACC` (param 64): TX `0xE4`/`0x194` relay-checked and `0x500` only, plus the radar's `0x1FA`/`0x30C` on bus 0 as relay checks only (`HONDA_N_ELESYS_STOCK_ACC_RELAY_CHECK`, `disable_static_blocking`, refused by `honda_tx_hook()`), interceptor forced off, the forward hook blocks nothing; 32 and 64 together transmit nothing, keep that relay check and forward everything. | 0 | clean |
| M | `opendbc/safety/tests/common.py` | C (+B) | Scanned-range exceptions for `TestHondaElesys` and `0x1A6`, and `0x500` between the two `TestHondaElesys*` classes only. | 0 | auto |
| M | `opendbc/safety/tests/libsafety/libsafety_py.py` | C | Declares `get_honda_elesys_stock_acc()` (2026-10-04, stock ACC mode). | 0 | new |
| M | `opendbc/safety/tests/libsafety/safety.c` | C | `get_honda_elesys_stock_acc()`, the test getter for the stock ACC flag, which has no other observable effect after a Bosch init (2026-10-04). | 0 | new |
| M | `opendbc/safety/tests/test_honda.py` | C+UF | `TestHondaElesysScmStanddownSafety`, `TestHondaElesysStanddownGasInterceptorSafety`. Since 2026-10-04 `TestHondaElesysStockAccSafety` (param 68: TX list, forward-all, interceptor ignored, engagement, flag reset, the relay check on the radar's frames with `honda_elesys_wire()` open and closed) and `TestHondaElesysStockAccStanddownConflictSafety` (4\|32\|64: transmit nothing, forward everything, the same relay check). Since 2026-10-04 (UF, `FORK(UPSTREAM-FIX)`) `test_route_114_lkas_regrant_survives_the_next_heartbeat_tick` with route 114's 50 real `0x1A6` frames, since 2026-10-05 in the mixin `HondaElesysRoute114Regrant`, so it runs under the stand-down (36) and stock ACC mode (68). | 0 | clean |
| M | `opendbc/safety/sunnypilot/mads.h` | UF | `m_update_control_state()`: the lateral grant zeroes `heartbeat_engaged_mads_mismatches` (2026-10-04, `FORK(UPSTREAM-FIX)`), as upstream's `safety.h` does for the longitudinal count; a grant inside the tick interval after a heartbeat exit was revoked by the stale count (route 114, `controlsMismatchLateral`). Every MADS car; needs a panda flash. **Since the 2026-12 sync upstream's own reset (sunnypilot opendbc #562, on the lateral request) replaced this line**; the regrant tests stay. | 0 | new (2026-10-04) |
| M | `opendbc/safety/tests/mads_common.py` | UF | `test_heartbeat_engaged_mads_regrant_is_not_revoked_by_a_stale_count`, `..._still_exits_on_three_fresh_mismatches`, and `test_heartbeat_engaged_mads_exits_with_can_traffic_between_ticks` / `..._regrant_exits_with_can_traffic_between_ticks` (a second of CAN before each 1 Hz tick: a reset on every received frame would switch the exit off) (2026-10-04, `FORK(UPSTREAM-FIX)`), inherited by every MADS safety test class. | 0 | new (2026-10-04) |
| M | `opendbc/sunnypilot/car/car_list.json` | C | `"Honda Accord 2013-15"` → `HONDA_ACCORD_9G_AU`. | 0 | auto |
| M | `opendbc/sunnypilot/car/honda/carstate_ext.py` | A+B+C | A: `_update_linbus_firmware`. B: `_update_linbus_gateway` (since 2026-10-12 also `blinkerCapped`), `_update_linbus_grant` (since 2026-10-06 also `grantSeq`, one step per `0x70B` frame that arrived: `_linbus_grant_seq`), `_update_driver_torque_validity`, `_eps_lin_driver_torque_valid`. C: `fuelGauge`; since 2026-10-03 `_update_vsa_fault()` (never raises; reads `VSA_STATUS` and `VEHICLE_DYNAMICS`); since 2026-10-04 `self.pcm_pedal_gas` (0x17C `PEDAL_GAS` on Elesys, nan elsewhere; not a `CarState` field), the shadow launch learner's pedal confirmation. BLR (branch `blr`): `_update_blr(ret_sp, cp)` (never handed `ret`, never raises; status and analog valid while < 1 s old, identity latched on first sight), `BLR_FAULT_SIGNALS`, `BLR_LATCH_REASONS`. | 0 | auto |
| M | `opendbc/sunnypilot/car/honda/values_ext.py` | C | `HondaFlagsSP.ELESYS_STOCK_ACC` = 8 (2026-10-04); `ELESYS_PUMP_V6` = 16 and `ELESYS_BRAKE_LAW_V2` = 32 (batch 3, 2026-10-05); `ELESYS_PUMP_C1B` = 64 (2026-10-06), and 16 kept RESERVED (the retired rule C1: never set, its routes carry it); since round 5 (2026-10-09) 32 is RESERVED too (the retired brake law v2: never set, its routes carry it). `ELESYS_SOFT_LET_GO` = 128 (2027-01-02). | 0 | new |
| M | `opendbc/sunnypilot/car/interfaces.py` | C | `_initialize_honda()` (2026-10-04): the stock ACC mode's one writer, called last in `setup_interfaces()`. Batch 3 (2026-10-05): with openpilot longitudinal and not stock ACC mode it sets the pump-rule flag from its key (`_param_is_on()`; a missing key is off) - since 2026-10-06 `ELESYS_PUMP_C1B` (64) from `HondaElesysPumpC1b`, and `HondaElesysPumpV6` / flag 16 are no longer read or set; batch 3's `ELESYS_BRAKE_LAW_V2` from `HondaElesysBrakeLawV2` went with the law in round 5 (2026-10-09), so key and flag 32 are not read or set either. 2027-01-02: `ELESYS_SOFT_LET_GO` (128) from `HondaElesysSoftLetGo`, the same way. Upstream sunnypilot file. | 0 | new |
| A | `opendbc/sunnypilot/car/honda/vsa_fault.py` | C | `VsaFaultMonitor`: `carStateSP.vsaFault` (0x1A4 b2.2/b2.3, or 0x1EA b6.2 with `accFaulted` after the start-up window) and `vsaStoredFault` (0x1A4 b3.3/b4.0/b6.0 from the first frame, b3.6/b3.7 - which the bulb check lights - after a 5 s start-up window; 0.5 s set and clear debounce, False on a 0.5 s silence). The bits are provisional; the measured basis is in its docstring. | - | new (2026-10-03) |
| A | `opendbc/sunnypilot/car/honda/test_blr.py`, `opendbc/sunnypilot/car/honda/fixtures/blr_golden_frames.json` | BLR | The firmware's golden frames through the DBC and the decoder, the registration, staleness, the identity latch, a decoder that raises; E.7: `CarState` byte-identical with and without the board's frames (14 tests, branch `blr`). The fixture is the firmware's `golden_frames.json`, byte for byte. | - | new (blr) |
| A | `opendbc/sunnypilot/car/honda/test_vsa_fault.py`, `opendbc/sunnypilot/car/honda/fixtures/vsa_fault_frames.json.gz` | C | Real frames from routes 110, 112, 111, 113, 10f and comma route 69 through the real `CarInterface`, the DBC decode, the parser registration, other Hondas, never raising, 0x1EA's counter, a stored start with card 2.1 s late, 10f's bulb check stretched past the longest seen, the monitor's timing (33 tests). The fixture is 52 KB of real bus-0 frames. | - | new (2026-10-03) |
| A | `opendbc/sunnypilot/car/honda/dynamic_tuning.py` | C | `HondaDynamicTuner` (self-learning longitudinal: the brake gain and the pitch term; the pedal and aero learners were retired in 2026-10), the per-drive-mode data counter (`observe_pedal`), and `filtered_pitch()` for the soft final stop. Since 2026-10-04 builds the shadow learners (`self.shadow` from `_build_shadow()`, which imports `shadow_learn.py` itself under a try: Elesys Accord with the interceptor and the toggle on, else None), records copies of the frame's brake fraction and the brake gain it returns (`brake_gain()`) and pedal (`observe_pedal()`), and feeds them from `update_wind()`, the last tuner call of the 50 Hz block (`_shadow_update()`, never raises). Batch 3: a logging mode with the toggle off (the shadow learners, the pitch filter they read, `modemov` and a `tuner=0` hondadyn line; nothing applied or persisted), all moving time per drive mode (`mode_moving`, logging only), the build tags (`build`: the pump rule from CP_SP flag 64, the brake law - `v1` on every line since round 5 - and the commit), totals persisted at every disengage and at card's exit (`flush_at_exit()`, `_ParamWriter.write_now()`), and the 0x37C / S comments corrected. Batch 3's brake-gain hold under brake law v2 (`brake_law_v2`, `set_brake_law_v2()`) went with the law in round 5. | 0 | clean |
| A | `opendbc/sunnypilot/car/honda/shadow_learn.py` | C | SHADOW longitudinal learners (2026-10-04, owner decision 9, A_synth L1/L2b): the brake response table (speed band x command band, achieved - commanded accel), the coast deceleration per speed band, the launch ratio and the bounded multiplier it would apply (no-lead launches with the pedal confirmed on 0x17C; behind a lead logged apart); every sample only after a clean second (engaged PID, no driver pedal, no stock AEB); the live brake gain logged beside the table; logged as a `hondashadow` line once a minute and at each disengage; applied to nothing. Batch 3: `v=2` lines carry the build tags (`BUILD_KEYS`: commit, gas law, cap, pump rule - `pump=c1b` with flag 64 since 2026-10-06, `v6` on the routes that ran C1 -, brake law, tuner), the launch's clean second runs through the stop (sampled from first wheel motion), and `flush()` gives the last line at card's exit. | - | new (2026-10-04) |
| A | `opendbc/sunnypilot/car/honda/test_shadow_learn.py` | C | Byte-identical CAN through the real `CarController` with and without the shadow, a raising shadow switched off, one that cannot be built leaving the controller working, bands, bounds, every gate, nothing admitted until a clean second after any override or engagement, the 0x17C pedal confirmation, lead launches apart, the interceptor gate, the grade, the log cadence and `bgain`, garbage in; (batch 3) a launch from a held stop sampled from first motion, the tuner off with the shadow on changing no CAN against a tuner without logging mode, the tags against the flags and `GitCommit`, the manual moving-time counter, persisting at a disengage, the synchronous exit flush, `write_now()` never overtaken, the exit hook only on the device (31 tests). | - | new (2026-10-04) |
| A | `opendbc/sunnypilot/car/honda/elesys_gas.py` | C | This car's gas law: v1 (`elesys_gas_multiplier`, `ELESYS_GAS_BP`/`ELESYS_GAS_V`) and v2 (`ELESYS_FF_*`, `elesys_pedal_v2`, and since 2026-10-04 the launch cap below 6 m/s, `LAUNCH_CAP_*`, `elesys_launch_cap` - v2 only: v1 and the exception fallback to v1 stay uncapped), picked by `HondaElesysGasLawV2`; drive-mode slots, `MODE_K` and the crossfade (`ElesysGasLaw`). Batch 3: `elesys_pedal_v2_window()` and `ElesysGasLaw.window`, the pedal window brake law v2 moves (set only on its frames; None leaves v2 exactly as before). | - | new (2026-10) |
| A | `opendbc/sunnypilot/car/honda/brake_ceiling.py`, `opendbc/car/honda/tests/test_elesys_brake320.py` | C | brake320 (owner decision 2026-10-24): the brake ceiling is 320 counts on this car. Panda (`honda.h`, param bit 128 with the stand-down, `HondaSafetyFlags.ELESYS_BRAKE_320`) and the CarController (`panda_max_brake()`, the same rule) together; the 2.6 m/s^2 per 256 scale unchanged, the fraction and count clips earned by a request beyond -2.45; the VSA fallback to 255 for the drive; `customReserved14` (card, `brake320_log.py`); PID floor -3.25. Param 164 (36 before). After its review (2026-10-24): only the pid state earns (a standstill hold stays at 255 or less), the brake learner sees at most push12's 0.99, a fallback mid-brake walks down 32 counts a send, and above 255 openpilot's 0x1FA carries the radar's FCW/CHIME. CAR doc 7.13. | - | new (2026-10-24) |
| A | `opendbc/sunnypilot/car/honda/elesys_stop.py` | C | The soft final stop: a brake ceiling while still rolling in the stopping state (`soft_stop_ceiling`, `SOFT_STOP_*`), wrapped for `CarController` by `ElesysSoftStop` (the `hondastop` log line, never raises). The cap (`SOFT_STOP_ROLL_CB`) is 105 counts since round 8 (2026-10-20), 125 before; it must stay above 100, the pumps' crawl threshold (CAR doc 7.8). push19 (round 10, 2026-11-11, red-light Fix A): the firm-up - while the wheels turn and the command has sat at the ceiling for 0.3 s, a car slowing less than 0.5 m/s^2 raises the ceiling 150 counts/s per m/s^2 short (at most 75/s), only up, never past the command, frozen at wheel-zero - and MAX_ROLL by entry speed (1.9 s up to 0.6 m/s, +2.5 s per m/s above it); the rise line also shows `firm=` and `v=` (RED-LIGHT-STOPS-2026-11.md 4). 2027-01-02: LET GO, a trial behind `HondaElesysSoftLetGo`, off by default: a firm stop's ceiling comes down once to the cap while the wheels turn (CAR doc 7.8). | - | new (2026-10) |
| M | `opendbc/sunnypilot/car/honda/gas_interceptor.py` | C | Imports `HONDA_ELESYS` and `elesys_gas` (re-exporting the v1 names); on `HONDA_ELESYS` builds `ElesysGasLaw` and calls it instead of upstream's line; the `tuner` hook `observe_pedal`. Every other car runs upstream's line. All hunks `FORK(HONDA_ELESYS)`/`FORK:`. | 0 | clean |
| A | `opendbc/sunnypilot/car/honda/test_dynamic_tuning.py` | C | Script-style tests of the tuner. | 0 | clean |
| A | `opendbc/sunnypilot/car/honda/test_elesys_gas.py` | C | The gas law, its shape conditions, the crossfade, the slots and the param; since 2026-10-04 the launch cap (`TestLaunchCap`, route 115's launch) (38 tests). | - | new (2026-10) |
| A | `opendbc/sunnypilot/car/honda/test_elesys_stop.py` | C | The soft final stop: every timer, the grade term, the gate, the bound from entry, the entry-speed bound, random-input invariants, never raising; round 8 the cap at 105 and inside the crawl run for every command (29 tests); push19 the firm-up and MAX_ROLL by entry speed (35 tests), and its review's firm-up constants and rate, the firm-up stopping under the command, the rise line's `firm=`/`v=` (38 tests); 2027-01-02 LET GO (47 tests). | - | new (2026-10) |
| A | `opendbc/sunnypilot/car/honda/test_dynamic_tuning_integration.py` | C+B | Script-style checks through `CarController`, with a `TestCase` wrapper. Sections [7], [8] and [10]–[15] are B (since 2026-10-06 the `0x70B` checks include `grantSeq`; since 2026-10-12 [7] checks `OP_SATURATED` follows `steerSaturated`, not `saturated`, and [8] decodes `INH_BLINKER`); [16], [17], [17b], [18] and [19] (2026-10) are the gas law, the never-raise checks, the NaN-`vEgo` brake block, `CRUISE_OVERRIDE` with brake 0 after a disengage or a pedal, and the soft final stop. | 0 | clean, then edited for the new signatures |

**2026-09 merge summary.**

* **sunnypilot:**
  * 8 content conflicts: `controlsd.py`, `desire_helper.py`, `longcontrol.py`, `pandad.py`, `selfdrived.py`, mici
    `settings.py`, `mads.py` (the fork's `2cfcd3c6a` against upstream's `79b79edd2`), `modeld_v2/modeld.py`.
  * 1 modify/delete: `selfdrive/modeld/modeld.py`.
  * 1 submodule conflict: `opendbc_repo`.
  * 13 file-location conflicts: every file the fork had added outside `docs/` and the two root `.md` files.
  * 3 file/directory conflicts: the old `openpilot/common`, `openpilot/selfdrive` and `openpilot/sunnypilot` symlinks
    against upstream's real directories.
  * Everything else merged or moved cleanly.
* **opendbc:** 5 content conflicts, all in `opendbc/car/honda/`: `carcontroller.py`, `carstate.py`, `hondacan.py`,
  `interface.py`, `values.py`.

---

## Collision checks

Checked on 2026-09-27 in the merged trees. They cover what a merge can break without a textual conflict. Repeat them
after every merge.

### `openpilot/cereal/custom.capnp`

| struct | fork adds | upstream's highest ordinal at `a5f44653d` | collision |
|---|---|---|---|
| `CarControlSP` | `lateralControl @5 :LateralControl`. Nested `LateralControl { integrator @0 :Float32; saturated @1 :Bool; integratorFrozen @2 :Bool; steerSaturated @3 :Bool }` (`@3` 2026-10-12). `speedLimitNowFlash @6 :Float32` (SL, sla-flash 2026-10-19; flat, so `convert_carControlSP`'s splat carries it) | `@4` (`intelligentCruiseButtonManagement`) | **none** |
| `CarStateSP` | `linbusGateway @1 :LinbusGateway`, `driverTorqueStale @2 :Bool`; since 2026-10-03 `vsaFault @3 :Bool`, `vsaStoredFault @4 :Bool` (C); since 2026-10-19 `speedLimitNow @5 :SpeedLimitNow` (SL, sla-flash; nested `SpeedLimitNow { consumedSeq @0 :UInt32; consumedLimit @1 :UInt16; consumedPlus @2 :Bool }`, zeros from the car layer, written by card on the builder); since push11 (2026-10-21) `brakeLampRelay @6 :BrakeLampRelay` (BLR, fork-only struct, `@0`-`@22`, diagnostics only) | `@0` (`speedLimit`) | **none** with upstream. Branch `blr` (3fc431b05) was written for `@5` too, both right after `vsaStoredFault @4`; ordinals must run without gaps, so whichever landed second took `@6`. sla-flash landed first (push10), so push11 gave `brakeLampRelay` `@6` (its opendbc `structs.py` twin merges by name, no renumber there; `test_blr_board.py` pins `@6`). No route was ever recorded with `brakeLampRelay` at `@5`: `blr` was never installed. `ktuner` adds no `CarStateSP` field. |
| `CarStateSP.LinbusGateway` (fork-only) | `engaged @0`, `dryRun @1`, `valid @2`, `actuating @3`, `present @4`, `grantValid @5`, `grantState @6 :UInt8`, `grantReason @7 :UInt8`, `granted @8`, `authority @9 :UInt8`, `epsAck @10`, `epsLatched @11`, `epsErrorState @12 :UInt8`, `epsFresh @13`, `camLkasOn @14`, `applied @15 :Int16`, `motorTorque @16 :Int16`, `retryIn @17 :UInt8`, `latchedUntilKeyOff @18` (all B). `fwValid @19`, `fwGitHash @20 :UInt32`, `fwDirty @21`, `fwAppSlot @22`, `fwBootloader @23`, `fwReadOnly @24`, `boardUid @25 :UInt32`, `fwBuildValid @26` (all A). `grantSeq @27 :UInt32` (B, 2026-10-06). `blinkerCapped @28` (B, 2026-10-12). | n/a | none |
| `LongitudinalPlanSP.SpeedLimit.Assist` (2026-10-19, SL, sla-flash) | `nowKey @5 :Int8`, `nowLimit @6 :UInt16`, `nowTarget @7 :UInt16`, `armedLimit @8 :UInt16`, `armedTarget @9 :UInt16`, `armedSpeed @10 :Float32`, `armSeq @11 :UInt16`, `armEnd @12 :UInt8`; limit-1227 (2026-12-27): `askKey @13 :Int8`, `askTarget @14 :UInt16`, `flashSpeed @15 :Float32`, `flashQuiet @16 :UInt8`. No new field in limit-0101 (2027-01-01): `askKey` with `askTarget` 0 says that the question's number is out of date | `@4` (`aTarget`) | **none** today. Upstream's next field takes `@5`: give it the ordinal and move these up. |
| `OnroadEventSP.EventName` (2026-10-01) | `lkasGatewayEpsLatched @26`, `lkasGatewayEpsLatchedReminder @27` (B) | `@25` (`bigModelReady`) | **none** today. Upstream's next event takes `@26`: give it the ordinal and move these two up. An event is only an enum value, so a renumber costs nothing but the meaning of `onroadEventsSP` in older routes. Since 2026-10-03 also `vsaFault @28`, `vsaStoredFault @29`, `vsaFaultAnnounce @30` (C); the same rule applies to them. Since 2026-10-04 also `hondaElesysStockAcc @31` (C), same rule. Since 2026-10-12 also `laneChangeNudgeRefused @32` (HUD), same rule. Since 2026-10-19 also `diagnosticToolStock @33`, `carBusOffStock @34`, `carBusOffAnnounce @35`, `carBusOffDisengage @36` (C, KTuner), same rule; `blr` added no ordinal, so `@33`-`@36` were free on both branches. Since 2026-10-31 also `brakeLampBoardOffline @37` .. `brakeLampBoardReminder @41` (BLR), same rule. |
| `CustomReserved11` (push13, BENDS) | `mode @0 :UInt8`, `active @1`, `vTarget @2 :Float32`, `predLatAccel @3`, `vBend @4`, `distance @5`, `aTarget @6`, `limiting @7 :Bool`, `reason @8 :UInt8`, `vStart @9 :Float32`, `vGoal @10 :Float32` (since the review); published as `customReserved11` (`Event @137`) | empty upstream | **none**: a reserved slot. If upstream ever names it, move these fields to the next free reserved struct |
| `CustomReserved12` (push13, NSW-CAMERAS) | `state @0 :UInt8`, `kind @1 :UInt8`, `distance @2 :Float32`, `osmId @3 :Int64`, `directionKnown @4 :Bool`, `deadReckoning @5 :Bool`, `cameras @6 :UInt32`, `osmDate @7 :Text`, `reason @8 :Text`; published as `customReserved12` (`Event @138`) by mapd | empty upstream | **none**: a reserved slot, as above. push13's three features took one each (CF 10, BENDS 11, NSW-CAMERAS 12), leadbrake took `CustomReserved13` |
| `CustomReserved13` (leadbrake, 2026-10-24) | `mode @0`, `active @1`, `reason @2`, `blocked @3`, `trackId @4`, `aLeadK @5`, `aLeadTau @6`, `aRaw @7`, `jLead @8`, `aLeadProj @9`, `aLeadTauProj @10`, `aTarget @11`, `aTargetBase @12`, `aTargetAssist @13`, `fcwBase @14`, `fcwAssist @15`, `compared @16`, `episodes @17`, since the review `skipped @18`, `aCamera @19`, `camera @20` (LBA) | empty (a reserved slot) | **none**: upstream never fills a reserved struct. Another fork feature must take another slot. |
| `ModelDataV2SP` (2026-10-12) | `laneChangeNudgeRefused @10 :Bool` (HUD; `@3` before sync1207) | `@9` (the `blendful*` fields `@3`-`@9`, upstream `4dcf9b00f`) | **none** since sync1207, which moved it from `@3` to `@10`: a route recorded before sync1207 decodes its `@3` as upstream's field. Upstream's next field takes `@10`: give it the ordinal and move this one up. |
| `SelfdriveStateSP` (push14, CF) | `closeFollowOneBar @4 :Bool` (the four dash bars' 1-bar mode in effect, `distance_bars.py`) | `@3` (`buttonsReleaseToggle`) | **none** today. Upstream's next field takes `@4`: give it the ordinal and move this one up; routes recorded before then decode it as upstream's field. |
| `CustomReserved15` (push13, CF; `CustomReserved10` before sync1207) | `mode @0` .. `stepTime @32`, since release13 `switchOn @33` .. `hardBrakeHold @38` and (its review) `raised @39`, `gapCloser @40`, `scheduleSpeed @41`, since push14 `oneBar @45`, and the enum `CloseFollowInhibit` (`none @0` .. `invalid @22`, since release13 `leadHardBrake @23`, `downhill @24`, `closing @25`): close follow's log | empty, reserved for forks | **none** since sync1207. Until then the log was `CustomReserved10` (`Event @136`); upstream `4dcf9b00f` filled that struct and slot as `GpsLocationSP` / `gpsLocationSP`, so close follow moved to `CustomReserved15` (`@0xbd443b539493bc68`, `Event @141`, published as `customReserved15`). A route recorded before sync1207 decodes its `customReserved10` as GPS: pick the schema by the route's commit. Another fork branch that fills `CustomReserved15` would collide by name and meaning - check the reserved structs at every merge. |

The merge kept every fork ordinal. No upstream struct is named `LateralControl` or `LinbusGateway`.

**The standing risk.** If upstream adds a field to `CarControlSP` or `CarStateSP`, it takes `@5`, or `@1`/`@2`. A
duplicate ordinal is loud: the capnp compile fails. The fix is to give upstream its ordinal and move the fork field to
the next free one. Routes recorded before the renumber then decode that field wrong.

**The dataclass twin.** `opendbc/car/structs.py` mirrors these structs. What must match is the **names**:
`convert_to_capnp()` calls `custom.CarStateSP.new_message(**asdictref(struct))`, which is keyword-based, so a missing or
extra name raises when card publishes, on a drive. The order is not load-bearing, and the fork already differs at the
top level (`structs.py` lists `speedLimit`, `driverTorqueStale`, `linbusGateway`; capnp has `linbusGateway @1`,
`driverTorqueStale @2`). Three tests guard this, each narrower than its name suggests:

* `test_capnp_and_dataclass_agree` (`test_gateway_board_settings.py`) checks `LinbusGateway` only: the eight `fw*`
  fields exist on both sides and in the same relative order, and no `LinbusGateway` ordinal is duplicated.
* `test_car_control_sp_seam` (`test_car_control_sp_seam.py`) checks that every nested `CarControlSP` struct is rebuilt
  by `convert_carControlSP()` in `helpers.py`, and round-trips `linbusGateway` including the `fw*` fields.
* Since 2026-10-03, `TestCarStateSPAgreement` (`test_vsa_fault_alert.py`) checks the **top level** of `CarStateSP`: the
  same set of field names in `custom.capnp` and `structs.py`, ordinals unique and contiguous from `@0`, the two VSA
  fields `Bool`, and a round trip of both through `convert_to_capnp()`. It still does not look inside `LinbusGateway`.

An end-to-end probe after the merge also pushed a `CarStateSP` with every gateway field set to a non-default value
(negative `Int16`s, a `UInt32` hash with the top bit set) through `convert_to_capnp()` without loss.

### `openpilot/common/params_keys.h`

| key | flags | type | default | area |
|---|---|---|---|---|
| `HondaDynamicTuningEnabled` | PERSISTENT, BACKUP | BOOL | "0" | C |
| `HondaDynBrakeGain` | PERSISTENT | FLOAT | "0.0" | C |
| `HondaDynModeSecD`, `HondaDynModeSecECON`, `HondaDynModeSecS` | PERSISTENT | FLOAT | "0.0" | C (2026-10) |
| `HondaElesysGasLawV2` | PERSISTENT, BACKUP | BOOL | "1" | C (2026-10) |
| `HondaElesysStockAcc` | PERSISTENT (deliberately not BACKUP: a restore must never turn stock ACC mode on) | BOOL | "0" | C (2026-10-04) |
| `ElesysAccelBoost` | PERSISTENT, BACKUP | BOOL | "0" | C (2026-12): upstream's accel boost on this car. No settings row. |
| `ElesysSpeedHold` | PERSISTENT, BACKUP | BOOL | "1" | C (2027-01-01): keep the set speed on an open road, `speed_hold.py`; read every 3 s. A new key and not `ElesysAccelBoost`, whose "0" is already stored on the device. |
| `ElesysTorqueV0Kept`, `ElesysInitialCruiseKept` | PERSISTENT (not BACKUP: they say what this device has done, not what was chosen) | BOOL | "0" | C (2026-12): the one-time steps |
| `Offroad_DrivingModelReset` | PERSISTENT | JSON | – | 2026-12: the alert's text, read by `offroad_alerts` |
| `HondaElesysStockAccSaved` | PERSISTENT | JSON | – | C (2026-10-04), the settings snapshot |
| `LeadBrakeAssistMode` | PERSISTENT (not BACKUP: a restore must never turn it live) | INT | "2" | LBA (2026-10-24): 0 off, 1 shadow, 2 live; read once when plannerd starts; sunnylink Vehicle > Honda, offroad only. "1" until `lead-0101` (2027-01-01) |
| `LeadBrakeAssistModeMigrated` | PERSISTENT (not BACKUP: a restore must never run or skip the move) | STRING | "0.0" | LBA (2027-01-01): "1.0" once `params_migration.py` has looked at the stored mode (1 becomes 2, one time; anything else stays). An older version deletes it at its start, and 1 becomes 2 again |
| `HondaElesysPumpC1b` | PERSISTENT, BACKUP | BOOL | "1" | C (2026-10-06): the brake pump rule, 1 = C1b ("Quiet pump at stops"), 0 = v5. Read once at ignition by `_initialize_honda()` into `HondaFlagsSP.ELESYS_PUMP_C1B` (64). A new key on purpose: it replaced batch 3's `HondaElesysPumpV6` (rule C1, "Quieter brake pump"), which is no longer registered, so the update turns C1b on even where C1 had been switched off |
| `HondaElesysSoftLetGo` | PERSISTENT, BACKUP | BOOL | "0" | C (2027-01-02): a trial, the softer last half second of a firm stop ("Softer end of firm stops (testing)", sunnylink only). Read once at ignition by `_initialize_honda()` into `HondaFlagsSP.ELESYS_SOFT_LET_GO` (128); does nothing with `HondaDynamicTuningEnabled` off. |
| `EpsLkasBoardVersion` | PERSISTENT | STRING | – | A |
| `EpsLkasBoardBuild` | PERSISTENT | JSON | – | A |
| `EpsLkasBoardSeenAt` | PERSISTENT | STRING | – | A |
| `EpsLkasFlashRequested` | CLEAR_ON_MANAGER_START | BOOL | – | A |
| `EpsLkasFlashProgress` | CLEAR_ON_MANAGER_START | STRING | – | A |
| `EpsLkasFlashState` | CLEAR_ON_MANAGER_START | STRING | – | A |
| `EpsLkasFlashTrace` | PERSISTENT | JSON | – | A |
| `BlrBoardVersion`, `BlrBoardSeenAt` | PERSISTENT | STRING | – | BLR (branch `blr`) |
| `BlrBoardBuild`, `BlrLastDrive`, `BlrFlashTrace` | PERSISTENT | JSON | – | BLR (branch `blr`) |
| `BlrFlashRequested`, `BlrFlashCancel` | CLEAR_ON_MANAGER_START | BOOL | – | BLR (branch `blr`) |
| `BlrFlashProgress`, `BlrFlashState` | CLEAR_ON_MANAGER_START | STRING | – | BLR (branch `blr`) |
| `BlrFlashPhase` | CLEAR_ON_MANAGER_START | JSON | – | BLR (branch `blr`) |
| `BendEaseMode` | PERSISTENT, BACKUP | INT | "1" | BENDS (push13): 0 off, 1 shadow, 2 live; plannerd reads it every 3 s. After `HondaElesysStockAccSaved` |
| `MadsEmergencySteerDisable` | PERSISTENT, BACKUP | BOOL | "1" | B |
| `MadsEmergencySteerRate` | PERSISTENT, BACKUP | INT | "200" | B |
| `UpdaterDownloadProgress` | CLEAR_ON_MANAGER_START | JSON | – | UPD |
| `HudStoppedBanner`, `HudCurve` | PERSISTENT, BACKUP | BOOL | "1" | HUD (2026-10-03) |
| `HudCompactLimitPrompts`, `HudCompactDisengage`, `HudCompactTurn` | PERSISTENT, BACKUP | BOOL | "1" | HUD (2026-10-04) |
| `HudApproachingLimit` | PERSISTENT, BACKUP | BOOL | "1" | HUD (2026-10-09, round 5) |
| `HudLaneBlock` | PERSISTENT, BACKUP | BOOL | "1" | HUD (2026-10-12; the 'no lane change there' sign and the road edges; selfdrived reads it too) |
| `HudRadarDots` | PERSISTENT, BACKUP | BOOL | "0" | HUD (push13, 2026-10-24, the radar dots; defaults off) |
| `HudDistanceBars` | PERSISTENT, BACKUP | BOOL | "0" | HUD (2026-12-27, the car and distance bars in the black side panel; off hides them, on is upstream's drawing) |
| `HudCameraAlerts` | PERSISTENT, BACKUP | BOOL | "1" | NSW-CAMERAS (push13, 2026-10-24: 'camera (map)' before a camera on the road ahead; display only). After `HudApproachingLimit` |
| `HudCloseFollow` | PERSISTENT, BACKUP | BOOL | "1" | HUD (release13: close follow's mark at the foot of the right strip). After `HudCameraAlerts` |
| `DiagToolStock` | CLEAR_ON_MANAGER_START, CLEAR_ON_ONROAD_TRANSITION, CLEAR_ON_OFFROAD_TRANSITION | BOOL | – | C (2026-10-19, KTuner fix 1: card writes it, pandad and selfdrived read it) |
| `CarBusOffStock` | CLEAR_ON_MANAGER_START, CLEAR_ON_IGNITION_ON | BOOL | – | C (2026-10-19, KTuner fix 2: pandad writes it in the latch poll (and again while latched if it is missing) and removes it at key-off; selfdrived reads it) |
| `CloseFollow` | PERSISTENT, BACKUP | BOOL | "1" | CF (release13: the user's switch, on live, off shadow; plannerd reads it at start, every 3 s and at every engage, since push14's review also when the 1-bar mode comes on; comma 4 Toggles and sunnylink Vehicle > Honda). It replaced push13's `CloseFollowMode` (INT 0/1/2, not BACKUP, no UI), which is no longer registered. push14: on, live only at the dash's 1 bar (`CloseFollowOneBar`); off, the distance button steps 4 / 3 / 2 only; selfdrived reads it every 0.1 s too |
| `CloseFollowOneBar` | PERSISTENT (deliberately not BACKUP since push14's review: a restore must never turn close follow live; in sunnylinkd's `BLOCKED_PARAMS` too) | BOOL | "0" | CF (push14: the four dash bars' 1-bar mode as the distance button left it; set only by a press, cleared by a press or a personality picked in a setting - the comma 4, sunnylink's app, a backup restore (`personality_picked()`) - never written from a loop; counts only with `CloseFollow` on and aggressive). After `CloseFollow` |

Round 5 (2026-10-09) removed `HudSpeedCluster`, `HudSchoolZoneCue`, `HudVariableLimitSign`, `HudConfirmLimit`,
`HudNextLimit`, `HudLimitSign` and `HudCurrentSpeed` (`test_hud_cluster.TestRetiredKeys` keeps them out of the code), and
2026-12-27 `HudStoppedTimer`, `HudPlannedStop` and
`HudLimitStyle` (`HudDistanceBars` came: eleven HUD keys). A device that still has a value for a removed key needs nothing: nothing
reads it, the manager deletes files of unknown keys at its next start, and a sunnylink restore skips unknown keys.

The shadow learners of 2026-10-04 (`shadow_learn.py`, `lat_speed_split.py`) add **no** key: they ride on the gas
interceptor and openpilot longitudinal (longitudinal; up to batch 2 also on `HondaDynamicTuningEnabled`, since batch 3
with it on or off) and on the car (lateral), keep per-drive totals in memory and write nothing. The batch-3 logging
fixes add no key either: the tags read `GitCommit` and the CarParamsSP flags, and the moving-time counter is logged,
never stored.

Upstream's file at `a5f44653d` has 264 entries and none of the 16 A and C names; the merged file has 280. The fork's two
blocks sit between stable neighbors: `HideVEgoUI`/`IntelligentCruiseButtonManagement` and
`InteractivityTimeout`/`IsDevelopmentBranch`. Upstream still defines the `FLOAT` and `JSON` types. The two B keys came
after that merge (2026-09-30) and sit inside upstream's `// MADS params` block, between `Mads` and
`MadsMainCruiseAllowed`. The 4 SL keys are named in the `params_keys.h` row of the file table above; the 6 NSW keys
(`NswZonesStatus` since round 5) are in [NSW-SPEED-ZONES.md](NSW-SPEED-ZONES.md). The UPD key (2026-10-01) sits in upstream's `Updater*` run, between
`UpdaterCurrentReleaseNotes` and `UpdaterFetchAvailable`; MVL's unmerged branch calls its version `UpdaterProgress`
(an INT), so the name is deliberately different. The file has 291 entries on 2026-10-01 (290 on `nsw-live`, plus this one) and no duplicate. The nine HUD keys
(2026-10-03) sit in one marked block between `HondaElesysGasLawV2` and `IntelligentCruiseButtonManagement`, in
alphabetical order (the right rail's `HudCurve` and `HudPlannedStop` among them, under a second marker); no upstream
or sunnypilot key starts with `Hud`, and the duplicate check below still prints nothing. On 2026-10-03 the file has 297
entries (288 on `nsw-live` at `8b7ec463a`, plus the nine HUD keys); the `grep -oE` below prints one more, the
`{"phase"` inside the `UpdaterDownloadProgress` comment. Batch 2 (2026-10-04) adds four HUD keys to the same block, still
alphabetical (`HudCompact*` before `HudConfirmLimit`, `HudLimitSign` between `HudCurve` and `HudNextLimit`), with two
more marker comments so every key has one within ten lines (`test_hud_cluster.py` checks it). With stock ACC mode's two
`HondaElesysStockAcc*` keys beside them (2026-10-05 merge) the file has 303 entries and no duplicate. `HudCurrentSpeed`
(2026-10-06) sits between `HudConfirmLimit` and `HudCurve`, under its own marker comment. At `907df6b85` the file has
306 entries and no duplicate (`Params().all_keys()` agrees): batch 3's `HondaElesysPumpV6` and `HondaElesysBrakeLawV2`
+2, `HudCurrentSpeed` +1, `HondaElesysPumpC1b` replacing `HondaElesysPumpV6` ±0. Round 5 (2026-10-09): the HUD block is
eight keys under one marker comment, `HudApproachingLimit` first (-7 HUD keys, +1), with `NswZonesStatus` +1 elsewhere:
301 entries; and `HondaElesysBrakeLawV2` goes with brake law v2 (-1): 300 entries, no duplicate (`Params().all_keys()`
agrees). 2026-10-12: `HudLimitStyle` (+1) between `HudCurve` and `HudPlannedStop`, under the same marker comment (nine
keys): 301 entries. push7 (2026-10-12) adds the lane-block tile's `HudLaneBlock` (+1, with its own `FORK(HUD)` line,
between `HudCurve` and `HudLimitStyle`; ten HUD keys): 302 entries, no duplicate (`Params().all_keys()` agrees).
KTuner (2026-10-19) adds `DiagToolStock` and `CarBusOffStock` (+2) in one marked block after `EpsLkasFlashTrace`, and
BLR (push11, 2026-10-21) the ten `Blr*` keys (+10) in one `FORK(BRAKE-LAMP-RELAY)` block right after it: 316 entries
(`{"Key", {` lines; 304 on `nsw-live` `55d9562b6`, 306 on push10), no duplicate (`test_stock_wiring.py` checks); no
upstream or sunnypilot key starts with `Blr`. push13 (2026-10-24) adds four: the radar dots' `HudRadarDots` (between
`HudPlannedStop` and `HudStoppedBanner`, under its own `FORK(HUD)` comment) and the camera alerts' `HudCameraAlerts`
(after `HudApproachingLimit`, under a `FORK(NSW-CAMERAS)` comment) - twelve HUD keys - and `CloseFollowMode` (before
`CompletedSunnylinkConsentVersion`, `FORK(CLOSE-FOLLOW)`) and `BendEaseMode` (after `HondaElesysStockAccSaved`,
`FORK(BENDS)`): 320 entries, no duplicate (`Params().all_keys()` agrees). leadbrake adds `LeadBrakeAssistMode` (+1, after
`BendEaseMode`, `FORK(LEAD-BRAKE)`); release13 replaces `CloseFollowMode` with `CloseFollow` (same block) and adds
`HudCloseFollow` (+1, after `HudCameraAlerts`, `FORK(HUD)`) - thirteen HUD keys: 322 entries, no duplicate. push14 adds
`CloseFollowOneBar` (+1, after `CloseFollow`, `FORK(CLOSE-FOLLOW)`): 323 entries, no duplicate (`Params().all_keys()`
agrees). openpilot 1.0 (2026-12): 336. `next-1227` (2026-12-27) adds `SpeedLimitDashFlash` (limit-1227, after
`SpeedLimitMapStrict`, `FORK(SPEED-LIMIT)`) and `HudDistanceBars` (between `HudCurve` and `HudLaneBlock`, under its own
`FORK(HUD)` comment), and `HudStoppedTimer`, `HudPlannedStop` and `HudLimitStyle` go (+2, -3; eleven HUD keys): 335 entries, no
duplicate (`Params().all_keys()` agrees). `speedhold-0101` (2027-01-01) adds `ElesysSpeedHold` (after `ElesysAccelBoost`): 336 entries, no duplicate.
`lead-0101` (2027-01-01) adds `LeadBrakeAssistModeMigrated` (after `LeadBrakeAssistMode`): 337 entries, no duplicate.
`soft-0103` (2027-01-02) adds `HondaElesysSoftLetGo` (after `HondaElesysPumpC1b`): 338 entries, no duplicate.

**Why a name collision would be silent.** The table is an `std::unordered_map` initializer list. A duplicate key
compiles without complaint, and only one entry survives. After every merge, check:

```bash
grep -oE '\{"[A-Za-z0-9_]+"' openpilot/common/params_keys.h | sort | uniq -d    # must print nothing
```

`test_every_param_the_hook_and_the_page_use_is_registered` (`test_eps_lkas_hook.py`) also fails if a key the gateway
hook or page reads is missing from this file, which is how `IsOnroad` would have been caught.

### Flag bits and safety parameters (opendbc)

| identifier | fork value | upstream at `f95f996f` |
|---|---|---|
| `HondaFlags.ELESYS` | 8192 | 1024 until 2026-12; upstream gave 1024 to `HAS_BSM` |
| `HondaSafetyFlags.ELESYS_SCM_STANDDOWN` | 32 | highest upstream is `BOSCH_CANFD` = 16; free |
| `HONDA_PARAM_ELESYS_SCM_STANDDOWN` (`honda.h`) | 32 | Nidec params 4 / SP 1, 2; Bosch 1, 2, 8, 16; free |
| `HondaSafetyFlags.ELESYS_STOCK_ACC` / `HONDA_PARAM_ELESYS_STOCK_ACC` (`honda.h`) | 64 (2026-10-04) | free; 32 and 64 together are never sent and the panda reads them as forward-all, transmit-none |
| `HondaFlagsSP.ELESYS_STOCK_ACC` (`values_ext.py`) | 8 (2026-10-04) | sunnypilot uses 1, 2, 4; free |
| `HondaFlagsSP.ELESYS_PUMP_V6`, `ELESYS_BRAKE_LAW_V2`, `ELESYS_PUMP_C1B` (`values_ext.py`) | 16 (reserved since 2026-10-06: the retired C1, never set, on its routes), 32 (reserved since 2026-10-09: the retired brake law v2, never set, on its routes of 2026-10-05 to 2026-10-09), 64 (2026-10-06) | free; a sunnypilot merge that takes any of them must move ours, and must not reuse 16 or 32 |
| `HondaFlagsSP.ELESYS_SOFT_LET_GO` (`values_ext.py`) | 128 (2027-01-02) | free in `CarParamsSP.flags`; the 128 of `HondaSafetyFlags` (the panda's) and of `HondaFlags` are other fields |
| `SAFETY_ELM327` (the flasher's panda mode) | 3 | still `3U` in `opendbc/safety/declarations.h` |

The Python flag and the C parameter must stay equal.

### DBC generator includes and CAN IDs

`honda_accord_au_2015_can.dbc` imports nine fragments:

* `_community.dbc`, `_nidec_common.dbc` and `_steering_sensors_c.dbc` are upstream-owned.
* The other six (`_honda_elesys_base`, `_lkas_hud_4byte`, `_nidec_scm_group_a_elesys`, `_steering_control_e`,
  `_gearbox_legacy`, `_sunnypilot_linbus_gw`) are fork-only, and nothing else imports them.

No includes collide.

**Drift risk.** `_honda_elesys_base.dbc`, `_nidec_scm_group_a_elesys.dbc` and `_steering_control_e.dbc` are copies of
`_honda_common.dbc`, `_nidec_scm_group_a.dbc` and `_steering_control_a.dbc`. Upstream fixes to the originals will not
reach this car. Upstream had 0 commits on any of those originals, or on the three upstream-owned imports, between the
old fork point and `f95f996f`. Diff them on every merge:

```bash
cd opendbc/dbc/generator/honda
diff _honda_common.dbc _honda_elesys_base.dbc
diff _nidec_scm_group_a.dbc _nidec_scm_group_a_elesys.dbc
```

In the merged tree these are the intended differences; anything else in the output is drift:

* `_honda_elesys_base.dbc`:
  * a header comment, `CM_ "Modified 7bit STALK_STATUS"`;
  * `STEER_MOTOR_TORQUE` (`0x1AB`) has no `UNKNOWN_TORQUE_STATE_BIT` signal and no comment for it;
  * `CAMERA_MESSAGES` (`0x35E`) is 7 bytes instead of 8;
  * `STALK_STATUS` (`0x374`) is 7 bytes, has no `WIPER_SWITCH`, and its `COUNTER`/`CHECKSUM` sit at bits 53/51
    instead of 61/59;
  * the comments on 304 and 316 are `CM_ BO_` instead of the original `CM_ SG_`;
  * since 2026-10-03, nine provisional `VSA_FAULT_*` signals on `VSA_STATUS` (`0x1A4`) and `VSA_FAULT_INERTIAL_INVALID` on
    `VEHICLE_DYNAMICS` (`0x1EA`), with a `CM_ SG_` for each.
* `_nidec_scm_group_a_elesys.dbc`: a header comment, `ODOMETER_KM` (`0x294`), `FUEL_LEVEL` and `FUEL_SENDER`
  (`0x1A6`), and their comments.

The fork also edits two **shared** fragments, `_nidec_common.dbc` and `_nidec_scm_group_a.dbc`. It only adds read-only
signals, so nothing any other car transmits changes.

**CAN IDs.** `0x500` and `0x700`–`0x70F` are defined only in `_sunnypilot_linbus_gw.dbc`. Upstream has no Honda pt
DBC that uses them. `acura_ilx_2016_nidec.dbc` has `BO_ 1280 XXX_115`, but that is a radar DBC and not in this
car's pt DBC. The bootloader IDs `0x710`–`0x712` are in no DBC; only the flasher uses them.

The generated `*_generated.dbc` files are git-ignored and built in memory (`opendbc.get_generated_dbcs()`), so there is
nothing to commit. The merged generated `honda_accord_au_2015_can_generated` is byte-identical to the pre-merge one.

### `.gitmodules` and the submodule pointer

The merged file keeps the fork's `opendbc` lines (`https://github.com/SoRadGaming/opendbc.git`, `branch = sp-master`)
and takes upstream's other changes: `msgq` from `sunnypilot/msgq`, and the `neural_network_data` submodule (the
section is still named `[submodule "sunnypilot/neural_network_data"]`) at path
`openpilot/sunnypilot/neural_network_data`. After merging, run
`git submodule sync && git submodule update --init --recursive`.

The pointer always conflicts. Resolve it to the merged `sp-master` commit, never to upstream's opendbc commit.

### Traps the 2026-09 merge hit

These merged with no conflict marker, or sat next to one as plain context, and then broke. All of them are fixed.
They are listed because the same kind of thing will happen again.

* **A param upstream deleted.** `eps_lkas_hook.py` read `IsOnroad`. Upstream's `Params` raises `UnknownKeyName`, the
  hook caught it, and the update feature would have died quietly. The tests passed because `FakeParams` accepts any
  key. There is now a registration test.
* **A field upstream deprecated.** `ret.vEgoStopping = 0.8` raises `AttributeError: struct has no such member` on
  upstream's `car.capnp`, so `_get_params()` would have thrown and card could not build the car.
* **opendbc context lines that named things upstream removed.** In the trial merge these sat outside the conflict
  markers: `elif fingerprint in HONDA_ELESYS:` below `compute_gas_brake`, `adjust_accel`, the whole
  `compute_gb_honda_elesys`, and `... if car_fingerprint in HONDA_ELESYS else 1` in `hondacan.py`. `ruff check` (F821)
  catches any that survive.
* **`HONDA_ELESYS` consumers that never conflict.** `radar_interface.py`, `gas_interceptor.py`, `carstate_ext.py` and
  `test_elesys.py` import `HONDA_ELESYS` and merge cleanly; they fail to import unless `values.py` re-creates it.
* **Positional arguments.** Upstream added two parameters to `DesireHelper.update()` in the slot the fork used. Passed
  positionally, `driver_torque_stale` landed in `left_edge_detected`, and integration §15 kept passing while testing
  the road-edge block instead of the stale-torque guard.
* **A constructor argument upstream removed.** `back_callback=` on `SunnylinkLayoutMici`/`ModelsLayoutMici` would have
  raised `TypeError` at UI start, and upstream no longer restarts a crashed UI.
* **A float that used to be a `Float32`.** Moving `stoppingDecelRate` into a Python table as `0.8` took the stopping
  ramp one step past `stopAccel` (-0.808 instead of -0.800). The table holds `float32(0.8)`.
* **Callers the decision did not list.** `joystickd.py` and `maneuversd.py` also call `should_stop()`; the fork had
  given them `CP.vEgoStopping`, and they needed the car's value too.
* **A second PID update.** Upstream's Lateral Jerk controller (and NNLC) runs the owning controller's PID again in
  `latcontrol_torque_ext_base.py`, which skipped the gateway integrator hold.
* **Upstream's own tests.** They build a `SubMaster` without `carStateSP`, so `mads.py` falls back to "no gateway" on a
  `KeyError`.
* **Test paths.** The tests keep `ROOT = Path(__file__).parents[3]`, which is now `openpilot/`, and use
  `REPO = parents[4]` for `opendbc_repo/`. `fonts/process.py` is gone (use `EXTRA_FONT_CHARS`), and `cantools` is in
  neither venv (use opendbc's `CANParser`).
* **Upstream's stricter checks.** `ty` found 9 errors in fork tests; sunnylink's schema test rejected `step` without
  `min`/`max`.

### Tests

**sunnypilot.** Every fork test is a `unittest.TestCase` or `OpenpilotTestCase`, is collected by `tools/test_runner.py`
(also `tools/op.sh test`), and does no work at import time. There are 126 tests in 9 modules:

| module | tests |
|---|---|
| `openpilot/selfdrive/ui/tests/test_eps_lkas_flasher.py` | 41 |
| `openpilot/selfdrive/ui/tests/test_eps_lkas_hook.py` | 13 |
| `openpilot/selfdrive/ui/tests/test_gateway_board_settings.py` | 25 |
| `openpilot/selfdrive/ui/tests/test_gateway_flash_screen.py` | 4 |
| `openpilot/selfdrive/ui/tests/test_honda_dynamic_settings.py` | 11 |
| `openpilot/selfdrive/car/tests/test_car_control_sp_seam.py` | 1 |
| `openpilot/selfdrive/controls/tests/test_stopping_debounce.py` | 17 |
| `openpilot/sunnypilot/mads/tests/test_mads_gateway_pause.py` | 18 |
| `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_nudge.py` | 9 |
| `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_latcontrol_gateway_hold.py` | 4 |

The 2026-10 lateral batch added three more: `openpilot/selfdrive/locationd/test/test_torqued_elesys.py` (11),
`openpilot/selfdrive/locationd/test/test_lagd_elesys.py` (5) and
`openpilot/sunnypilot/selfdrive/controls/lib/tests/test_latcontrol_reported_torque.py` (7; 11 since 2026-10-12).
Added 2026-10-12 (lane-change alerts): `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_steer_saturated.py` (9).
Added since (2026-10-01): `openpilot/sunnypilot/selfdrive/selfdrived/tests/test_eps_latch_alert.py` (19),
`openpilot/sunnypilot/system/updated/tests/test_download_progress.py` (27) and
`openpilot/selfdrive/ui/tests/test_software_update_button.py` (6; it opens a headless raylib window in a child process
and skips where none opens). The two font-metric tests skip where Pillow or the LFS fonts are missing. Added on 2026-10-03:
`openpilot/sunnypilot/selfdrive/selfdrived/tests/test_vsa_fault_alert.py` (47), whose font-metric test skips the same way.
Added 2026-10-03 (HUD): `openpilot/selfdrive/ui/tests/test_hud_cluster.py` (71, with the right rail's 26) and
`openpilot/selfdrive/ui/tests/test_hud_render.py` (24, with the rail's 8; the real onroad view in a headless raylib
window in a child process, about two minutes, skipping where none opens; `HUD_RENDER_OUT=<dir>` keeps its PNGs).
Batch 2 (2026-10-04, UI): `test_hud_cluster.py` is 90 after the round-1 review (88 before it; the sign setting and the compact alerts, with the allow-list's
SAFETY walk of every event) and `test_hud_render.py` 35 (32 before; about four minutes now); new
`openpilot/sunnypilot/selfdrive/selfdrived/tests/test_speed_limit_pre_active_alert.py` (7) and
`openpilot/sunnypilot/selfdrive/car/tests/test_speed_limit_confirm_buttons.py` (12 since the 2026-10-05 narrowing; 9 before).
hud3 / integration (2026-10-06): `test_hud_cluster.py` 95, `test_hud_render.py` 44 (43 in hud3, +1 for the confirm-grace sequence).
HUD styles (2026-10-12): `test_hud_cluster.py` 103 (96 in round 5, 102 before the review fixes), `test_hud_render.py` 51 (43 in
round 5, 48 before the review fixes; about 13 minutes now).
'No lane change there' sign (2027-01-01; the lane-block tile of 2026-10-12 before it): `openpilot/selfdrive/ui/tests/test_hud_lane_block.py`
(42, 15 of them in a headless window, about two minutes),
`openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_nudge_refused.py` (18) and
`openpilot/sunnypilot/selfdrive/selfdrived/tests/test_lane_block_alert.py` (16).
Radar fix (2026-10-09): `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_elesys_radar_guard.py` (26), radard's clutter
guard on logged frames from `fixtures/elesys_radar_guard_frames.json.gz`.

`test_stopping_debounce.py` no longer stubs `sys.modules`; it imports the real `longcontrol`, `drive_helpers` and
`stopping_tune`.

Added 2026-10-04 (shadow learners): `openpilot/sunnypilot/selfdrive/locationd/tests/test_lat_speed_split.py` (10),
`openpilot/sunnypilot/tools/tests/test_shadow_learn_report.py` (4; 7 since batch 3), and in opendbc `opendbc/sunnypilot/car/honda/test_shadow_learn.py` (an ordinary unittest module).
Added in batch 3 (route check): `openpilot/sunnypilot/tools/tests/test_brake_route_check.py` (28 since 2026-10-09, 27 since 2026-10-06; its parquet test runs
only where pyarrow is installed, which the repo's venv is not, and the two on routes 120/121 only where those routes are:
`BRC_SUNNY_LOGS`, default `/mnt/s/OP/sunny_logs`).
Added 2026-10-06 (fixes 4): `openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_confirm_grace.py`
(30), and `test_mads_gateway_pause.py` is 55 (41 before; the table above has its count from the merge).
Round 8 (2026-10-20): new `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_reentry_ramp.py` (27; 20 before the
round 8 review) and `openpilot/selfdrive/controls/tests/test_elesys_pid_floor.py` (6; 4); `test_elesys_radar_guard.py`
is 37 (34; with a second fixture, `fixtures/elesys_long_range_frames.json.gz`), `test_torqued_elesys.py` 17,
`test_lat_speed_split.py` 17 and `test_shadow_learn_report.py` 11. In opendbc `test_elesys.py` is 136 (133) on
`round8` and `test_elesys_stop.py` 29; on push10 `test_elesys.py` is 143, with sla-flash's 7 (below).
**Run them in `~/sp-r8` (or any second worktree) with `PYTHONPATH=$HOME/<tree>:$HOME/<tree>/opendbc_repo`**: the venv's
editable installs map `openpilot` and `opendbc` to `~/sp-merge`, and without the path `tools/test_runner.py` silently
tests `~/sp-merge`'s code.
Added 2026-10-19 (KTuner, `CAR-HONDA-ACCORD-9G-AU.md` 16.7): `openpilot/sunnypilot/selfdrive/car/tests/test_diag_tool_guard.py`
(28), `test_card_diag_hook.py` (10), `test_diag_tool_guard_replay.py` (7, on fixtures of routes 143, 144, 145, 147, b5,
db and dc), `openpilot/sunnypilot/selfdrive/pandad/tests/test_car_bus_guard.py` (11; it compiles the shipping header
with a small driver and skips without a C++ compiler) and `test_stock_wiring.py` (15), and
`openpilot/sunnypilot/selfdrive/selfdrived/tests/test_car_stock_alert.py` (33, its font-metric test skips like the
VSA one's); plus the native `openpilot/selfdrive/pandad/tests/test_car_bus_guard`, which `scons` builds.
Since the review fixes (2026-10-20) they are 38, 10, 8, 16 (a header that does not compile now fails it; only a missing
compiler skips), 17 and 37 (`test_car_stock_alert.py` 38 since push15's CI fix, 2026-10-27), and a second native test, `openpilot/selfdrive/pandad/tests/test_pandad_stock` (the real
`pandad.cc` against a fake panda); `openpilot/test_native.py` runs both natives.
sla-flash (2026-10-19, `CAR-HONDA-ACCORD-9G-AU.md` 11.3): new
`openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_now_wiring.py` (9);
`test_speed_limit_now_confirm.py` is 76 (24 in push9), `test_hud_cluster.py` 106 (103) and `test_hud_render.py` 58 (51).
In opendbc `test_elesys.py` gains `TestElesysNowFlash` (7): 137 on `sla-flash`, 143 on push10 with round 8's.
limit-1227 (2026-12-27, `CAR-HONDA-ACCORD-9G-AU.md` 11.3): new
`openpilot/sunnypilot/selfdrive/controls/lib/speed_limit/tests/test_speed_limit_question.py` (150), on
`speed_limit_chain.py`; `test_speed_limit_confirm_grace.py` 31, `test_speed_limit_now_confirm.py` 76 and
`test_speed_limit_now_wiring.py` 9.
BLR (push11, 2026-10-21; GATEWAY-UPDATE 13.5): `openpilot/selfdrive/ui/tests/test_blr_flasher.py` (41, none skipped
with `blr_appslot.bin` bundled; with the firmware tree and gcc reachable it also runs the shipping bootloader),
`test_gateway_lamp_board.py` (20), `test_eps_lkas_wire_errors.py` (3), `test_eps_lkas_hook.py` 25 (13 before `blr`)
and `test_eps_lkas_flasher.py` 42, and `openpilot/sunnypilot/selfdrive/car/tests/test_blr_board.py` (19); in opendbc
`opendbc/sunnypilot/car/honda/test_blr.py` (15).
Close follow (push13, CF): `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_close_follow.py` (46; 57 since
release13's live switch and safe limit; 64 since the release13 review; 79 since its verification's round 2). release13 also: `TestCameraMessage` in
`test_nsw_map_data.py` 8 (the push13 review's low), `test_hud_render.py` 59 (close follow's mark),
`test_lead_brake_close_follow.py` (2, run, no longer skipped); its review: `test_hud_cluster.py` 108
(`TestCloseFollowCue`, 2); its verification's round 2: 109 (the mark never at a standstill).
push13 radar dots (2026-10-24): new `openpilot/selfdrive/ui/tests/test_radar_dots.py` (33, 5 of them the headless
pixel child); `test_hud_cluster.py` keeps its count (the params test now knows the one key that defaults off).
Bends (push13, BENDS): `openpilot/sunnypilot/selfdrive/controls/lib/smart_cruise_control/tests/test_bend_ease.py` (44)
and `openpilot/selfdrive/ui/tests/test_hud_bend.py` (6). Lane-change floor (push13, C):
`openpilot/sunnypilot/selfdrive/controls/lib/tests/test_lane_change_speed_floor.py` (16). NSW cameras (push13):
`openpilot/sunnypilot/mapd/nsw_zones/tests/test_cameras.py` (38), `TestCameraMessage` in `test_nsw_map_data.py` (6)
and `openpilot/selfdrive/ui/tests/test_hud_camera.py` (10); `test_hud_cluster.py` now counts ten toggles. **The push13
merge changed one test:** close follow's `test_shadow_runs_after_the_plan_is_sent` pinned every send of `publish()`
and failed once bends sent `customReserved11` there (after `longitudinalPlanSP`, before close follow's solve); it now
checks close follow's and the plan's sends in their order and that, in shadow, nothing but `customReserved10` follows
close follow's solve. Moving the solve back before `longitudinalPlan` still fails it.
push17 (2026-10-29, UPD; STORAGE.md 7): `openpilot/sunnypilot/system/updated/tests/test_finalize_reuse.py` (36; it
makes throwaway git repos with a file-URL submodule under its own `GIT_CONFIG_GLOBAL`, and its 21 git tests skip where
there is no `git`).
push19 (2026-11-11, C+SG): `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_e2e_stop.py` (12) and
`test_stop_gap.py` (17); `test_stopping_debounce.py` 20 (`TestStopHelpersBuildGate`, 3, through the real planner and
MPC); in opendbc `test_elesys_stop.py` 35. Its review: `test_e2e_stop.py` 13, `test_stop_gap.py` 27,
`test_stopping_debounce.py` 23 (`TestStopHelpersBuildGate` 6), `test_elesys_stop.py` 38. The 0.1 m/s plan rule
(2026-11-12): `test_e2e_stop.py` 14.
`hud-1226` (2026-12-26, HUD): `test_hud_cluster.py` 108, `test_hud_render.py` 66 (62; about ten minutes now),
`test_hud_camera.py` 11, `test_hud_lane_block.py` 24, `test_radar_dots.py` 35. 2026-12-27: `test_hud_cluster.py` 96,
`test_hud_render.py` 61, `test_hud_road.py` 15 (new: the model's path, the bars and the dots under the HUD),
`test_driving_settings.py` 11.
`bar-1227` (2026-12-27, HUD): `test_hud_bar.py` 43 (new: the side panel's middle; about five minutes), `test_hud_cluster.py` 88,
`test_hud_render.py` 22 (the cards' and the rail's tests went with them), `test_hud_road.py` 10, `test_hud_camera.py` 12,
`test_hud_lane_block.py` 25, `test_hud_bend.py` 6. `next-1227` (joined with `stopbar-1227` and `limit-1227`): `test_hud_bar.py`
49, `test_hud_cluster.py` 89, `test_hud_road.py` 15, the others as in `bar-1227`.
`camfix-1231` (2027-01-01, UP+UF): `openpilot/selfdrive/locationd/test/test_msg_validity.py` (10) and
`openpilot/sunnypilot/system/tests/test_os04c10_exposure.py` (1); SL: `test_speed_limit_question.py` 159
(`TestAPressAsTheNextLimitBegins`, 9).
`edge-0101` (2027-01-01, HUD): `test_hud_lane_block.py` 42, `test_lane_block_alert.py` 16, the others as before.
`limit-0101` (2027-01-01, SL, on `camfix-1231`): `test_speed_limit_question.py` 180 (`TestTheStaleQuestion`, 10;
`TestPlusInAQuietQuestion`, 11), `test_hud_bar.py` 50, `test_speed_limit_pre_active_alert.py` 8.
`speedhold-0101` (2027-01-01, C): `test_speed_hold.py` 23 (new), `test_planner_hook_order.py` 9, `test_driving_settings.py` 12.
`small-0101` (2027-01-01, UF+UP, on `limit-0101`): `test_settings_unknown_values.py` 2 (new), `test_e2e_alerts_helper.py` 3 (new),
`test_upload_marker.py` 1 (new), `test_uploader.py` 8, `test_deleter.py` 8, `test_deleter_policy.py` 50, `test_msg_validity.py` 11.
`nsw-0101` (2027-01-01, NSW, on `next-0101`): `openpilot/sunnypilot/mapd/tests/test_nsw_map_data.py` 3 new (a check clears the old-data alert),
`openpilot/sunnypilot/mapd/nsw_zones/tests/test_build_index.py` 23 (12 new: re-drawn
roads, the school-zone limit, the index kept for review).
`hold-0102` (2027-01-02, C, on `nsw-0101`): `test_speed_hold.py` 53, `test_driving_settings.py` 13.
`lead-0101` (2027-01-01, LBA, on `next-0101`): `test_lead_brake_assist.py` 46, `test_params_migration.py` 15 (`TestLeadBrakeLiveMigration`, 8),
`test_radar_only_lead_elesys.py` 7 and `test_planner_hook_order.py` 9 (both now with the lead brake live), `test_lead_brake_close_follow.py` 2.
`soft-0103` (2027-01-02, C, on `next-0103`; opendbc `softstop-0103`): `test_honda_elesys_soft_let_go.py` 4 (new), `test_honda_dynamic_settings.py` 28;
opendbc `test_elesys_soft_let_go.py` 10 (new), `test_elesys_stop.py` 47.
`next-0104` (2027-01-02, `next-0103`, `lead-0101` and `soft-0103` together): `test_lead_brake_speed_hold.py` 2 (new).

**opendbc.** `test_elesys.py` and the safety tests are ordinary unittest modules. The two tuner scripts are not:

* `test_dynamic_tuning_integration.py` still runs its checks when it is imported, and still monkeypatches
  `dt._open_params` at import. It no longer exits at import: `sys.exit(1)` runs only under `__main__`, and
  `TestDynamicTuningIntegration.test_all_checks_pass` asserts that the list of failures is empty, so unittest discovery
  reports a real pass or fail.
* `test_dynamic_tuning.py` still calls `sys.exit(1)` at import if a check fails. It passes today, so discovery is not
  affected, but a failure would show up as a module that failed to import. Wrap it the same way when it is next
  touched.

### Behavior on this car after the sync

Where upstream changed something this car depended on, the merge kept this car's behavior and gave every other car
upstream's:

* stopping at 0.8 m/s with a 0.8 m/s³ ramp (`stopping_tune.py`), and the stopping-exit debounce;
* `minEnableSpeed` 19 mph;
* the firm-or-held lane-change nudge on top of upstream's new lane-change logic;
* the gateway MADS pause, now also held while the brake is held in Pause mode (upstream's guard).

What does change on this car (DM timings and sounds, the cruise target outside the MPC, lagd, the screensaver, AGNOS
19.7 and a panda reflash, and more) is in [UPSTREAM-2026-09.md](UPSTREAM-2026-09.md), with what to check on the first
drive in [../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md) (2026-09-27, upstream sync).

---

## Merge procedure

This is the recipe for the **next** merge. It is written for the layout the fork has now; the notes on how each
conflicting file was resolved in 2026-09 describe the shape each fork hunk should end up in.

Merge, do not rebase. The fork's documents and changelogs cite fork commit hashes (sunnypilot `6a4f1f5`, `ef4f294`,
`2cfcd3c6a`; opendbc `43a98b9d`, `2cc16a02`, …), and a rebase would invalidate every one of them. (Board hashes such as
`d995bc95` live in `S:/Software/EPS-LKAS` and are not affected either way.)

### Working in WSL

Do the sunnypilot half on Linux or WSL. The build and most tests need it. The 2026-09 sync used
`~/sp-merge` in WSL Ubuntu-24.04 with its own venv (`~/sp-merge/.venv`).

* **Environment.** In every script:

  ```bash
  export PATH="$HOME/nosudo:$HOME/.local/bin:$PATH"
  cd ~/sp-merge && source .venv/bin/activate
  ```

  `~/nosudo/sudo` is a two-line wrapper, `exec /usr/bin/sudo -n "$@"`. tinygrad's device probe calls `sudo` during the
  build; with no terminal for a password it would hang, and with `-n` it fails at once and the probe moves on. Keep
  the wrapper for builds only.
* **Fetching from the Windows checkout.** `/mnt/s/OP/sp-live` is owned by a different user as far as WSL's git is
  concerned, and git refuses to serve it ("dubious ownership"). Run the remote side with the check off:

  ```bash
  git fetch --upload-pack="git -c safe.directory=* upload-pack" win master
  ```

* **Pushing.** A branch that contains upstream carries upstream's Git LFS pointers (models, sounds) whose objects the
  clone never downloaded, so the LFS pre-push hook fails trying to upload them. Push with
  `GIT_LFS_SKIP_PUSH=1 git push origin <branch>`. Before a device updates from that branch, check that a fresh clone of
  it can `git lfs pull` the models (not verified in 2026-09).
  **The flip side: a file the fork adds must never be an LFS pointer.** `.gitattributes` puts every `*.png`, `*.svg`,
  `*.ttf`, `*.wav` (and more) into LFS, the skip above means the fork never uploads an LFS object, and the LFS server
  is sunnypilot's anyway - so a new fork PNG would reach the car as a 130-byte pointer. Exempt each such file by path
  at the end of `.gitattributes` (as `FORK(HUD)` does for `icons_mici/gateway.png`), then `git rm --cached` and
  `git add` it again; `git lfs ls-files` must not list it.
* **Calling WSL from Git Bash.** Put the commands in a script file and run it with
  `MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -- bash /mnt/c/.../script.sh`; keep `$` out of inline `-c` strings,
  which Git Bash expands first. If `wsl.exe` fails with `HCS_E_CONNECTION_TIMEOUT`, `wsl --shutdown` and try again.
* **Editing through `\\wsl.localhost\...`** drops the executable bit. After editing, `git diff --summary` must show no
  mode changes; `chmod 755` anything that was `100755` (for example `joystickd.py`, `maneuversd.py`, opendbc
  `interface.py`).

### Step 0: snapshot

```bash
git -C ~/sp-merge status --short; git -C ~/sp-merge/opendbc_repo status --short     # both must be empty
# fetch upstream as in "Reproducing these numbers"
D=$(date +%Y%m%d)
git -C ~/sp-merge tag fork/pre-merge-$D
git -C ~/sp-merge/opendbc_repo tag fork/pre-merge-$D
```

Run the merge preview, read upstream's changes for this car (write the next `UPSTREAM-<date>.md` the same way), and
record the baseline test results before changing anything. See Step 6 for the commands; the baseline has no known
failure today.

### Step 1: opendbc first

sunnypilot's tests read opendbc sources: `test_gateway_board_settings.py` reads `carcontroller.py`, `carstate.py`,
`carstate_ext.py`, `structs.py` and the gateway DBC. The pinned pointer must also exist on origin before sunnypilot
can point at it. So opendbc goes first.

```bash
cd ~/sp-merge/opendbc_repo
git switch sp-master && git switch -c merge/upstream-$D
git merge refs/upstream/master
```

Resolve conflicts in this order, because each file supplies names to the next. The shape each fork hunk has now:

1. **`values.py`.** `HondaFlags.ELESYS = 8192` (1024 until 2026-12) and `HondaSafetyFlags.ELESYS_SCM_STANDDOWN = 32`; the `CAR` entry;
   `HONDA_ELESYS = frozenset(c for c in CAR if c.config.flags & HondaFlags.ELESYS)` after the `HONDA_BOSCH*` sets;
   `STEER_THRESHOLD[HONDA_ACCORD_9G_AU] = 600`; `CAR.HONDA_ACCORD_9G_AU` in the `Ecu.eps` and `Ecu.vsa`
   `non_essential_ecus` lists.
2. **`hondacan.py`.** `create_brake_command(..., stock_brake, CP_SP, is_metric=True, elesys=False)` with
   `imperial_unit = int(not is_metric) if elesys else 1`; `create_steering_control(..., serial_gateway=False,
   ldw_left=False, ldw_right=False)`; `create_scm_buttons_no_cruise()`; the `SP_*` constants and
   `create_sp_hud_status()`.
3. **`carstate.py`.** The `pt_msgs` registration; the `LKAS_PROBLEM` Elesys branch (reads `cp`) inside upstream's
   non-Bosch condition; `scm_buttons`/`econ_on`; the gear and `stockAeb` branches; `CarStateExt.update(ret, ret_sp, ...)`.
4. **`interface.py`.** The transmission test before upstream's manual fallback; the Elesys long-tuning block
   (`longitudinalActuatorDelay`, `stopAccel`; never `vEgoStopping`); `steerActuatorDelay`/`steerAtStandstill`; the
   safety parameter; `minEnableSpeed` 19 mph, and the `candidate not in HONDA_ELESYS` exemption on the gas-interceptor
   `-1` in `_get_params_sp()`.
5. **`carcontroller.py`.** `compute_gb_honda_elesys()` and the `elif CP.carFingerprint in HONDA_ELESYS` branch of
   `compute_gas_brake(accel, speed, CP)`; `adjust_accel = accel + hill_accel` before `compute_gas_brake`; the
   `create_brake_command(..., is_metric=CS.is_metric, elesys=self.CP.carFingerprint in HONDA_ELESYS)` call; the brake
   ceiling after `rate_limit`; the HUD branch; the dynamic-tuner hooks.
6. **Tests.** Keep `test_elesys.py` on the current signatures, and every `DesireHelper.update()` call in the integration
   script passing `driver_torque_stale=` by keyword.

Then run these checks:

```bash
git grep -n -E "FORK(\(|:)" -- opendbc | wc -l                           # 49 since the 2026-10 batch (31 after the 2026-09 merge, 18 before it)
ruff check opendbc/car/honda opendbc/sunnypilot/car/honda                # F821 catches a leftover fingerprint / adjust_accel
PYTHONPATH=. python -c "import opendbc.car.honda.interface, opendbc.car.honda.carcontroller, opendbc.car.honda.radar_interface, opendbc.sunnypilot.car.honda.gas_interceptor, opendbc.sunnypilot.car.honda.carstate_ext"
PYTHONPATH=. python opendbc/sunnypilot/car/platform_list.py && git diff --exit-code opendbc/sunnypilot/car/car_list.json
PYTHONPATH=. python opendbc/dbc/generator/generator.py   # writes git-ignored *_generated.dbc; a broken include fails here
```

A plain `git grep -n FORK -- opendbc` prints 35: the extra four are upstream Tesla DBC value strings (`LEFT_FORK_*`,
`DAS_CANCEL_FORK`, …) in `tesla_can.dbc` and `tesla_model3_vehicle.dbc`. Use the pattern above.

Then the tests (Step 6), or `./test.sh`, which runs `uv lock --check` and then, through lefthook, ruff, ty, codespell,
cpplint, MISRA and `unittest-parallel -j4`. Commit the merge. Then fast-forward and push:

```bash
git switch sp-master && git merge --ff-only merge/upstream-$D && GIT_LFS_SKIP_PUSH=1 git push origin sp-master
git ls-remote origin sp-master      # must print the new head
```

### Step 2: sunnypilot

```bash
cd ~/sp-merge
git switch master && git switch -c merge/upstream-$D
git merge refs/upstream/master
```

Clear the structural conflicts first:

* **`opendbc_repo`:** `git -C opendbc_repo checkout <the sp-master sha from Step 1> && git add opendbc_repo`.
* **Any file-location or modify/delete conflict** means upstream moved or deleted a directory the fork uses again:
  accept git's new location for fork-added files, and re-apply edits to a deleted file at its replacement by hand.
* Then run `git submodule sync && git submodule update --init --recursive`.

Then the content conflicts, callee before callers. The shape each fork hunk has now:

1. **`openpilot/selfdrive/controls/lib/drive_helpers.py`.** `should_stop(v_ego, a_target, v_ego_stopping=None)`;
   `None` keeps upstream's threshold. If upstream changes `should_stop`, keep the override parameter last.
2. **`openpilot/selfdrive/controls/lib/desire_helper.py`.** `NUDGE_FIRM`/`NUDGE_HOLD_FRAMES` with their
   `FORK(HONDA_ACCORD_9G_AU)` comment; `__init__(self, car_fingerprint: str = "")`; `self.nudge_frames = 0` where
   upstream enters `preLaneChange`; `and not driver_torque_stale` in `torque_applied`; the `NUDGE_FIRM` block before
   `blindspot_detected`; `driver_torque_stale=False` as the **last** `update()` parameter.
3. **Both modeld files** (`openpilot/selfdrive/modeld/modeld.py`, `openpilot/sunnypilot/modeld_v2/modeld.py`).
   Upstream's `SubMaster` list plus `"carStateSP"`; `DH = DesireHelper(CP.carFingerprint)`;
   `DH.update(..., left_edge, right_edge, driver_torque_stale=sm['carStateSP'].driverTorqueStale)`.
4. **`openpilot/selfdrive/controls/controlsd.py`.** `'carStateSP'` in the `SubMaster`; the two gateway lines
   (`gw = ...`, `self.LaC.set_linbus_gateway(...)`) before `self.LaC.update(...)`;
   `self.run_ext(self.sm, self.pm, lac_log, self.LaC)`.
5. **`openpilot/selfdrive/selfdrived/selfdrived.py`.** `'carStateSP'` in the `SubMaster`.
6. **`openpilot/selfdrive/controls/lib/longcontrol.py`.** The `STOPPING_DECEL_RATE` import and
   `self.stopping_decel_rate = STOPPING_DECEL_RATE.get(CP.carFingerprint, 1.0)`; `prev_state` before
   `long_control_state_trans(...)`; the debounce post-step on `stopping → pid`; the ramp
   `output_accel -= self.stopping_decel_rate * DT_CTRL`.
7. **`openpilot/selfdrive/controls/lib/longitudinal_planner.py`.** Since 2026-12: `is_e2e` is always True (no chill, no DEC),
   `mpc.update(mpc_model, radar_state, personality=, t_follow=)`, `a_target_prev` is upstream's `prev_output_a_target`, and
   `mpc_model` is `None` on `HONDA_ELESYS` (`mpc_radar_only`): hand every MPC of the plan `mpc_model`, never `sm['modelV2']`, and
   if upstream reworks `process_lead()`, check that it still has a radar-only path for `None`. The fork's hook order is lead
   brake, MPC, close follow, curve, e2e, `e2e_stop`, cruise, boost gate, close follow's lift, `min()`, lead brake, re-entry
   ramp, stop gap, `output_should_stop`. A replay compares every plan; keep that order. The rest of this item is the 2026-09
   to 2026-10 shape. `self.v_ego_stopping = STOPPING_SPEED.get(CP.carFingerprint)`
   and `v_ego_stopping=self.v_ego_stopping` in every `should_stop()` call. Grep for other `should_stop(` callers
   (`joystickd.py`, `maneuversd.py` today) and give them the same. Since 2026-10-30 it also carries three upstream
   planner changes ahead of the sync (area **UP**): take upstream's `A_CRUISE_MIN = -0.5` (#39060) and its
   `AccelBoost` (#39015; `accel_boost.py` comes as an add/add, upstream's has no mode gate since chill went in
   #39097). Keep the `is_e2e` argument only while this fork still has chill or DEC's acc phases. If upstream brings
   commaai/openpilot#39127, keep `a_target_prev` taken **before** `update_targets()`: SCC-V overwrites
   `output_a_target`, and a bound from SCC-V's accel lets the plan fall to `A_CRUISE_MIN` in one frame (2.0 m/s^2 from an
   experimental-mode plan at +1.5)
   (`test_cruise_accel.py`'s SCC-V test fails if it is lost). `log.capnp`'s `accelBoost @40` is upstream's line.
8. **`openpilot/selfdrive/pandad/pandad.py`.** The import; `skip_panda_reset` and `request_skip_panda_reset()`; the
   guarded reset; `flash_if_requested(panda_serials[0])` after `flash_panda()`; `watch_for_request(process,
   request_skip_panda_reset)` after `Popen` and before `process.wait()`.
9. **`openpilot/selfdrive/ui/sunnypilot/mici/layouts/settings.py`.** Keep upstream's inserts unchanged and add the
   fork's after them with numeric indices:

   ```python
   items.insert(1, models_btn)       # upstream
   items.insert(5, sunnylink_btn)    # upstream
   items.insert(2, vehicle_btn)      # FORK(HONDA_ACCORD_9G_AU): right after models
   items.insert(3, board_btn)        # FORK(GATEWAY-UPDATE): right after vehicle
   ```

   That gives `[first, models, vehicle, gateway, …, sunnylink, …]`. Keep the numeric form:
   `test_mici_settings_registers_the_vehicle_page` and `test_panel_is_reachable` assert
   `items\.insert\(\d+,\s*vehicle_btn\)` and `items\.insert\(\d+,\s*board_btn\)`. Construct panels the way upstream
   does (no `back_callback` since `099143ad9`).
10. **`openpilot/sunnypilot/mads/mads.py` and `state.py`.** In `should_silent_lkas_enable()`, `if self._gw_paused: return False`
    comes first, ahead of upstream's guards. In `update_events()` the order is: upstream's pauses, the DISENGAGE block,
    the emergency block, the gateway block (with the `KeyError` fallback and
    `self.enabled or self.state_machine.check_contains(ET.ENABLE)`; since 2026-10-06 its resume needs a fresh `grantSeq`
    or `GATEWAY_SILENT_RESUME_FRAMES` of silence, `test_mads_gateway_pause.py` fails if either is lost), then upstream's
    `should_silent_lkas_enable` block.
    In `state.py` DISABLED, `silentLkasDisable` beside an ENABLE goes to `paused`.

Then review these auto-merged files by reading the fork hunks, not only the conflict list:

* `openpilot/cereal/custom.capnp`: ordinals as in the table above.
* `openpilot/common/params_keys.h`: every key in the params table above present (9 A, 8 C, 2 B, 1 UPD, 11 HUD), plus the 4 SL keys
  and the 6 `FORK(NSW-ZONES)` keys; the duplicate check above prints nothing.
* `openpilot/selfdrive/car/card.py`: `skip_fw_query=`, `stage_board_firmware(CS_SP)` at the end of `state_publish`,
  and `write_board_firmware()` plus `log_flash_trace()` in `params_thread`.
* `openpilot/selfdrive/car/helpers.py`: the `lateralControl` rebuild.
* `openpilot/selfdrive/car/cruise.py`: `v_cruise_kph_prev` taken just before the set-speed change in
  `_update_v_cruise_non_pcm()`, and the `update_speed_limit_assist_pre_active_raise_blocked()` restore after the clip,
  last in that method (`test_speed_limit_confirm_buttons.py` fails if either is lost); since 2026-10-06 the
  `self.button_timers[button_type]` argument to `update_speed_limit_assist_pre_active_confirmed()`
  (`test_speed_limit_confirm_grace.py` fails without it); since limit-1227 the `speed_limit_key_down()` call in
  `update_button_timers()` (`test_speed_limit_question.py` fails without it). `openpilot/selfdrive/controls/plannerd.py`: the
  `buttonsPressed` argument to `sla.update_buttons()`.
* `openpilot/sunnypilot/selfdrive/pandad/eps_lkas_hook.py`: every param it reads still exists (the registration test
  checks this).
* `latcontrol.py`, `latcontrol_torque.py`, `latcontrol_torque_v0.py` and `latcontrol_torque_ext_base.py`: the gate is
  still called at the top of `update()`, and every PID update in the frame honors it.
* `controlsd_ext.py`.
* `openpilot/selfdrive/ui/mici/onroad/hud_renderer.py` (upstream, no fork hunk): `HudRendererSP` (the sunnypilot
  `mici/onroad/hud_renderer.py`) overrides its private `_draw_set_speed()` and `_draw_steering_wheel()` and reads the names listed
  in its row of the file table; `_occupy_max()` copies the digits' and 'MAX' offsets, and `hud_bar.py` keeps to the panel upstream
  leaves between the face and the wheel (`hud_panel.FACE_BOTTOM`, `WHEEL_TOP`). A rename or a moved MAX, face or wheel would not
  conflict, it would quietly misdraw. `test_hud_cluster.py`'s `test_the_private_upstream_names_the_hud_relies_on`
  fails if any of them goes; then look at the pictures `HUD_RENDER_OUT=<dir>` keeps of `test_hud_render.py` and `test_hud_bar.py`.

### Step 3: tests for new upstream code

The harness itself was fixed in 2026-09. What to do each time:

* Check that the runner still collects all 9 fork modules with the counts in [Tests](#tests). A module that reports 0
  tests has been dropped silently.
* Write any new fork test as a `TestCase` or `OpenpilotTestCase`, with no work at import time. Use `REPO`
  (`parents[4]`) for paths into `opendbc_repo/`.
* If upstream adds a caller of something the fork overrides per car (as `joystickd`/`maneuversd` call `should_stop`),
  give it the car's value and a test.

### Step 4: regenerate and rebuild

```bash
python openpilot/sunnypilot/sunnylink/tools/compile_settings_ui.py --check   # settings_ui.json must match its YAML
scons -j$(nproc)                                                             # params_keys.h and custom.capnp rebuild most of the tree
```

On the device, the first start after the update runs the build. Expect it to be long.

### Step 5: grep for the carry-set

After the 2026-12 sync the first command below prints 1346 and the `FORK` one 1028; in opendbc 498 and 233. The numbers in
the text are 2026-09's.

```bash
git grep -n -E "FORK(\(|:)|linbus|LIN-bus|EpsLkas|eps_lkas|HondaDyn|driverTorqueStale|NUDGE_FIRM" -- openpilot | wc -l
```

It prints 235 at the merged tree with the review fixes (194 at `2cfcd3c6a` over the old paths, 191 at `10e088a2d`).
Compare it with the same pattern on `fork/pre-merge-$D`; a large drop means a hunk was lost. For opendbc,
`git grep -n -E "FORK(\(|:)|linbus|LIN-bus|HONDA_ELESYS|HondaDyn|driverTorqueStale" -- opendbc | wc -l` prints 247
since the 2026-10 batch (210 after the 2026-09 merge, 199 at `c61cfd9b`).

`git grep -n -E "FORK(\(|:)" -- openpilot | wc -l` prints 37. `git grep -n IsOnroad -- openpilot` must print nothing in
fork code (today it hits only a comment and a docstring in `test_eps_lkas_hook.py`, and a binary).

### Step 6: tests

**sunnypilot**, from the repo root in the venv:

```bash
export RAYLIB_BACKEND=headless
python tools/test_runner.py -v \
  openpilot/selfdrive/ui/tests/test_eps_lkas_flasher.py openpilot/selfdrive/ui/tests/test_eps_lkas_hook.py \
  openpilot/selfdrive/ui/tests/test_gateway_board_settings.py openpilot/selfdrive/ui/tests/test_honda_dynamic_settings.py \
  openpilot/selfdrive/car/tests/test_car_control_sp_seam.py openpilot/selfdrive/controls/tests/test_stopping_debounce.py \
  openpilot/sunnypilot/mads/tests openpilot/sunnypilot/selfdrive/controls/lib/tests openpilot/sunnypilot/sunnylink
# or: tools/op.sh test <same paths>
python tools/test_runner.py -j 12        # upstream's whole suite, as CI's `op test`
ty check openpilot                       # part of lint.sh; must print "All checks passed!"
```

After the 2026-09 merge: the targeted run gave 309 passed, 1 skipped (`test_settings_changes`, which needs
`jsonschema`); the whole suite collected 1682 tests, 1600 passed, 45 skipped, 1 xfailed, 0 failed. `ruff check openpilot`
reports 22 findings, all older than the merge (see [Pre-existing issues](#pre-existing-issues)).

**opendbc**, from `opendbc_repo` in the same venv:

```bash
python -m unittest opendbc.car.honda.tests.test_honda opendbc.car.honda.tests.test_elesys   # 131 tests (130 in test_elesys; the pump rule C1b's 22, 2026-10-06; flag 32 runs today's law, 2026-10-09; the blinker ceiling's 3, 2026-10-12; push6's full brake 15 and debounce 9)
python -m unittest opendbc.sunnypilot.car.honda.test_elesys_gas                            # 38 tests: the gas law and the launch cap
python -m unittest opendbc.sunnypilot.car.honda.test_elesys_stop                           # 47 tests: the soft final stop (LET GO, 2027-01-02)
python -m unittest opendbc.car.honda.tests.test_elesys_soft_let_go                         # 10 tests: LET GO from its flag to the frames (2027-01-02)
python -m unittest opendbc.car.honda.tests.test_elesys_stock_acc                          # 17 tests: stock ACC mode
python -m unittest opendbc.car.honda.tests.test_elesys_radar                              # 4 tests: the radar's REL_SPEED scale on logged frames (2026-10-09)
python -m unittest opendbc.car.honda.tests.test_elesys_pump_brake_flags                   # 7 tests: the pump rule's flag 64 and the retired flags 16 and 32 (2026-10-09)
python -m unittest opendbc.sunnypilot.car.honda.test_shadow_learn                          # 31 tests: the shadow learners and the batch-3 logging fixes
python -m unittest opendbc.safety.tests.test_honda                                          # builds libsafety; 1091 run, OK (skipped=73) (2026-10-05, stock ACC mode + batch 2)
python -m unittest opendbc.car.tests.test_car_interfaces -k HONDA_ACCORD_9G_AU
python -m unittest discover -s opendbc/sunnypilot/car -t .                                  # 143 tests (2026-10-05, stock ACC mode + batch 2), including the integration script
python opendbc/sunnypilot/car/honda/test_dynamic_tuning.py                                  # ALL CHECKS PASSED
python opendbc/sunnypilot/car/honda/test_dynamic_tuning_integration.py                      # ALL CHECKS PASSED; §15 SKIPs without openpilot
PYTHONPATH=$HOME/sp-merge python opendbc/sunnypilot/car/honda/test_dynamic_tuning_integration.py   # §15 runs
python -m unittest discover                                                                 # 10231 run, OK (skipped=1272) (2026-10-05, stock ACC mode + batch 2)
./test.sh                                                                                   # everything, as lefthook runs it
```

### Step 7: on the car

For the 2026-12 sync the list is in [UPSTREAM-2026-12.md](UPSTREAM-2026-12.md), "Before the first drive". The one below is 2026-09's.

The driver-facing list is in [../CHANGELOG_SERIAL_STEERING.md](../CHANGELOG_SERIAL_STEERING.md) (2026-09-27, upstream
sync). The technical checks:

Parked, with the ignition on and Always Offroad:

* Settings > gateway appears and shows the firmware hash and board id.
* The button says "up to date", unless a new `eps_lkas_appslot.bin` was bundled.

First drive:

1. **No ACC/CMBS fault on the first ignition after the update.** The log should contain "skipping the VIN/FW query, no
   OBD multiplexing".
2. **Gateway state in `carStateSP.linbusGateway`.** `valid` and `grantValid` are true within a second (`present` is
   always true on this platform, so it proves nothing). `fwValid` and `fwBuildValid` are true within about a minute.
3. **The board receives `0x500`.** On `0x70F`, `BUILD_SP_FRESH` is 1 and `0x500 PROTOCOL_VERSION` is 3.
4. **Steering.** Lateral engages and `grantState` reaches 3–5. While the board is not actuating,
   `carControlSP.lateralControl.integratorFrozen` is true and the torque integrator does not integrate: it decays toward
   zero with `LINBUS_I_HOLD_TAU` (30 s). On the frame the board takes over it is clipped to ±`LINBUS_I_CARRY_MAX`
   (0.25 m/s²), not reset.
5. **Driver override.** A driver override pauses MADS (not off) and it resumes by itself, and the cluster keeps the
   dashed lanes. Through the whole override `carControl.latActive` stays 0; it must not alternate frame by frame.
   Turning MADS on during an override starts it paused. A fast wheel of 200 deg/s or more (the default of
   `MadsEmergencySteerRate`) turns MADS off, unless `MadsEmergencySteerDisable` is off. In Pause
   mode, with the brake held, a gateway pause does **not** resume until the brake is released. Since 2026-10-06 the
   resume comes on a fresh `0x70B` frame that is not reason 4 (`grantSeq` steps on that frame), never only because
   the last override frame went stale; after 3 s with no `0x70B` at all it resumes anyway and logs "MADS: no 0x70B
   for 3.0 s in a driver-override pause, resuming".
6. **Brake.** With lateral active, a brake press walks the command to zero in about 0.2 s.
7. **Lane change.** A brush with the blinker on does not start a lane change; a firm tug or a held push does. Below
   52 km/h the blinker shows no lane-change prompt and a nudge starts nothing (push13); `modelV2.meta.laneChangeState`
   stays `off` there. A change started at 52 or above that slows below it still finishes. A blinker switched on below
   52 and held past it gives no prompt until it is switched on again. Watch a lane change made by hand while speeding
   up through 52 (a merge): openpilot gives it no lane change, and when the board engages at 52 it follows the model's
   lane, which may pull back toward the old lane while the car is still across the line - a push against it should
   fade the board.
8. **Longitudinal.**
   * With `HondaElesysStockAcc` off (the default), stock ACC stays stood down (`pandaStates.safetyParam == 164`; 36 before brake320).
   * `shouldStop` asserts at about 0.8 m/s approaching a stop, and stops hold at `stopAccel` without rolling.
   * With the tuner on, each openpilot stop logs one `hondastop` line, the brake stays at the soft-stop ceiling until
     the wheels read zero and reaches the hold (189) about 0.8 s later (`CAR-HONDA-ACCORD-9G-AU.md` 7.8). No 0x1FA gap
     over 0.1 s, and `BRAKE_ERROR` only in the first `0x1B0` frame.
   * It does not engage below 19 mph.
   * Gear reads P/R/N/D.
   * The `HondaDyn*` values change after 60 s when the tuner is on.
9. **Flashing, only if a new board image is bundled.** Update through Settings > gateway. The next drive's log should
   carry "eps-lkas flash trace".
10. **push13: close follow live, the shadows and displays.** Close follow is live by default: in a queue under
    17-22 km/h behind a radar car it follows closer (about 1 s at 15 km/h, at most 1 m closer than the personality's;
    it still aims for 6 m at a stop but ends about 1 m closer) and the two-car mark
    shows bottom right, at the foot of the ball's strip; `customReserved10` (2 Hz in the qlog) has `mode` 2, `switchOn` and `live`
    true, and each `closefollow` line (at most one per 10 s) has `mode=2 sw=1`, `brk=0` always (anything else is a bug)
    and `live=` the share of its chances it tightened. Switched off (Toggles 'close follow'), within 3 s `mode` is 1 and
    the mark never shows. It must step out (mark gone at once, `gapInhibit` saying why) for a car braking - 3 s
    after a hard one (`leadHardBrake`) - a short time to collision (`closing`), a downhill (`downhill`), a warning, a
    cut-in or your pedals. The bend ease is shadow (`customReserved11`, 10 Hz, `mode` 1, one `bendease` line per bend), and
    the lead brake is live since `lead-0101`: `customReserved13` (on the frames that matter and 1 Hz) with `mode` 2, and one
    `leadbrake` line per episode. Radar dots stay off until switched on (comma 4 Settings > driving, or sunnylink).
    'camera (map)' shows only once the weekly NSW Action carries the camera layer
    ([NSW-SPEED-ZONES.md](NSW-SPEED-ZONES.md)); until then `customReserved12` says `cameras` 0.
    **brake320** ([CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) 7.13): `pandaStates.safetyParam` 164; pandad's
    first start after the update flashes the panda, and its start-up line's `signature` and `expected` match (push12's
    was `b023b54a...`), with no "Version mismatch after flashing"; `customReserved14` once a second with
    `allowedCounts` 320, `ceilingCounts` 320, `vsaFallback` false; `pandaStates.safetyTxBlocked` never grows in a
    second whose `maxCountsLastSecond` is above 255; no `BRAKE_ERROR`; a `hondabrake fallback=` line means the VSA took
    it back to 255 for the drive - look at the VSA bits first.
11. **Stock ACC mode, once per merge.** One drive with `HondaElesysStockAcc` on: the checks in
    [CAR-HONDA-ACCORD-9G-AU.md](CAR-HONDA-ACCORD-9G-AU.md) 15.8 (`safetyParam == 68`, no relay malfunction, `0x1FA`/`0x30C`
    never src 0, the accelerator through the pedal, only `0x0E4`/`0x500` in `sendcan`, no `BRAKE_ERROR`), then off
    again and the settings are back.

### Step 8: land it

Opendbc `sp-master` should already be pushed from Step 1 (confirm with `git ls-remote origin sp-master`). Fast-forward
sunnypilot `master` to the merge branch and push it with `GIT_LFS_SKIP_PUSH=1`. The car does not see master directly
([How the car gets updates](#how-the-car-gets-updates)). A sync changes `.github/workflows/`, so expect the mirror to
hold it and push it to `SoRadGaming/openpilot` `sunnypilot` by hand with the commands from the run summary, unless a
`MIRROR_TOKEN` is set. While GitHub Actions do not run on `SoRadGaming/sunnypilot`, the mirror delivers nothing: push the same
commit to both repos by hand, one right after the other. Before landing, also push a `pre-<date>` snapshot of the old master to this repo; the mirror
publishes it as a rollback on the device. Only call it a rollback if the merged `updated.py` can install it: when the
merge moves `agnos.json` or changes the tree's layout, it cannot (that is why `pre-upstream-2026-09` was deleted on
2026-10-01, see [How the car gets updates](#how-the-car-gets-updates)); keep it as a tag instead. When the merge only
changes `AGNOS_VERSION`, installing the snapshot flashes its older AGNOS, a downgrade; try it before calling it a
rollback. Bring
`S:/OP/sp-live` up to date from master: its layout changes with the merge.

The firmware repo's `tools/bundle_appslot.py` finds `eps_lkas_flasher.py` in either layout (nested first, since
`862540c`), and `docs/CAN-UPDATE.md` names the nested path, so nothing there needs changing unless upstream moves the
tree again.

Update this file (the fork points become the new upstream heads automatically, then the counts and the inventory), and
write the next `UPSTREAM-<date>.md`.

---

## Conventions for carrying custom code

### What the fork already does

* **Markers.**
  * opendbc: `FORK(HONDA_ACCORD_9G_AU)` ×23, `FORK(HONDA_ELESYS)` ×19, `FORK(LKAS-GATEWAY)` ×1, bare `FORK:` ×6 (49
    lines since the 2026-10 batch: the gas law added six (`gas_interceptor.py` and the headers of `elesys_gas.py` and its
    test), the braking work seven (five in `carcontroller.py` - the soft final stop's import, construction and call, the
    NaN-`vEgo` guard, the `CRUISE_OVERRIDE` decision - and the headers of `elesys_stop.py` and its test), and the lateral
    work five (the two `torque_data` comments, the `latAccelOffset` seed and the two reported-torque hunks)).
  * sunnypilot: `FORK(HONDA_ACCORD_9G_AU)` ×18, `FORK(LKAS-GATEWAY)` ×13, `FORK(GATEWAY-UPDATE)` ×3, bare `FORK:` ×3
    (37 lines), in `drive_helpers.py`, `longitudinal_planner.py`, `longcontrol.py`, `desire_helper.py`, both
    `modeld.py`, `controlsd.py`, `selfdrived.py`, `pandad.py`, mici `settings.py`, `mads.py`, `state.py`,
    `latcontrol_torque_ext_base.py`, `joystickd.py` and `maneuversd.py`. The 2026-10 longitudinal work added
    `FORK(HONDA_ELESYS)` ×6 on its hunks in `params_keys.h` (2), `statsd.py` (1), sunnylink's `vehicle.yaml` (2)
    and `cruise.yaml` (1); the older hunks in those files still carry prose only.
    On 2026-10-01, with SL, NSW-ZONES, the fast-wheel settings and the 2026-10 batch, `git grep -n -E "FORK(\(|:)" -- openpilot`
    prints 218 lines (156 before the batch): `FORK(UPDATER)` marks `agnos.py`, `updated.py`, `params_keys.h` and the
    mici `software.py`, and `FORK(LKAS-GATEWAY)` now also marks the latch alert in `selfdrived.py`, `custom.capnp`
    and the sunnypilot `events.py`. In those upstream files every changed line is marked or sits under a marker in
    its own `git diff -U0` hunk, except `updated.py`'s deleted `# TODO: show agnos download progress`.
  * The HUD (2026-10-03) adds `FORK(HUD)` on its hunks in `augmented_road_view.py` (6: cluster and rail, three each),
    the mici `confidence_ball.py` (2), the mici
    `alert_renderer.py` (3), `params_keys.h` (2, over the block and over the rail's two keys), the mici `settings.py` (3: the `cloudlog` import,
    `gateway_icon()` and the tile's comment), sunnylink's `visuals.yaml` (1) and `.gitattributes` (1, the LFS
    exemption); its new files carry it in their headers. Batch 2 (2026-10-04) adds two in `augmented_road_view.py`
    (the `hud_alerts` import and the top-icons line, 8 in all), two in `params_keys.h` (4 in all) and reworded the
    `alert_renderer.py` hook's; `FORK(SPEED-LIMIT)` on the sunnypilot `events.py` text fix (2: import and hunk) and
    `cruise_ext.py`'s wrong-button block (1).
  * `git grep -n -E "FORK(\(|:)"` lists them. A plain `git grep FORK` also hits upstream Tesla DBC strings.
  * The older sunnypilot hunks still carry prose markers only: "LIN-bus gateway:", "HONDA_ELESYS:", "EPS-LKAS".
* **Per-car gating, so other cars keep upstream behavior:**
  * `HondaFlags.ELESYS` / `HONDA_ELESYS` gates the car-specific opendbc branches: gas curve, pump, brake units bit,
    gear, AEB, `LKAS_PROBLEM`, the `SCM_BUTTONS` re-send, the serial-gateway steering, `LKAS_HUD` suppression, the
    radar parser, the `carstate_ext` gateway decode, and the `minEnableSpeed` exemption.
  * The dynamic-tuner hooks are **not** ELESYS-gated. In `carcontroller.py` (`hill_accel`/`adjust_accel`, which also
    feeds `pcm_accel`; `brake_gain`; `wind_scale`, a constant 1.0 since 2026-10; the 32-count brake release) and
    `gas_interceptor.py` (`observe_pedal`, which only counts) they are gated by the tuner itself: `HondaDynamicTuningEnabled`, and
    `HondaDynamicTuner._is_applicable()` = `openpilotLongitudinalControl and carFingerprint not in HONDA_BOSCH`. So they
    reach any Nidec Honda with openpilot longitudinal once the toggle is on. With the toggle off they are no-ops.
  * The soft final stop (`elesys_stop.py`) is gated both ways: `CarController` builds it only on `HONDA_ELESYS`, and only
    with the tuner toggle on. Another Nidec car never gets it, toggle or not.
  * Brake law v2 (`elesys_brake.py`, batch 3) was removed in round 5 (2026-10-09); its CarParamsSP flag 32 is reserved
    and selects nothing.
  * Per-fingerprint tables: `STEER_THRESHOLD`, `NUDGE_FIRM`, `STOPPING_SPEED`, `STOPPING_DECEL_RATE`.
  * `carStateSP.linbusGateway.present` gates the integrator hold (in both torque controllers and the extension) and the
    MADS pause. It is False on every platform outside `HONDA_ELESYS`. On `HONDA_ELESYS` it is True every frame, with or
    without a board fitted: it means "this platform can have a board", not "a board answered". On this platform with no
    board, or a silent one, `actuating` is False, so the integrator is held and decays for the whole drive. That is
    intended (with no board nothing follows `0x0E4`, so the loop is open), but the hold is not evidence that a board is
    fitted; use `valid` or `fwValid` for that.
  * `grantValid` gating `granted`, so absence is never permission. The MADS pause needs `grantValid`, so it cannot fire
    without a board.
  * The `HondaDynamicTuningEnabled` toggle; the tuner is inert when it is off.
  * The gas law (`elesys_gas.py`) is `HONDA_ELESYS`-gated in `gas_interceptor.py`, and `HondaElesysGasLawV2` picks v1 or
    v2 on that car only. Every other car's interceptor command is upstream's line, bit for bit, tuner or not.
  * The `ELESYS_SCM_STANDDOWN` safety parameter.
  * Stock ACC mode (2026-10-04): `HondaElesysStockAcc` acts only on `HONDA_ELESYS` (`_initialize_honda()`), and everything
    downstream keys on what it sets - `HondaFlagsSP.ELESYS_STOCK_ACC` (CarController, CarState, MADS, the banner, the
    settings snapshot, each also checking `brand == honda` where the flag value could be another brand's) and safety
    param 64. Another car, or the toggle off, takes none of those paths.
  * The gateway page stays hidden until a board has identified itself.
* **Car-only DBC fragments.** `_steering_control_e`, `_lkas_hud_4byte`, `_gearbox_legacy`, `_honda_elesys_base`,
  `_nidec_scm_group_a_elesys` and `_sunnypilot_linbus_gw` are imported only by `honda_accord_au_2015_can.dbc`, rather
  than edits to shared fragments.
* **New code lives in new files and on sunnypilot's extension points.**
  * New files: `openpilot/sunnypilot/selfdrive/pandad/eps_lkas_*.py`, `stopping_tune.py`,
    `opendbc/sunnypilot/car/honda/dynamic_tuning.py`, `opendbc/sunnypilot/car/honda/elesys_gas.py`,
    `opendbc/sunnypilot/car/honda/elesys_stop.py`, and the mici
    `board.py` / `vehicle.py`.
  * Extension points: `CarStateExt` (`carstate_ext.py`), `GasInterceptorCarController`, `ControlsExt`
    (`controlsd_ext.py`).
* **Parameters added at the end of upstream signatures, with defaults, passed by keyword:** `should_stop(...,
  v_ego_stopping=)`, `DesireHelper.update(..., driver_torque_stale=)`, `create_brake_command(..., is_metric=, elesys=)`.
* **Portable tests.** The UI and flasher tests parse source text instead of importing raylib, so they run without a
  display; all tests are `TestCase`s.

### Where the fork does not follow those conventions

These are the hunks to look at first when judging whether a merge changed another car.

* **`mads.py` emergency fast-wheel disable** (`EMERGENCY_STEER_RATE`) is **not gated** on the car. It applies to every car
  with MADS enabled, but since 2026-09-30 it is a setting: `MadsEmergencySteerDisable` (default **on**, which is the
  old behavior) turns it off, and `MadsEmergencySteerRate` picks 150, 200 (default), 250 or 300 deg/s. Both are in
  sunnylink (Steering > MADS Settings) and on the mici's Settings > vehicle page, which is shown only on a Honda or an
  unrecognized car - on another car the switch is in sunnylink only.
* **The software page and `updated.py` (UPD, 2026-10-01)** are not gated on anything: every device running this fork
  writes `UpdaterDownloadProgress` and shows the progress and the highlight. `agnos.py` behaves as upstream's when no
  callback is passed, which is every caller but `updated.py`. Since push17 (2026-10-29) every device also keeps a
  finalized update that already holds the fetched commit and branch instead of copying it again on each pass; the
  params, the files and the boot swap are upstream's either way (STORAGE.md 7).
* **The comma 4 HUD (2026-10-03; as of round 5, 2026-10-09)** is not gated on the car: every comma 4 running this
  fork draws the two small take-control prompts, the compact speed-limit prompts (the confirm as
  a box in the black side panel), the coming limit (Approaching Limit: there too, for a map-sourced limit only and only with
  Speed Limit not Off) and the curve,
  all on by default, and since 2026-12-27 none draws upstream's car and distance bars in the black side panel until Car and
  Distance Bars is on. Each has a setting (sunnylink Visuals → HUD), and with all of the pieces off and the bars on the
  screen is the stock one pixel for pixel, but for upstream's stop bar: its three corrections, and faint while openpilot does
  not brake for it (2026-12-27, no setting). The
  compact alerts (2026-10-04) reach every comma 4 too, but only for the named
  normal alerts and, since 2026-12-26, two orange prompts by name (`manualRestart`, `steerSaturated`); nothing critical, no
  no-entry and no other alert asking for the wheel can be one.
* **The speed-limit confirm fixes (SL, 2026-10-04)** reach every car with Speed Limit Assist: the comma 4 text (every
  car with openpilot long on non-PCM cruise; PCM long keeps its own text), and the wrong-direction press that would raise the set
  speed (non-PCM cruise only; a press that lowers it, and a PCM car's buttons, are as upstream's).
* **`card.py` passes `skip_fw_query=bool(fixed_fingerprint)`.** Every car whose platform the user picked skips the
  VIN/FW query and runs with empty `carFw`/VIN, not just this car.
* **`longcontrol.py`** reads a Honda parameter (`HondaDynamicTuningEnabled`) in a file every car runs. It is inert
  unless that parameter is set.
* **The dynamic tuner** reaches every Nidec Honda with openpilot longitudinal when its toggle is on (see above).
* **Shared DBC fragments.** `_nidec_common.dbc` and `_nidec_scm_group_a.dbc` gained read-only signals.
* **Core files without `FORK(...)` markers.** `card.py`, `helpers.py`, `latcontrol.py`, `latcontrol_torque.py`,
  `latcontrol_torque_v0.py`, `controlsd_ext.py`, `params_keys.h`, `custom.capnp` and the settings/sunnylink files use
  prose markers or none.

### Recommendations

1. Put a `FORK(<area>)` marker on every hunk in a file the fork does not own. Use `FORK(GATEWAY-UPDATE)`,
   `FORK(LKAS-GATEWAY)`, or `FORK(HONDA_ACCORD_9G_AU)`/`FORK(HONDA_ELESYS)`. Then `git grep -n -E "FORK(\(|:)"` is the
   whole carry-set. The 2026-09 merge tagged everything it touched; the files in the list above are what is left.
2. Add parameters **at the end** of upstream signatures, with defaults, and pass them **by keyword**.
3. When a fork line sits next to upstream code that is likely to move, anchor it to a named widget or line rather than
   a numeric index, and write the test to accept that. Today the mici settings tests pin the numeric form, so change
   both together.
4. Keep logic in fork-owned modules and leave one call line in the core file, as `stopping_tune.py` does. Good
   candidates:
   * the MADS gateway pause, into a helper under `openpilot/sunnypilot/mads/`;
   * `stage_board_firmware`, `write_board_firmware` and `log_flash_trace`, into a module under
     `openpilot/sunnypilot/selfdrive/car/`;
   * the integrator gate, as a mixin.
5. Gate the two ungated changes above: `EMERGENCY_STEER_RATE` (now at least a setting an owner can turn off), and
   `skip_fw_query` via a per-platform set. Otherwise document them as deliberate all-car behavior.
6. Write new tests as `unittest.TestCase`, with no work done at import time and no `parents[n]` paths that reach
   outside the tree they test.
7. Before each merge, check upstream's highest ordinal in `CarControlSP` and `CarStateSP`, and keep the fork's fields
   last.

---

## Pre-existing issues

These are not caused by the merge.

**Fixed since the previous version of this file:**

* The integration script's §10 failure: it now sets `mads.enabled` for the `LAT_READY` case and adds the MADS-off case.
* The MADS flap through a board override: fixed in `2cfcd3c6a`, before the merge.
* The two `test_tx_hook_on_wrong_safety_mode` failures between the Elesys stand-down modes on `0x500`.
* The DBC byte-order test that skipped itself (no `cantools`).
* The `controlsd.py` comment on `present`: it now says False on every platform outside `HONDA_ELESYS`.
* Round 5 (2026-10-09): `card.py`'s unused `import json`, `board.py`'s stale docstring (it now names
  `stage_board_firmware()` and `write_board_firmware()`), and the 22 ruff findings - `ruff check openpilot` is clean.
  The `time.time()` calls ruff flagged are wall-clock on purpose (a timestamp kept across boots, a file name) and
  carry `# noqa: TID251` with the reason; the `zip()` calls got `strict=False`, so nothing they do changed.

**Still open:**

* **Device id.** opendbc's `car/tests/routes.py` and a few comments still name the car's device id; upstream's route list needs
  the full name. The documents and tools here no longer do (2026-12).
* **Stale comment.** The comment in `LatControl.__init__` still says the PID is reset on takeover. The code clips it
  to `LINBUS_I_CARRY_MAX` and decays it with `LINBUS_I_HOLD_TAU` instead, as `_linbus_integrator_gate`'s docstring
  explains.
* **Lint.** opendbc `ty check` reports 33 findings, all on the owner's own test lines (2026-12).
* **Tuner scripts.** `test_dynamic_tuning.py` exits at import on a failure, and the integration script still runs its
  checks and a monkeypatch at import (see [Tests](#tests)).
* **Test gaps.** Neither Elesys safety class asserts that `0x33D` is blocked (CAR-HONDA-ACCORD-9G-AU.md §8.3), and the
  latent driver-torque freshness case in LKAS-GATEWAY-PROTOCOL.md §8.2 has no test.
