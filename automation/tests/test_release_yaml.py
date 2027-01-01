"""Regression checks for release decisions, independent of remote rule sources."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from automation.scripts.release_yaml import ASSETS, LOCAL, PLACEHOLDER, fingerprint


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        self.generated = self.root / "generated"
        self.generated.mkdir()
        self.fixed = self.generated / "custom-cn.list"
        self.prefix = LOCAL + "generated/"
        self.config = {
            "proxy-providers": {"Airport": {"url": PLACEHOLDER}},
            "proxy-groups": [{"name": "A", "type": "select", "proxies": ["DIRECT", "B"]},
                             {"name": "B", "type": "select", "proxies": ["DIRECT"]}],
            "rule-providers": {"custom-cn": {"url": self.prefix + self.fixed.name}},
            "rules": ["RULE-SET,custom-cn,A", "MATCH,B"],
        }
        for name in ASSETS:
            self.write(name)
        self.before = fingerprint(self.src)

    def write(self, name):
        (self.src / name).write_text(yaml.safe_dump(self.config), encoding="utf-8")

    def test_list_only_and_legacy_release(self):
        for digit in "12":
            path = self.generated / (digit * 24 + ".list")
            self.fixed.write_text("DOMAIN,example" + digit + ".org\n")
            path.write_text("# snapshot\n" + self.fixed.read_text())
            self.config["rule-providers"]["custom-cn"]["url"] = self.prefix + path.name
            self.write(ASSETS[0])
            output = self.root / "assets"
            self.assertEqual(fingerprint(self.src, output), self.before)
            self.assertIn(self.prefix + self.fixed.name, (output / ASSETS[0]).read_text())
            self.assertEqual(fingerprint(output), self.before)
        self.fixed.write_text("DOMAIN,stale.org\n")
        with self.assertRaises(ValueError):
            fingerprint(self.src, output)

    def test_structural_changes(self):
        for name in ASSETS:
            for change in (
                lambda c: c["proxy-groups"].reverse(),
                lambda c: c["proxy-groups"][0]["proxies"].reverse(),
                lambda c: c["proxy-groups"].append({"name": "C"}),
                lambda c: c["rule-providers"].update(new={"url": LOCAL + "generated/new.list"}),
                lambda c: c["rules"].reverse(),
                lambda c: c["rules"].__setitem__(1, "MATCH,A"),
                lambda c: c.update(mode="global"),
            ):
                original = (self.src / name).read_bytes()
                self.config = yaml.safe_load(original)
                change(self.config)
                self.write(name)
                self.assertNotEqual(fingerprint(self.src), self.before)
                (self.src / name).write_bytes(original)

    def test_private_asset_rejected(self):
        self.config["proxy-providers"]["Airport"]["url"] = "https://example.org/"
        self.write(ASSETS[1])
        with self.assertRaises(ValueError):
            fingerprint(self.src)
