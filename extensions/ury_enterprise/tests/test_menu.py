import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class ValidationError(Exception):
    pass


class PermissionError(Exception):
    pass


class Doc(dict):
    def __init__(self, *args, allowed=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowed = allowed
        self.saved = False

    def check_permission(self, action):
        if not self.allowed:
            raise PermissionError(action)

    def append(self, field, value):
        self[field].append(Doc(value))

    def save(self):
        self.saved = True


def load_api():
    frappe = types.ModuleType("frappe")
    frappe._ = lambda value: value
    frappe.ValidationError = ValidationError
    frappe.PermissionError = PermissionError
    frappe.session = types.SimpleNamespace(user="manager")
    frappe.whitelist = lambda **kwargs: lambda function: function

    def throw(message, exception=ValidationError):
        raise exception(message)

    frappe.throw = throw
    utils = types.ModuleType("ury.ury.report_api.utils")
    utils.require_manager = Mock()
    utils.user_has_branch_access = Mock(return_value=True)
    spec = importlib.util.spec_from_file_location(
        "enterprise_menu_test", Path(__file__).parents[1] / "ury_enterprise/api/menu.py"
    )
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"frappe": frappe, "ury.ury.report_api.utils": utils}):
        spec.loader.exec_module(module)
    return module, frappe, utils


class MenuSyncTest(unittest.TestCase):
    def setUp(self):
        self.api, self.frappe, self.utils = load_api()
        self.source = Doc(
            branch="A",
            items=[
                Doc(item="SOUP", item_name="Soup", course="Starters", course_icon="soup", rate=10, disabled=0),
                Doc(item="RICE", item_name="Rice", course="Mains", course_icon="", rate=20, disabled=0),
            ],
        )
        self.target = Doc(
            branch="B",
            items=[
                Doc(item="SOUP", item_name="Old soup", course="Old", course_icon="", rate=15, disabled=1),
                Doc(item="LOCAL", item_name="Local item", rate=30, disabled=0),
            ],
        )
        self.documents = {
            ("URY Menu", "source"): self.source,
            ("URY Menu", "target"): self.target,
            ("Branch", "A"): Doc(company="Company"),
            ("Branch", "B"): Doc(company="Company"),
            ("Company", "Company"): Doc(),
        }
        self.frappe.get_doc = lambda doctype, name: self.documents[(doctype, name)]

    def test_sync_preserves_branch_prices_availability_and_local_items(self):
        result = self.api.sync_menu("source", "target")
        self.assertEqual(result, {"added": 1, "updated": 1, "unchanged": 0})
        soup, local, rice = self.target["items"]
        self.assertEqual((soup["item_name"], soup["course"], soup["course_icon"]), ("Soup", "Starters", "soup"))
        self.assertEqual((soup["rate"], soup["disabled"]), (15, 1))
        self.assertEqual((local["item"], local["rate"], local["disabled"]), ("LOCAL", 30, 0))
        self.assertEqual((rice["item"], rice["rate"], rice["disabled"]), ("RICE", 20, 1))
        self.assertTrue(self.target.saved)
        self.utils.require_manager.assert_called_once()

    def test_repeated_sync_does_not_save_or_override_local_settings(self):
        self.api.sync_menu("source", "target")
        self.target["items"][2].update({"rate": 25, "disabled": 0})
        self.target.saved = False
        result = self.api.sync_menu("source", "target")
        self.assertEqual(result, {"added": 0, "updated": 0, "unchanged": 2})
        self.assertEqual((self.target["items"][2]["rate"], self.target["items"][2]["disabled"]), (25, 0))
        self.assertFalse(self.target.saved)

    def test_cross_company_is_rejected_before_save(self):
        self.documents[("Branch", "B")]["company"] = "Other"
        with self.assertRaises(ValidationError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)
        self.assertEqual(len(self.target["items"]), 2)

    def test_missing_branch_access_is_rejected(self):
        self.utils.user_has_branch_access.side_effect = lambda user, branch: branch != "B"
        with self.assertRaises(PermissionError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)

    def test_menu_write_permission_is_required(self):
        self.target.allowed = False
        with self.assertRaises(PermissionError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)

    def test_manager_role_is_required(self):
        self.utils.require_manager.side_effect = PermissionError("manager required")
        with self.assertRaises(PermissionError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)

    def test_company_and_branch_read_permissions_are_required(self):
        for key in (("Branch", "A"), ("Company", "Company")):
            with self.subTest(key=key):
                self.documents[key].allowed = False
                with self.assertRaises(PermissionError):
                    self.api.sync_menu("source", "target")
                self.assertFalse(self.target.saved)
                self.documents[key].allowed = True

    def test_save_errors_are_not_reported_as_success(self):
        self.target.save = Mock(side_effect=RuntimeError("save failed"))
        with self.assertRaisesRegex(RuntimeError, "save failed"):
            self.api.sync_menu("source", "target")

    def test_duplicate_items_are_rejected_before_changes(self):
        self.source["items"].append(Doc(item="SOUP"))
        with self.assertRaises(ValidationError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)
        self.assertEqual(self.target["items"][0]["course"], "Old")

    def test_duplicate_target_items_are_rejected_before_changes(self):
        self.target["items"].append(Doc(item="SOUP"))
        with self.assertRaises(ValidationError):
            self.api.sync_menu("source", "target")
        self.assertFalse(self.target.saved)
        self.assertEqual(self.target["items"][0]["course"], "Old")

    def test_empty_source_and_identical_menus_are_rejected(self):
        self.source["items"] = []
        with self.assertRaises(ValidationError):
            self.api.sync_menu("source", "target")
        with self.assertRaises(ValidationError):
            self.api.sync_menu("source", "source")
        self.assertFalse(self.target.saved)


if __name__ == "__main__":
    unittest.main()
