"""Runtime configuration. Reads API keys from code/.env or the environment, case-insensitively.

Key values are never printed, logged, traced or written anywhere; only presence is reported.
"""
from __future__ import annotations

import os
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
KEY_NAMES = ("groq_api_key", "gemini_api_key", "github_api_key")


def _read_dotenv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip().lower()
        v = v.strip().strip('"').strip("'")
        if v:
            out[k] = v
    return out


def load_keys(env_path: Path | None = None) -> dict[str, str]:
    """Return {lowercase_name: value} for known keys. Environment overrides .env."""
    keys = {k: v for k, v in _read_dotenv(env_path or CODE_DIR / ".env").items() if k in KEY_NAMES}
    for name, value in os.environ.items():
        if name.lower() in KEY_NAMES and value.strip():
            keys[name.lower()] = value.strip()
    return keys


def key_presence() -> dict[str, bool]:
    keys = load_keys()
    return {k: k in keys for k in KEY_NAMES}


if __name__ == "__main__":
    print(key_presence())
