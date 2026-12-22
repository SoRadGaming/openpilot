"""
FORK(MODELS): the selected driving model dropped by an update is said on the offroad screen until a model is picked again.
"""
import asyncio

from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.selfdrived.alertmanager import OFFROAD_ALERTS
from openpilot.sunnypilot.models import helpers
from openpilot.sunnypilot.models.helpers import ACTIVE_BUNDLE_KEYS, REQUIRED_JSON_VERSION, validate_active_bundles
from openpilot.sunnypilot.models.manager import ModelManagerSP

ALERT = "Offroad_DrivingModelReset"
KEY = ACTIVE_BUNDLE_KEYS["qcom"]
OLD = {"index": 1, "internalName": "OLDV1", "displayName": "Old V1", "ref": "old", "minimumSelectorVersion": REQUIRED_JSON_VERSION - 2}


class TestModelResetAlert(OpenpilotTestCase):
  def setup_method(self):
    self.params = Params()
    helpers._LAST_VALIDATED_RAW.clear()
    for key in (ALERT, *ACTIVE_BUNDLE_KEYS.values()):
      self.params.remove(key)

  def _reset(self):
    self.params.put(KEY, OLD, block=True)
    validate_active_bundles(self.params, {"qcom": [], "chestnut": []})   # no network yet: the version alone decides
    assert self.params.get(KEY) is None

  def test_an_incompatible_model_is_named(self):
    self._reset()
    alert = self.params.get(ALERT)
    assert alert is not None and alert["extra"] == "Old V1"
    assert "%1" in OFFROAD_ALERTS[ALERT]["text"]
    validate_active_bundles(self.params, {"qcom": [], "chestnut": []})
    assert self.params.get(ALERT) is not None, "still up on the next pass"

  def test_nothing_selected_says_nothing(self):
    validate_active_bundles(self.params, {"qcom": [], "chestnut": []})
    assert self.params.get(ALERT) is None

  def test_the_unused_hardwares_slot_says_nothing(self):
    """params_migration copies the small model's bundle into the chestnut slot: without the hardware its reset is silent."""
    self.params.put(ACTIVE_BUNDLE_KEYS["chestnut"], OLD, block=True)
    validate_active_bundles(self.params, {"qcom": [], "chestnut": []})
    assert self.params.get(ACTIVE_BUNDLE_KEYS["chestnut"]) is None and self.params.get(ALERT) is None

  def test_a_finished_download_clears_it(self):
    self._reset()
    manager = ModelManagerSP()
    manager.params.put("ModelManager_DownloadRef", "new", block=True)
    bundle = helpers.custom.ModelManagerSP.ModelBundle(ref="new", internalName="NEW", minimumSelectorVersion=REQUIRED_JSON_VERSION)
    asyncio.run(manager._download_bundle(bundle, helpers.CUSTOM_MODEL_PATH, "qcom"))
    assert self.params.get(KEY)["ref"] == "new" and self.params.get(ALERT) is None

  def test_selecting_the_default_clears_it(self):
    self._reset()
    from openpilot.selfdrive.ui.sunnypilot.mici.layouts.models import ModelsLayoutMici
    page = ModelsLayoutMici.__new__(ModelsLayoutMici)
    page._pop_to_main = lambda: None
    page._select_default("qcom")
    assert self.params.get(ALERT) is None
