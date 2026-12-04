"""Local goal storage. OAuth credentials and tokens are never stored here."""
from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from .core import Goal

DEFAULT_PATH = Path(os.environ.get("TOOL_CALENDAR_DATA", "data/goals.json"))


def load_goals(path: Path = DEFAULT_PATH) -> list[Goal]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Danh sách goals phải là một mảng JSON.")
    return [Goal.from_dict(item) for item in payload]


def save_goals(goals: list[Goal], path: Path = DEFAULT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps([g.to_dict() for g in goals], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def new_goal(title: str, outcome: str, minutes: int, priority: int, deadline: str = "") -> Goal:
    return Goal(id=uuid4().hex[:12], title=title.strip(), outcome=outcome.strip(),
                estimated_minutes=minutes, priority=priority, deadline=deadline)
