"""Settings from a .env file (git-ignored; see .env.example)."""

from __future__ import annotations

import os
from pathlib import Path


def load_env(path: Path = Path('.env')) -> None:
    """KEY=VALUE lines of a .env file into the environment; variables already set win. A ` #` ends the value
    (comments after a value, as in .env.example)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key and not key.startswith('#'):
            os.environ.setdefault(key.strip(), value.split(' #')[0].strip().strip('"\''))
