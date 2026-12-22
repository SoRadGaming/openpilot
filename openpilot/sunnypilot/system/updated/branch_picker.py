"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(UPDATER): the branches the software pages offer (sync1207, D16).

The fork's repository carries `master`, which is not a build for this car: the car installs `sunnypilot`. Every
software page (comma 4, comma 3X and sunnypilot's own) lists UpdaterAvailableBranches, so updated leaves the hidden
branches out of that param and nowhere else. Updater.branches still holds every head, because update_available and
fetch_update look the target up there. A device that already targets a hidden branch still sees it listed, ticked,
so the page never shows a target that is not in its list.
"""
from collections.abc import Iterable

HIDDEN_BRANCHES = ("master",)


def picker_branches(branches: Iterable[str], target: str) -> list[str]:
  """The branches for UpdaterAvailableBranches, in updated's order: all but the hidden ones, the target always."""
  return [b for b in branches if b not in HIDDEN_BRANCHES or b == target]
