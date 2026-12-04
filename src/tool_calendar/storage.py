"""Goal persistence: SQLite by default, JSON-compatible explicit test paths."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from .core import Goal
from .database import connect, import_legacy_once, now_iso
from .private_files import write_private_text

DEFAULT_PATH = Path("data/goals.json")


def load_goals(path: Path = DEFAULT_PATH) -> list[Goal]:
    if path != DEFAULT_PATH:
        if not path.exists():
            return []
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("Danh sách goals phải là một mảng JSON.")
        return [Goal.from_dict(item) for item in payload]
    with connect() as conn:
        import_legacy_once(conn)
        rows = conn.execute("SELECT payload FROM goals ORDER BY updated_at, id").fetchall()
        return [Goal.from_dict(json.loads(row["payload"])) for row in rows]


def save_goals(goals: list[Goal], path: Path = DEFAULT_PATH) -> None:
    if path != DEFAULT_PATH:
        write_private_text(
            path, json.dumps([g.to_dict() for g in goals], ensure_ascii=False, indent=2) + "\n")
        return
    with connect() as conn:
        import_legacy_once(conn)
        ids = [g.id for g in goals]
        if ids:
            conn.execute(
                "DELETE FROM goals WHERE id NOT IN (" + ",".join("?" * len(ids)) + ")",
                ids,
            )
        else:
            conn.execute("DELETE FROM goals")
        for goal in goals:
            conn.execute("""INSERT INTO goals(id,payload,updated_at) VALUES(?,?,?)
                ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,
                updated_at=excluded.updated_at""",
                (goal.id, json.dumps(goal.to_dict(), ensure_ascii=False), now_iso()))


def new_goal(title: str, outcome: str, minutes: int, priority: int, deadline: str = "") -> Goal:
    return Goal(id=uuid4().hex[:12], title=title.strip(), outcome=outcome.strip(),
                estimated_minutes=minutes, priority=priority, deadline=deadline)
