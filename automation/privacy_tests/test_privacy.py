import base64
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from automation.scripts import privacy_scan as scan


class PrivacyTest(unittest.TestCase):
    def test_public(self):
        self.assertFalse(list(scan.inspect("release.yaml", b"url: https://subscription.invalid/replace-locally")))

    def test_private(self):
        for s in ["pass" + "word: dummy", "server" + ": 127.0.0.1",
                  "https://example.org/" + "link2/" + "abcdef", "secret" + ": 123",
                  "vmess" + "://" + "A"*50, "gh" + "p_" + "a"*36,
                  "https://example.org/" + "?" + "token" + "=dummy",
                  "https://example.org/" + "x"*42]:
            self.assertTrue(list(scan.inspect("demo.yaml", s.encode())))

    def test_encoded(self):
        data = base64.b64encode(("vless" + "://" + "x"*80).encode())
        self.assertTrue(list(scan.inspect("notes.md", data)))

    def test_filename(self):
        self.assertTrue(list(scan.inspect("SSFJN-CMFA (2).yaml", b"ok")))

    def test_index_not_worktree_and_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                subprocess.run(["git", *args], cwd=tmp, check=True, capture_output=True)
            git("init", "-q")
            file = Path(tmp) / "demo.md"
            marker = "synthetic-test-only"
            file.write_text("pass" + "word: " + marker)
            git("add", "demo.md")
            file.write_text("clean")
            def run():
                return subprocess.run([sys.executable, str(Path(scan.__file__).resolve())],
                                      cwd=tmp, capture_output=True, text=True)
            result = run()
            self.assertEqual(result.returncode, 1)
            self.assertIn("demo.md:1", result.stderr)
            self.assertNotIn(marker, result.stdout + result.stderr)
            git("add", "demo.md")
            self.assertEqual(run().returncode, 0)

    def test_page_guard(self):
        self.assertTrue(list(scan.inspect("_site/index.html", b"<html></html>")))
