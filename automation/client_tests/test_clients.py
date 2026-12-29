import re
import unittest
import yaml

from automation.scripts import generate_clients as c
from automation.scripts import generate_yaml as g


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.base = yaml.safe_load((g.ROOT / "automation/templates/base.yaml").read_bytes())
        self.urls = {k: g.public_source(v["url"]) for k, v in self.base["rule-providers"].items()}
        self.ini = g.ROOT / "automation/tests/baseline.ini"

    def fixture(self, updates=None):
        def read(url):
            if updates and url in updates:
                return updates[url]
            if url.startswith(g.LOCAL):
                return g.source_bytes(url)
            return b"DOMAIN,example.org\n"
        return c.build(read, self.ini)

    def test_order_privacy_and_timers(self):
        profiles, fixed, probe = self.fixture()
        self.assertEqual(set(fixed), set(c.FILES))
        self.assertNotIn("mixed-port", profiles[c.ANDROID])
        for doc in profiles.values():
            self.assertEqual(doc["rules"], self.base["rules"])
            self.assertEqual(doc["proxy-groups"], self.base["proxy-groups"])
            self.assertFalse(doc["allow-lan"])
            airport = doc["proxy-providers"]["Airport"]
            self.assertEqual(airport["interval"], 3600)
            self.assertEqual(airport["url"], g.PLACEHOLDER)
            for key, source in doc["rule-providers"].items():
                self.assertEqual(source["interval"], 86400)
                if key in fixed:
                    self.assertEqual(source["url"], g.LOCAL + "generated/" + c.FILES[key] + ".list")
                    self.assertEqual(c.active(fixed[key]), probe["rule-providers"][key]["payload"])

    def test_original_entries_in_order(self):
        _, fixed, _ = self.fixture()
        for key, data in fixed.items():
            rows = [r for r in c.active(g.source_bytes(self.urls[key])) if not r.startswith("USER-AGENT,")]
            self.assertEqual(c.active(data), rows or [c.EMPTY])

    def test_stable_after_edits_and_empty_taiwan(self):
        url = self.urls["taiwan"]
        old, fixed, _ = self.fixture({url: b"# empty"})
        self.assertEqual(c.active(fixed["taiwan"]), [c.EMPTY])
        for s in ("", "a", "example.org"):
            self.assertIsNone(re.search(c.EMPTY.split(",")[1], s))
        data = b"DOMAIN-SUFFIX,tw.example\n" * 2
        new, changed, _ = self.fixture({url: data})
        self.assertEqual(old, new)
        self.assertEqual(changed["taiwan"], data)

    def test_unsupported_entries_fail_closed(self):
        for row in (b"USER-AGENT,new*", b"UNKNOWN,x", b"URL-REGEX,xxx"):
            with self.assertRaises(g.ConfigError):
                self.fixture({self.urls["meta"]: row})
