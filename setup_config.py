"""Read user-selected local paths; never download or start a model."""
from pathlib import Path
import json
import os

ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "data" / "setup-local.json"


def read_settings():
    try:
        value = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def local_setting(env, key):
    value = os.getenv(env) or read_settings().get(key)
    return value if isinstance(value, str) and value.strip() else None


def studio_port():
    port = int(os.getenv("H3_STUDIO_PORT", "18765"))
    if not 1024 <= port <= 65535:
        raise ValueError("H3_STUDIO_PORT must be in 1024–65535")
    return port
