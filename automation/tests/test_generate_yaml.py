import io
from contextlib import redirect_stderr
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import yaml
import zstandard

from automation.scripts import generate_yaml as app


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.base = yaml.safe_load((app.ROOT / "automation/templates/base.yaml").read_text("utf-8-sig"))
        self.text = Path(__file__).with_name("baseline.ini").read_text("utf-8-sig")

    def generate(self, text, read_source=lambda _: b"DOMAIN-SUFFIX,example.org\n"):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.ini"
            path.write_text(text, encoding="utf-8")
            return app.generate(self.base, path, read_source)

    def test_baseline_order_defaults_and_runtime_fields(self):
        result = self.generate(self.text)
        self.assertEqual(result["rules"], self.base["rules"])
        self.assertEqual(list(result["rule-providers"]), list(self.base["rule-providers"]))
        self.assertEqual(result["proxy-groups"], self.base["proxy-groups"])
        for name in set(self.base) - {"rules", "rule-providers", "proxy-groups"}:
            self.assertEqual(result[name], self.base[name])
        self.assertEqual(result["proxy-providers"]["Airport"]["interval"], 3600)
        self.assertTrue(all(p["interval"] == 86400 for p in result["rule-providers"].values()))
        self.assertIn("/rule/Clash/Spotify/Spotify.list", result["rule-providers"]["spotify"]["url"])
        self.assertIn("/rule/Clash/OpenAI/OpenAI.list", result["rule-providers"]["openai"]["url"])

    def test_ini_edit_changes_default_without_reordering_groups(self):
        before = self.generate(self.text)
        updated = self.text.replace("[]REJECT\x60[]DIRECT", "[]DIRECT\x60[]REJECT", 1)
        self.assertNotEqual(self.text, updated)
        after = self.generate(updated)
        self.assertEqual([g["name"] for g in before["proxy-groups"]],
                         [g["name"] for g in after["proxy-groups"]])
        self.assertEqual(before["rules"], after["rules"])
        self.assertEqual(after["proxy-groups"][-2]["proxies"], ["DIRECT", "REJECT"])

    def test_native_filters_preserve_baseline_node_matching(self):
        group = self.generate(self.text)["proxy-groups"][1]
        matches = lambda name: bool(
            re.search(group["filter"], name) and not re.search(group["exclude-filter"], name)
        )
        for name in ("香港 1x", "HK 2a0", "Hong Kong", "🇭🇰"):
            with self.subTest(name=name):
                self.assertTrue(matches(name))
        for name in ("HK 2.0", "香港 IEPL", "香港 emby", "Tokyo"):
            with self.subTest(name=name):
                self.assertFalse(matches(name))

    def test_explicit_filters(self):
        group = app.parse_group(
            "new\x60select\x60[]DIRECT\x60filter=HK\x60exclude-filter=IEPL", {}, {"Airport": {}},
        )
        self.assertEqual(group["filter"], "HK")
        self.assertEqual(group["exclude-filter"], "IEPL")

    def test_invalid_reference_and_cycle(self):
        with self.assertRaisesRegex(app.ConfigError, "无效引用"):
            self.generate(self.text.replace("[]DIRECT", "[]missing", 1))
        with self.assertRaisesRegex(app.ConfigError, "循环引用"):
            self.generate(self.text.replace("[]DIRECT", "[]🚀 节点选择", 1))

    def test_unsupported_directives_and_regex_fail(self):
        with self.assertRaisesRegex(app.ConfigError, "不支持的指令"):
            self.generate(self.text + "\nunknown=true")
        with self.assertRaisesRegex(app.ConfigError, "无法安全转换"):
            self.generate(self.text.replace("(emby|🇭🇰 福利|0.1x)", "(?<=HK)xx", 1))

    def test_formats_from_content(self):
        examples = [
            (b"DOMAIN,a.example\n", ("classical", "text")),
            (b"payload:\n  - DOMAIN,a.example\n", ("classical", "yaml")),
            (b"payload:\n  - '+.example.org'\n", ("domain", "yaml")),
            (b"192.0.2.0/24\n2001:db8::/32\n", ("ipcidr", "text")),
        ]
        for data, expected in examples:
            with self.subTest(data=data):
                self.assertEqual(app.rule_format(data, "file.list"), expected)

    def test_mrs_behavior_from_binary_header(self):
        for kind, behavior in enumerate(("domain", "ipcidr")):
            with self.subTest(behavior=behavior):
                header = b"MRS\x01" + bytes([kind]) + (1).to_bytes(8, "big")
                payload = zstandard.ZstdCompressor().compress(header)
                self.assertEqual(app.rule_format(payload, "file.mrs"), (behavior, "mrs"))
        with self.assertRaisesRegex(app.ConfigError, "MRS"):
            app.rule_format(b"not a rule set", "file.mrs")

    def test_github_raw_and_secret_url(self):
        self.assertEqual(
            app.public_source("https://github.com/owner/repo/blob/main/a%20b.list"),
            "https://raw.githubusercontent.com/owner/repo/main/a%20b.list",
        )
        with self.assertRaisesRegex(app.ConfigError, "无凭据"):
            app.public_source("https://github.com/owner/repo/blob/main/a.list?token=secret")

    def test_unsupported_source_is_a_hard_error(self):
        for rule_type in ("USER-AGENT", "URL-REGEX"):
            with self.subTest(rule_type=rule_type):
                with self.assertRaisesRegex(app.ConfigError, f"源文件行 2.*{rule_type}"):
                    self.generate(self.text, lambda _: f"DOMAIN,a.test\n{rule_type},sample".encode())

    def test_template_with_subscription_is_rejected(self):
        self.base["proxy-providers"]["Airport"]["url"] = "https://example.org/private"
        with self.assertRaisesRegex(app.ConfigError, "占位 URL"):
            self.generate(self.text)

    def test_nested_credentials_and_wrong_interval(self):
        provider = self.base["proxy-providers"]["Airport"]
        provider["health-check"]["password"] = "private"
        with self.assertRaisesRegex(app.ConfigError, "敏感字段"):
            self.generate(self.text)
        del provider["health-check"]["password"]
        provider["interval"] = 600
        with self.assertRaisesRegex(app.ConfigError, "3600"):
            self.generate(self.text)

    def test_probe_and_public_config_are_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            probe, output = Path(folder) / "probe.yaml", Path(folder) / "public.yaml"
            args = ["generate", "--ini", str(Path(__file__).with_name("baseline.ini")),
                    "--probe", str(probe), "--output", str(output)]
            with patch("sys.argv", args), patch.object(
                app, "source_bytes", return_value=b"DOMAIN,example.org"
            ) as fetch:
                self.assertEqual(app.main(), 0)
            self.assertEqual(fetch.call_count, 25)
            for path, kind in [(probe, "inline"), (output, "http")]:
                doc = yaml.safe_load(path.read_bytes())
                self.assertTrue(all(p["type"] == kind for p in doc["rule-providers"].values()))

    def test_failure_keeps_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "existing.yaml"
            output.write_bytes(b"previous known-good version\n")
            with patch("sys.argv", ["generate_yaml", "--output", str(output)]):
                with patch.object(app, "generate", side_effect=app.ConfigError("test failure")):
                    with redirect_stderr(io.StringIO()):
                        self.assertEqual(app.main(), 1)
            self.assertEqual(output.read_bytes(), b"previous known-good version\n")



