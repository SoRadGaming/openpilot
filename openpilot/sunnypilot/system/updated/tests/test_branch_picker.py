"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

FORK(UPDATER): master is left out of the software pages' branch list (branch_picker.py, sync1207 D16).
"""
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.system.updated.branch_picker import HIDDEN_BRANCHES, picker_branches
from openpilot.system.updated.updated import Updater

HEAD = "a" * 40


class TestPickerBranches(OpenpilotTestCase):
  def test_master_is_hidden(self):
    assert HIDDEN_BRANCHES == ("master",)
    assert picker_branches(["sunnypilot", "master", "sunnypilot-dev"], "sunnypilot") == ["sunnypilot", "sunnypilot-dev"]

  def test_the_target_is_always_listed(self):
    assert picker_branches(["sunnypilot", "master"], "master") == ["sunnypilot", "master"]

  def test_only_the_exact_name(self):
    names = ["master-tici", "master-dev", "mastery", "sunnypilot"]
    assert picker_branches(names, "sunnypilot") == names

  def test_order_kept_and_nothing_added(self):
    assert picker_branches(["c", "master", "a", "b"], "a") == ["c", "a", "b"]
    assert picker_branches([], "sunnypilot") == []
    assert picker_branches(["master"], "sunnypilot") == []


class TestPublished(OpenpilotTestCase):
  """Through Updater.set_params, the only writer of UpdaterAvailableBranches."""

  def updater(self, mocker, target: str) -> Updater:
    mocker.patch.object(Updater, "get_branch", return_value="sunnypilot")
    mocker.patch.object(Updater, "get_commit_hash", return_value=HEAD)
    Params().put("UpdaterTargetBranch", target, block=True)
    u = Updater()
    for b in ("sunnypilot", "master", "sunnypilot-dev"):
      u.branches[b] = HEAD
    return u

  def test_the_param_leaves_master_out_and_updated_keeps_it(self, mocker):
    u = self.updater(mocker, "sunnypilot")
    u.set_params(True, 0, None)
    assert Params().get("UpdaterAvailableBranches") == "sunnypilot,sunnypilot-dev"
    assert list(u.branches) == ["sunnypilot", "master", "sunnypilot-dev"], "update checks still see every head"

  def test_a_device_on_master_still_sees_it(self, mocker):
    u = self.updater(mocker, "master")
    u.set_params(True, 0, None)
    assert Params().get("UpdaterAvailableBranches") == "sunnypilot,master,sunnypilot-dev"
