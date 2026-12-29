import re
import unittest
from collections import Counter
from automation.scripts import generate_shadowrocket as sr


class Shadowrocket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups, cls.rules = sr.core.read_ini(sr.core.INI)
        cls.files = sr.build(read=lambda u: sr.core.source_bytes(u) if u.startswith(
            sr.core.LOCAL) else b"DOMAIN,example.org\n")
        cls.text = cls.files[sr.CONF]

    def test_order(self):
        groups = self.text.split("[Proxy Group]\n")[1].split("\n\n")[0].splitlines()
        self.assertEqual([g.split(" = ")[0] for g in groups],
                         [v.split("\x60")[0] for _, v in self.groups])
        rules = self.text.split("[Rule]\n")[1].splitlines()
        self.assertEqual([r.split(",")[-1] for r in rules],
                         [v.split(",")[0] for _, v in self.rules])
        self.assertTrue(rules[-1].startswith("FINAL,"))
        self.assertNotIn("[Proxy]", self.text)
        self.assertNotIn("subscription.invalid", self.text)

    def test_custom_rules(self):
        expected = Counter()
        actual = Counter()
        for _, rule in self.rules:
            url = rule.split(",", 1)[1]
            if url.startswith("[]"):
                continue
            url = sr.core.public_source(url)
            if url.startswith(sr.core.LOCAL):
                expected.update(sr.convert(sr.core.source_bytes(url))[0])
        for path, data in self.files.items():
            if path.startswith(sr.FOLDER):
                actual.update(data.splitlines()[1:])
        self.assertEqual(expected, actual)

    def test_filter(self):
        pattern = sr.group_line({"name":"Test", "type":"url-test", "use":["Airport"],
                                 "url":"https://example.org", "interval":300,
                                 "tolerance":50, "filter":"(香港|HK)", "exclude-filter":"(IEPL|2倍)"})
        self.assertIn("interval=300,tolerance=50", pattern)
        rx = re.compile(pattern.split("policy-regex-filter=")[1])
        self.assertTrue(rx.search("HK 1x"))
        for name in ("IEPL 香港", "HK 2倍", "Japan"):
            self.assertFalse(rx.search(name))

    def test_exceptions(self):
        rows, changed = sr.convert(b"IP-CIDR6,::1/128,no-resolve\nPROCESS-NAME,com.spotify.music")
        self.assertTrue(changed)
        self.assertEqual(rows[0], "IP-CIDR,::1/128,no-resolve")
        self.assertTrue(rows[1].startswith("# Android only:"))

    def test_reject(self):
        for data in (b"PROCESS-NAME,new", b"UNKNOWN,x", b"DOMAIN,x,DIRECT", b"IP-CIDR,bad"):
            with self.assertRaises(ValueError):
                sr.convert(data)

    def test_direct_option_preserves_order(self):
        for name in ("Ⓜ️ 微软服务", "🍎 苹果服务"):
            group = {"name": name, "type": "select", "proxies": ["first", "second"]}
            expected = name + " = select,first,second,DIRECT,select=0"
            self.assertEqual(sr.group_line(group), expected)
            group["proxies"].append("DIRECT")
            self.assertEqual(sr.group_line(group), expected)
        self.assertNotIn("DIRECT", sr.group_line(dict(group, name="Other", proxies=["first"])))

    def test_auto_mixed_case(self):
        g = {"name": "♻️ 自动选择", "type": "url-test", "use": ["Airport"],
             "filter": "(香港|HK|Hong Kong)", "exclude-filter": "(IEPL|2x|emby)"}
        line = sr.group_line(g)
        self.assertNotIn("hidden=1", line)
        rx = re.compile(line.split("policy-regex-filter=")[1])
        for label in ("香港 1x", "hk 01", "HONG KONG 03"):
            self.assertTrue(rx.search(label))
        for label in ("HK 2X", "HK iepl", "Emby 香港", "Singapore"):
            self.assertFalse(rx.search(label))
