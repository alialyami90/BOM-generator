"""The app's own settings: ``settings.json`` in the app home, beside the recent-projects list.

What the engineer chose for the app itself (the theme, a dismissed library banner). Never a
project file, and nothing a build reads.
"""

import json
import os
from pathlib import Path
from typing import Any

SETTINGS_FILE = "settings.json"


def read(app_home: Path) -> dict[str, Any]:
    """Every setting; nothing when the file is missing or cannot be read as an object."""
    try:
        settings = json.loads((app_home / SETTINGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return settings if isinstance(settings, dict) else {}


def write(app_home: Path, key: str, value: Any) -> None:
    """Set one setting and keep the others; the file is replaced in one step."""
    settings = read(app_home) | {key: value}
    file = app_home / SETTINGS_FILE
    partial = file.with_name(f".{file.name}.partial")
    app_home.mkdir(parents=True, exist_ok=True)
    partial.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    os.replace(partial, file)
