import unittest
import yaml
from automation.scripts.generate_clashmi import convert, ROOT, PARTY


class ClashMiTests(unittest.TestCase):
    def setUp(self):
        self.source = yaml.safe_load((ROOT / "multi-platform-yaml-automation" / PARTY).read_bytes())

    def test_only_provider_key_changes(self):
        output = convert(self.source)
        self.source["rule-providers"] = self.source.pop("rule-providers!")
        self.assertEqual(self.source, output)
        self.assertNotIn("proxies", output)
        self.assertNotIn("proxy-providers", output)

    def test_missing_provider(self):
        self.source["rule-providers!"].clear()
        with self.assertRaises(ValueError):
            convert(self.source)

    def test_unexpected_fields(self):
        self.source["mode"] = "global"
        with self.assertRaises(ValueError):
            convert(self.source)
