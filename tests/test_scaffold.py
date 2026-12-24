import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class MarketplaceTest(unittest.TestCase):
    def setUp(self):
        path = ROOT / ".claude-plugin" / "marketplace.json"
        self.assertTrue(path.is_file(), f"missing {path}")
        self.data = json.loads(path.read_text())

    def test_marketplace_has_name_owner_and_plugins(self):
        self.assertTrue(self.data["name"])
        self.assertTrue(self.data["owner"]["name"])
        self.assertTrue(self.data["plugins"])

    def test_plugin_source_is_inside_the_repository(self):
        for plugin in self.data["plugins"]:
            self.assertTrue(plugin["name"])
            self.assertTrue(plugin["description"])
            source = plugin["source"]
            self.assertIsInstance(source, str)
            self.assertTrue(source.startswith("./"), source)
            self.assertTrue((ROOT / source).is_dir(), source)

    def test_plugin_names_are_unique(self):
        names = [p["name"] for p in self.data["plugins"]]
        self.assertEqual(len(names), len(set(names)))


class ReadmeTest(unittest.TestCase):
    def test_readme_documents_both_install_paths(self):
        text = (ROOT / "README.md").read_text()
        self.assertIn("/plugin marketplace add gen0sec/skills", text)
        self.assertIn("~/.claude/skills", text)


if __name__ == "__main__":
    unittest.main()
