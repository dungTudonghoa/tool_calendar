"""Load local private configuration for interactive CLI commands.

Explicit environment variables take precedence; no .env value is logged.
"""
from __future__ import annotations

import os
import re
from pathlib import Path


_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_local_env(path: Path | None = None) -> None:
    """Read simple KEY=VALUE entries without executing shell commands."""
    if path is None:
        project_file = Path(__file__).resolve().parents[2] / ".env"
        path = Path.cwd() / ".env"
        if not path.is_file():
            path = project_file
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not _KEY.fullmatch(key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("\"", "'"):
            value = value[1:-1]
        os.environ.setdefault(key, value)
