"""Atomic, owner-only writes of local OAuth tokens and personal state."""
from __future__ import annotations

import os
import secrets
from pathlib import Path


def write_private_text(path: Path, value: str) -> None:
    """Create with 0600 immediately, then replace atomically."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_name("." + path.name + "." + secrets.token_hex(8) + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(value)
        os.replace(temp, path)
        os.chmod(path, 0o600)
    finally:
        temp.unlink(missing_ok=True)
