"""Application paths and constants."""
import os
import sys
from pathlib import Path

APP_NAME = "LeadPulse"
APP_TITLE = "LeadPulse"
APP_VERSION = "v0.2.0 beta"
APP_TAGLINE = "Check your leads are still alive"
REPO_URL = "https://github.com/4bdulllahh/LeadPulse"


def _app_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


DATA_DIR = _app_data_dir()
DB_PATH = DATA_DIR / "leadpulse.db"
LOGS_DIR = DATA_DIR / "logs"


def ensure_dirs() -> None:
    for d in (DATA_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def resource_path(relative: str) -> Path:
    """Resolve a bundled resource, working both from source and from a PyInstaller build."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return Path(__file__).resolve().parent.parent / relative
