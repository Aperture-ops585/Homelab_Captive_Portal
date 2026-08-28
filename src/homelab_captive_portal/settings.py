"""Load non-secret settings and private credentials from separate files."""

import json
import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import MappingProxyType


SENSITIVE_KEYS = {
    "auth_client_secret",
    "fritz_password",
    "fritz_user",
    "github_token",
    "homelab_pass",
    "homelab_ssid",
    "matrix_shared_secret",
    "ntfy_token",
}


class Settings(Mapping):
    def __init__(self, values, config_path, credentials_path):
        self._values = MappingProxyType(values)
        self.config_path = config_path
        self.credentials_path = credentials_path

    def __getitem__(self, key):
        return self._values[key]

    def __iter__(self) -> Iterator:
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    @classmethod
    def load(cls, project_root):
        project_root = Path(project_root)
        config_path = Path(
            os.environ.get("HOMELAB_PORTAL_CONFIG")
            or project_root / "config.json"
        ).expanduser()
        config = _load_json(config_path)

        misplaced = SENSITIVE_KEYS.intersection(config)
        if misplaced:
            names = ", ".join(sorted(misplaced))
            raise ValueError(f"Move sensitive settings to credentials.json: {names}")

        credentials_path = Path(
            os.environ.get("HOMELAB_PORTAL_CREDENTIALS")
            or config.get("credentials_path", project_root / "credentials.json")
        ).expanduser()
        credentials = _load_json(credentials_path)
        values = {**config, **credentials}
        return cls(values, config_path, credentials_path)


def _load_json(path):
    with open(path, "r", encoding="utf-8") as source:
        value = json.load(source)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value
