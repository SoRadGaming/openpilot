"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(UPDATER): what updated is doing while it downloads, for the comma 4's software page.

updated writes UpdaterDownloadProgress (CLEAR_ON_MANAGER_START, JSON) as {"phase": ..., "pct": ...}
and the software page shows it under "downloading...". It reports what it can measure and no more:

* "code": `git fetch` of the branch. pct is git's own "Receiving objects" meter - objects, not
  bytes. On this fork it usually finishes in seconds. A fetch under 100 objects (fetch.unpackLimit)
  goes through unpack-objects, whose meter git draws only after 2 s, so a small update shows no pct.
* "checkout": checkout, clean and `git submodule update`. git gives no usable meter here, so no pct.
* "lfs": the LFS pull after the checkout (upstream's lfs.py since sync1207, or git-lfs), only when the
  checkout has LFS files. pct is the share of the bytes of the LFS objects missing from the store when the
  pull started that are in the store now, polled once a second. An object counts once it is complete
  (both clients download to a temporary file and rename it into the store), so one large model moves
  the meter in one step. Nothing missing (every object already stored) shows the phase with no pct.
  lfs.fetchexclude is not applied: neither the fork nor upstream sets it.
* "os": the AGNOS images, only when the new branch needs a different AGNOS. pct is the share of
  the image bytes done, each partition weighted by its size (system is 99% of them) and measured
  as compressed bytes received over the server's Content-Length. MVL's version weighted the seven
  partitions the same, so the six small ones took the OS share to 6/7 in seconds (~91% on its
  70-95% scale) and the system image crawled the rest.

There is no ETA: nothing here measures time, and a percentage of objects or bytes is not one.
Writes are throttled to one per WRITE_INTERVAL within a phase; a phase change and a phase's 100% are
written at once, so the label never freezes short of a meter that finished. Writes block: Params'
non-blocking put is queued to a thread and would land after a remove() that follows it at once.
"""
import os
import re
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from openpilot.common.swaglog import cloudlog

PARAM = "UpdaterDownloadProgress"

PHASE_CODE = "code"
PHASE_CHECKOUT = "checkout"
PHASE_LFS = "lfs"
PHASE_OS = "os"

# what the software page says under "downloading..."
PHASE_LABELS = {
  PHASE_CODE: "code",
  PHASE_CHECKOUT: "checking out",
  PHASE_LFS: "large files",
  PHASE_OS: "os update",
}

WRITE_INTERVAL = 1.0  # s, between writes within one phase

# `git fetch --progress` meters. Only "Receiving objects" (index-pack) and "Unpacking objects"
# (unpack-objects, under 100 objects) measure the transfer: "Counting" and "Compressing" are the
# server's work and "Resolving deltas" is local.
GIT_RECEIVING = re.compile(r"(?:Receiving|Unpacking) objects:\s+(\d{1,3})%")
# A meter line that is not its final ", done." line - left out of the log, which otherwise gets one
# line per percent per meter. Everything else git prints is kept, as run() kept it before.
GIT_METER_UPDATE = re.compile(r"^(remote: )?[A-Za-z ]+:\s+\d{1,3}% \((?!.*done\.\s*$)")

# an LFS pointer file, as git-lfs and lfs.py write them
LFS_POINTER = re.compile(rb"\Aversion https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n\Z")
LFS_POLL_INTERVAL = 1.0  # s


class DownloadProgress:
  def __init__(self, params, clock: Callable[[], float] = time.monotonic):
    self._params = params
    self._clock = clock
    self._last: tuple[str, int | None] | None = None
    self._t = 0.0
    self._failed = False

  def set(self, phase: str, pct: float | None = None) -> None:
    pct_i = None if pct is None else max(0, min(100, int(pct)))
    if self._last == (phase, pct_i):
      return
    now = self._clock()
    if self._last is not None and self._last[0] == phase and now - self._t < WRITE_INTERVAL and pct_i != 100:
      return
    self._last, self._t = (phase, pct_i), now
    self._put({"phase": phase, "pct": pct_i})

  def clear(self) -> None:
    self._last = None
    try:
      self._params.remove(PARAM)
    except Exception:
      self._log_once()

  def _put(self, value: dict) -> None:
    # A progress write must never be what fails an update. block=True: a queued write would land after a
    # clear() straight after it (the "already flashed" AGNOS path) and leave the param set.
    try:
      self._params.put(PARAM, value, block=True)
    except Exception:
      self._log_once()

  def _log_once(self) -> None:
    if not self._failed:
      self._failed = True
      cloudlog.exception("updated: could not write the download progress")


def git_fetch_with_progress(cmd: list[str], cwd: str, on_percent: Callable[[int], None]) -> str:
  """run(cmd, cwd) for a `git fetch --progress`, calling on_percent with git's receiving meter.

  Returns, and raises CalledProcessError with, what run() would have: git's output with stderr
  merged - minus the meter's intermediate updates, so cloudlog gets the same "git fetch success"
  text it always did plus the meters' final "done." lines.
  """
  kept: list[str] = []
  with subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        encoding="utf8", errors="replace") as proc:
    assert proc.stdout is not None
    # text mode reads with universal newlines, so each of git's \r meter redraws arrives as a line
    for line in proc.stdout:
      m = GIT_RECEIVING.search(line)
      if m:
        on_percent(int(m.group(1)))
      if not GIT_METER_UPDATE.match(line):
        kept.append(line)
  output = "".join(kept)
  if proc.returncode != 0:
    raise subprocess.CalledProcessError(proc.returncode, cmd, output=output)
  return output


def lfs_missing(cwd: str) -> tuple[Path, dict[str, int]]:
  """The object store of the checkout at cwd, and the LFS objects its pointer files need that the store lacks:
  oid -> size. A file over 1024 bytes, a symlink or anything that is not a pointer is already materialized."""
  git_dir = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=cwd,
                                    encoding="utf8").strip()
  store = Path(git_dir) / "lfs" / "objects"
  missing: dict[str, int] = {}
  for name in filter(None, subprocess.check_output(["git", "ls-files", "-z", ":(attr:filter=lfs)"], cwd=cwd).split(b"\0")):
    path = Path(cwd) / os.fsdecode(name)
    try:
      if path.is_symlink() or path.stat().st_size > 1024:
        continue
      m = LFS_POINTER.match(path.read_bytes())
    except OSError:
      continue
    if m and not _stored(store, m[1].decode(), int(m[2])):
      missing[m[1].decode()] = int(m[2])
  return store, missing


def _stored(store: Path, oid: str, size: int) -> bool:
  try:
    return (store / oid[:2] / oid[2:4] / oid).stat().st_size == size
  except OSError:
    return False


def lfs_pull_with_progress(cmd: list[str], cwd: str, on_percent: Callable[[float], None],
                           run: Callable[[list[str], str], str], interval: float = LFS_POLL_INTERVAL) -> str:
  """run(cmd, cwd) for an LFS pull, calling on_percent (from a thread of its own, never at the same time as the
  caller) with the share of the missing objects' bytes stored so far, and with 100 once the pull returns.
  Returns, and raises, what run() does: the meter never fails, slows or changes the pull."""
  try:
    store, missing = lfs_missing(cwd)
  except Exception:
    cloudlog.exception("updated: could not measure the LFS pull")
    missing = {}
  total = sum(missing.values())
  if total == 0:
    return run(cmd, cwd)

  stop = threading.Event()
  failed = False

  def poll() -> None:
    nonlocal failed
    while True:
      try:
        on_percent(100 * sum(size for oid, size in missing.items() if _stored(store, oid, size)) / total)
      except Exception:
        if not failed:
          failed = True
          cloudlog.exception("updated: the LFS pull meter failed")
      if stop.wait(interval):
        return

  meter = threading.Thread(target=poll, name="lfs_progress", daemon=True)
  meter.start()
  try:
    output = run(cmd, cwd)
  finally:
    stop.set()
    meter.join()
  try:
    on_percent(100)
  except Exception:
    cloudlog.exception("updated: the LFS pull meter failed")
  return output


def download_label(state: str, progress) -> str:
  """The software page's sub-label while updated reports `state`: the state, plus the phase and,
  where one is measured, its percentage. Anything malformed shows the plain state."""
  if state != "downloading..." or not isinstance(progress, dict):
    return state
  name = PHASE_LABELS.get(progress.get("phase"))
  if name is None:
    return state
  pct = progress.get("pct")
  if isinstance(pct, int) and not isinstance(pct, bool) and 0 <= pct <= 100:
    return f"{state}\n{name} {pct}%"
  return f"{state}\n{name}"
