"""Owner-entered monthly goals: a private, local-only source for daily suggestions."""
from __future__ import annotations

import re
from datetime import date

from .database import connect, now_iso

MAX_MONTHLY_GOALS = 30
MAX_GOAL_CHARS = 180


def validate_month(month: str) -> str:
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("Tháng cần đúng định dạng YYYY-MM.")
    date.fromisoformat(month + "-01")
    return month


def list_monthly_goals(month: str) -> list[str]:
    validate_month(month)
    with connect() as conn:
        return [r["title"] for r in conn.execute(
            "SELECT title FROM monthly_goals WHERE month=? ORDER BY position",
            (month,))]


def save_monthly_goals(month: str, items: list[str]) -> list[str]:
    validate_month(month)
    if len(items) > MAX_MONTHLY_GOALS:
        raise ValueError("Mỗi tháng tối đa 30 mục tiêu.")
    clean: list[str] = []
    seen: set[str] = set()
    for item in items:
        title = item.strip()
        if (not title or len(title) > MAX_GOAL_CHARS
                or any(ord(ch) < 32 for ch in title)):
            raise ValueError("Mỗi mục tiêu phải là một dòng, dài 1–180 ký tự.")
        key = title.casefold()
        if key in seen:
            raise ValueError("Danh sách có mục tiêu trùng lặp.")
        seen.add(key)
        clean.append(title)
    with connect() as conn:
        conn.execute("DELETE FROM monthly_goals WHERE month=?", (month,))
        conn.executemany(
            "INSERT INTO monthly_goals(month,position,title,updated_at) VALUES(?,?,?,?)",
            [(month, i, title, now_iso()) for i, title in enumerate(clean)])
    return clean
