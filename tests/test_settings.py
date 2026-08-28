import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from homelab_captive_portal.settings import Settings


class SettingsTests(unittest.TestCase):
    def write_json(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_credentials_are_loaded_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            credentials = root / "credentials.json"
            self.write_json(config, {
                "credentials_path": str(credentials),
                "public_url": "https://portal.example.com",
            })
            self.write_json(credentials, {"fritz_password": "private"})

            settings = Settings.load(root)

            self.assertEqual("https://portal.example.com", settings["public_url"])
            self.assertEqual("private", settings["fritz_password"])

    def test_sensitive_values_in_config_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_json(root / "config.json", {"github_token": "misplaced"})

            with self.assertRaises(ValueError):
                Settings.load(root)

    def test_credentials_path_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external = root / "private.json"
            self.write_json(root / "config.json", {"public_url": "https://example.com"})
            self.write_json(external, {"homelab_pass": "private"})

            with patch.dict(os.environ, {"HOMELAB_PORTAL_CREDENTIALS": str(external)}):
                settings = Settings.load(root)

            self.assertEqual("private", settings["homelab_pass"])


if __name__ == "__main__":
    unittest.main()
