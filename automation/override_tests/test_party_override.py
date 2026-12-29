import unittest
from copy import deepcopy
import yaml
from automation.scripts import generate_party_override as app


class PartyOverrideTests(unittest.TestCase):
    def setUp(self):
        self.profile = yaml.safe_load((app.ROOT / "multi-platform-yaml-automation" / app.DESKTOP).read_bytes())

    def test_no_airport_or_device_settings(self):
        original = deepcopy(self.profile)
        patch = app.build_override(self.profile)
        self.assertEqual(set(patch), {"proxy-groups", "rules", "rule-providers!"})
        self.assertNotIn("subscription.invalid", str(patch))
        self.assertEqual(self.profile, original)

    def test_preserve_routes_and_choices(self):
        patch = app.build_override(self.profile)
        self.assertEqual(patch["rules"], self.profile["rules"])
        self.assertEqual(patch["rule-providers!"], self.profile["rule-providers"])
        for group in patch["proxy-groups"]:
            if group.pop("include-all-proxies", False):
                group["use"] = ["Airport"]
        self.assertEqual(patch["proxy-groups"], self.profile["proxy-groups"])

    def test_reject_unknown_provider(self):
        self.profile["proxy-groups"][0]["use"] = ["unknown"]
        with self.assertRaises(app.ConfigError):
            app.build_override(self.profile)
