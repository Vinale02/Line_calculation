"""Application settings and paths.

Single source of truth is ``config.json`` next to the app:

* in development — the repository root;
* frozen (PyInstaller) — the directory that contains the executable.

Relative paths resolve against that directory, so the whole folder (exe,
template, registry, output) can be moved or copied as-is. Every value can be
overridden by an environment variable (``PORT``, ``REGISTRY_PATH``, …), which
is handy for local runs against a fixture.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ENV_PREFIX = "KONECHNAYA_"

DEFAULTS = {
    "host": "127.0.0.1",
    "port": 8000,
    "template_path": "Конечная таблица.xlsm",
    "registry_path": "data/test_registry.xlsx",
    "spravochnik_path": "data/spravochnik.json",
    "output_dir": "output",
    "link_target": "",
}


def app_dir() -> Path:
    """Directory that holds config.json, the template and output/."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def bundle_dir() -> Path:
    """Bundled read-only resources (templates/, static/)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", str(app_dir())))
    return app_dir()


def _env(key: str) -> str | None:
    value = os.environ.get(ENV_PREFIX + key.lower())
    if value is None and key in ("host", "port"):
        value = os.environ.get(key.upper())
    return value or None


def load_config() -> dict:
    path = Path(os.environ.get(ENV_PREFIX + "CONFIG") or app_dir() / "config.json")
    data = dict(DEFAULTS)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"config.json: {exc}", file=sys.stderr)
    for key in DEFAULTS:
        env = _env(key)
        if env is not None:
            data[key] = env
    return data


_WIN_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")


def resolve_path(value: str) -> str:
    """Absolute path, or resolved relative to the app directory.

    Windows drive paths (``V:\\…``, ``C:/…``) are absolute on their own even when
    the app runs on Linux/macOS, so they are returned as-is rather than glued to
    the app directory.
    """
    value = value.strip()
    if _WIN_ABSOLUTE.match(value):
        return value
    path = Path(value)
    return str(path if path.is_absolute() else app_dir() / path)


def to_file_url(path: str) -> str:
    """Excel-style file: URL for an external workbook reference."""
    if path.startswith("file:"):
        return path
    if path.startswith("\\\\"):
        return "file://" + path.strip("\\").replace("\\", "/")
    if path.startswith("/"):
        return "file://" + path.replace(" ", "%20")
    return "file:///" + path.replace("\\", "/").replace(" ", "%20")


_config = load_config()

HOST: str = _config["host"]
PORT: int = int(_config["port"])
TEMPLATE_PATH: str = resolve_path(_config["template_path"])
REGISTRY_PATH: str = resolve_path(_config["registry_path"])
SPRAVOCHNIK_PATH: str = resolve_path(_config["spravochnik_path"])
OUTPUT_DIR: str = resolve_path(_config["output_dir"])
GENERATED_DIR: str = str(Path(OUTPUT_DIR, "generated"))

_link = str(_config.get("link_target") or "").strip()
LINK_TARGET: str = _link if _link else REGISTRY_PATH
LINK_TARGET_URL: str = to_file_url(LINK_TARGET)
