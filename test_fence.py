import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from fence import scan


class Checks(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def check(self, name, data, allowed=()):
        (self.root / name).write_text(data, encoding="utf8")
        return scan(self.root, allowed)

    def test_demo(self):
        r = scan(Path(__file__).parent / "demo", ["openai"])
        self.assertCountEqual([i["rule"] for i in r["findings"]], ["SDK","SDK","BIND","CORS"])

    def test_private(self):
        r = self.check(".env", "SECRET=canary\nOLLAMA_ORIGINS=https://*.canary")
        self.assertNotIn("canary", json.dumps(r))
        self.assertEqual(len(r["findings"]), 1)

    def test_loopback(self):
        self.assertFalse(self.check(".env", 'export OLLAMA_HOST="[::1]:11434"')["findings"])

    def test_ipv6(self):
        self.assertEqual(self.check(".env", "OLLAMA_HOST=[::]:11434")["findings"][0]["level"], "high")

    def test_bad_json(self):
        self.assertEqual(self.check("package.json", "{")["incomplete"], ["package.json"])

    def test_normalization(self):
        r = self.check("requirements.txt", "Google_GenAI>=1\n# openai", ["google-genai"])
        self.assertTrue(r["inventory"][0]["approved"])
        self.assertFalse(r["findings"])

    def test_vendor(self):
        (self.root / "node_modules").mkdir()
        self.assertEqual(self.check("node_modules/package.json", "{}")["checked"], 0)

    def test_scoped(self):
        r = self.check("package.json", '{"devDependencies":{"@anthropic-ai/sdk":"*"}}')
        self.assertEqual(r["inventory"][0]["tool"], "Anthropic")