class CompatibilityTests(unittest.TestCase):
    def test_exact_upstream_exception_only(self):
        rows = f"DOMAIN-SUFFIX,before.test\n{app.AMAZON}\nDOMAIN-SUFFIX,after.test\n"
        url, clean = app.prepare_source(app.MEDIA, rows.encode(), {})
        self.assertEqual(url, app.MEDIA)
        self.assertEqual(clean.split(), [b"DOMAIN-SUFFIX,before.test", b"DOMAIN-SUFFIX,after.test"])
        for source, content in [(app.MEDIA + "x", rows), (app.MEDIA, rows + app.AMAZON),
                                (app.MEDIA, rows.replace("amazon", "changed"))]:
            with self.assertRaises(app.ConfigError):
                app.rule_format(app.prepare_source(source, content.encode(), {})[1], source)

    def test_known_ua_only(self):
        url = app.public_source(app.LOCAL + "MetaQuest.list")
        for extra in ("USER-AGENT,MetaQuest*", "USER-AGENT,other*", "UNSUPPORTED,x"):
            data = ("USER-AGENT,MetaQuest*\n" + extra).encode()
            with self.assertRaises(app.ConfigError):
                app.rule_format(app.prepare_source(url, data, {})[1], url)

    def test_taiwan_restores_at_same_position(self):
        base = yaml.safe_load((app.ROOT / "automation/templates/base.yaml").read_bytes())
        ini = Path(__file__).with_name("baseline.ini")
        taiwan = app.public_source(base["rule-providers"]["taiwan"]["url"])
        for extra in ("", "DOMAIN-SUFFIX,tw.example"):
            def fetch(url):
                if url == taiwan:
                    return ("USER-AGENT,台湾节点*\n" + extra).encode()
                return b"DOMAIN,example.org"
            doc = app.generate(base, ini, fetch)
            self.assertEqual(doc["proxy-groups"], base["proxy-groups"])
            self.assertEqual(doc["rules"], [r for r in base["rules"] if extra or ",taiwan," not in r])
            self.assertEqual("taiwan" in doc["rule-providers"], bool(extra))

    def test_order_and_duplicates(self):
        for name, ua in app.UA.items():
            rows = ["DOMAIN-SUFFIX,b.test", "DOMAIN-SUFFIX,a.test", "DOMAIN-SUFFIX,b.test"]
            data = "\n".join([rows[0], ua, *rows[1:]]).encode()
            artifacts = {}
            url, cleaned = app.prepare_source(app.public_source(app.LOCAL + name), data, artifacts)
            self.assertEqual(cleaned.decode().split(), rows)
            self.assertEqual(artifacts[url.removeprefix(app.LOCAL)], cleaned)


if __name__ == "__main__":
    unittest.main()
