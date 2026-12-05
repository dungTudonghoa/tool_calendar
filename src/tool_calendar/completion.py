"""Read-only title-level completion policy from human-rated Sheet rows."""
from __future__ import annotations

import re
from datetime import date
from typing import Any


def normalized_title(title: str) -> str:
    """Match titles conservatively, ignoring whitespace, case and SMART prefix."""
    value = re.sub(r"^\s*\[smart\]\s*", "", title, flags=re.IGNORECASE)
    return " ".join(value.split()).casefold()


def completed_titles(conn: Any, before: date) -> list[str]:
    """Only explicit 100% human Sheet ratings, strictly before proposed day."""
    rows = conn.execute(
        "SELECT title FROM sheet_rows WHERE day<? AND efficiency=1 "
        "ORDER BY day DESC, row_index DESC", (before.isoformat(),))
    found: dict[str, str] = {}
    for row in rows:
        title = str(row["title"]).strip()
        key = normalized_title(title)
        if key and key not in found:
            found[key] = title
    return list(found.values())


def is_completed(title: str, completed: list[str]) -> bool:
    return normalized_title(title) in {normalized_title(x) for x in completed}
