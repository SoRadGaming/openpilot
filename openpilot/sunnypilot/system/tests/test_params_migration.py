"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""

from unittest import mock

from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.system import params_migration
from openpilot.sunnypilot.system.params_migration import LEAD_BRAKE_LIVE_MIGRATION_VERSION, TORQUE_CONTROL_TUNE_MIGRATION_VERSION, \
  _migrate_lead_brake_live, _migrate_model_bundle_slots, _migrate_torque_control_tune, run_migration


class TestModelBundleSlotMigration(OpenpilotTestCase):
  """Pre-split, a chestnut user's big-model selection lived in the single ActiveBundle.
  The migration seeds both slots; per-source validation later drops whichever does not
  match its own manifest."""

  def test_seeds_chestnut_slot_from_active_bundle(self):
    params = Params()
    bundle = {"ref": "big", "minimumSelectorVersion": 18}
    params.put("ModelManager_ActiveBundle", bundle, block=True)
    _migrate_model_bundle_slots(params)
    assert params.get("ModelManager_ActiveBundleChestnut") == bundle
    assert params.get("ModelManager_ActiveBundle") == bundle

  def test_noop_when_chestnut_slot_already_set(self):
    params = Params()
    params.put("ModelManager_ActiveBundle", {"ref": "small"}, block=True)
    params.put("ModelManager_ActiveBundleChestnut", {"ref": "big"}, block=True)
    _migrate_model_bundle_slots(params)
    assert params.get("ModelManager_ActiveBundleChestnut") == {"ref": "big"}

  def test_noop_when_no_selection(self):
    params = Params()
    _migrate_model_bundle_slots(params)
    assert params.get("ModelManager_ActiveBundleChestnut") is None


class TestTorqueControlTuneMigration(OpenpilotTestCase):
  def test_clears_seeded_v0(self):
    params = Params()
    params.put("TorqueControlTune", 0.0, block=True)
    _migrate_torque_control_tune(params)
    assert params.get("TorqueControlTune") is None
    assert params.get("TorqueControlTuneMigrated") == TORQUE_CONTROL_TUNE_MIGRATION_VERSION

  def test_keeps_v0_with_enforce_torque(self):
    params = Params()
    params.put_bool("EnforceTorqueControl", True, block=True)
    params.put("TorqueControlTune", 0.0, block=True)
    _migrate_torque_control_tune(params)
    assert params.get("TorqueControlTune") == 0.0
    assert params.get("TorqueControlTuneMigrated") == TORQUE_CONTROL_TUNE_MIGRATION_VERSION

  def test_keeps_v1(self):
    params = Params()
    params.put("TorqueControlTune", 1.0, block=True)
    _migrate_torque_control_tune(params)
    assert params.get("TorqueControlTune") == 1.0

  def test_v0_chosen_after_migration_stays(self):
    params = Params()
    _migrate_torque_control_tune(params)
    params.put("TorqueControlTune", 0.0, block=True)
    _migrate_torque_control_tune(params)
    assert params.get("TorqueControlTune") == 0.0


class TestLeadBrakeLiveMigration(OpenpilotTestCase):
  """FORK(LEAD-BRAKE): 'Brake Sooner for a Hard-Braking Car' goes live once, and is the driver's from then on."""
  MODE, DONE = "LeadBrakeAssistMode", "LeadBrakeAssistModeMigrated"

  def setUp(self):
    super().setUp()
    self.params = Params()
    for key in (self.MODE, self.DONE):
      self.params.remove(key)

  def boot(self):
    """manager_init's order: the migration, then every setting without a value gets its default."""
    run_migration(self.params)
    for key in (self.MODE, self.DONE):
      if self.params.get(key) is None:
        self.params.put(key, self.params.get_default_value(key), block=True)
    return self.params.get(self.MODE)

  def test_the_stored_old_default_becomes_live(self):
    self.params.put(self.MODE, 1, block=True)   # every device has it: manager wrote the default of its day
    assert self.boot() == 2
    assert self.params.get(self.DONE) == LEAD_BRAKE_LIVE_MIGRATION_VERSION

  def test_a_changed_default_alone_would_do_nothing(self):
    self.params.put(self.MODE, 1, block=True)
    with mock.patch.object(params_migration, "_migrate_lead_brake_live"):
      assert self.boot() == 1

  def test_switched_off_stays_off(self):
    self.params.put(self.MODE, 0, block=True)
    for _ in range(3):
      assert self.boot() == 0

  def test_a_later_choice_sticks(self):
    self.params.put(self.MODE, 1, block=True)
    self.boot()
    for choice in (1, 0, 2, 1):
      self.params.put(self.MODE, choice, block=True)
      for _ in range(2):
        assert self.boot() == choice

  def test_an_older_version_in_between_makes_shadow_live_again(self):
    # an older version deletes the marker at its start, as every key it does not know (Params::clearAll)
    for choice, back in ((1, 2), (0, 0), (2, 2)):
      self.boot()
      self.params.put(self.MODE, choice, block=True)
      assert self.boot() == choice
      self.params.remove(self.DONE)
      assert self.boot() == back, "the changelog tells the driver: Off before going back, not Shadow"

  def test_a_value_that_cannot_be_read_becomes_shadow_and_not_the_default(self):
    for raw in (b"", b"\x00", b"garbage", b"1.0", b"7"):
      for done in (False, True):
        with self.subTest(raw=raw, done=done):
          self.params.remove(self.DONE)
          if done:
            self.params.put(self.DONE, LEAD_BRAKE_LIVE_MIGRATION_VERSION, block=True)
          with open(self.params.get_param_path(self.MODE), "wb") as f:
            f.write(raw)
          for _ in range(2):
            assert self.boot() == 1

  def test_a_new_device_and_a_second_change_of_default(self):
    assert self.boot() == 2
    self.params.put(self.MODE, 1, block=True)   # Shadow chosen on the first day
    assert self.boot() == 1

  def test_cut_short_it_runs_again_and_never_stops_the_manager(self):
    self.params.put(self.MODE, 1, block=True)

    class Broken:
      def __init__(self, params, key):
        self.params, self.key = params, key

      def get(self, key, **kw):
        return self.params.get(key, **kw)

      def put(self, key, value, **kw):
        if key == self.key:
          raise OSError("no space left")
        self.params.put(key, value, **kw)
    _migrate_lead_brake_live(Broken(self.params, self.MODE))
    assert self.params.get(self.MODE) == 1 and self.params.get(self.DONE) is None, "neither written: the next start does it"
    _migrate_lead_brake_live(Broken(self.params, self.DONE))
    assert self.params.get(self.MODE) == 2 and self.params.get(self.DONE) is None
    assert self.boot() == 2 and self.params.get(self.DONE) == LEAD_BRAKE_LIVE_MIGRATION_VERSION
