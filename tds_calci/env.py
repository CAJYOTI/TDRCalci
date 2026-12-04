"""Project ki .env file padhta hai. Value kabhi print ya log nahi hoti."""

from __future__ import annotations

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def load_env_file(path: Path | None = None) -> list[str]:
    """Khaali placeholder skip hote hain; pehle se set environment variable jeet-ta hai."""
    env = path or ENV_FILE
    if not env.is_file():
        return []
    names = []
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if sep and key and value and not key.startswith("#") and not os.environ.get(key):
            os.environ[key] = value
            names.append(key)
    return names
