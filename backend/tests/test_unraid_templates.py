import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from backend.version import APP_VERSION


class UnraidTemplateChannelTests(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parents[2]
        self.stable_path = self.repo_root / "templates" / "collectabase.xml"
        self.beta_path = self.repo_root / "templates" / "collectabase-beta.xml"

    def _config_signature(self, template):
        return sorted(
            (
                entry.attrib.get("Type"),
                entry.attrib.get("Target"),
                entry.attrib.get("Default"),
                entry.attrib.get("Mode"),
                (entry.text or "").strip(),
            )
            for entry in template.findall("Config")
        )

    def test_stable_template_defaults_to_latest_and_documents_stable_channel(self):
        stable = ET.parse(self.stable_path).getroot()
        self.assertEqual(stable.findtext("Repository"), "ghcr.io/collerico/collectabase:latest")
        self.assertIn("stable", stable.findtext("Overview").lower())
        description = stable.findtext("Description")
        self.assertIn(f":{APP_VERSION}", description)
        self.assertIn("Advanced View", description)

    def test_beta_template_selects_rolling_channel_and_documents_exact_pins(self):
        self.assertTrue(self.beta_path.is_file(), "Beta template is missing")
        beta = ET.parse(self.beta_path).getroot()
        self.assertEqual(beta.findtext("Name"), "Collectabase Beta")
        self.assertEqual(beta.findtext("Repository"), "ghcr.io/collerico/collectabase:beta")
        self.assertIn("collectabase-beta.xml", beta.findtext("TemplateURL"))
        description = beta.findtext("Description")
        self.assertIn("Advanced View", description)
        self.assertIn("1.1.0-beta.1", description)
        self.assertIn("1.1.0-beta.2", description)
        self.assertIn("backup", description.lower())
        self.assertIn("same database", description.lower())

    def test_stable_and_beta_templates_keep_the_same_container_contract(self):
        self.assertTrue(self.beta_path.is_file(), "Beta template is missing")
        stable = ET.parse(self.stable_path).getroot()
        beta = ET.parse(self.beta_path).getroot()
        self.assertEqual(self._config_signature(stable), self._config_signature(beta))


if __name__ == "__main__":
    unittest.main()
