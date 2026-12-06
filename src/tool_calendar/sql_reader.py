"""Bounded, read-only analytical queries for authorized local ChatGPT bridge use."""
from __future__ import annotations

import sqlite3
from datetime import date

from .database import db_path

SAFE_FUNCTIONS = {"count", "sum", "avg", "min", "max", "round", "nullif", "coalesce", "ifnull", "lower", "upper", "length", "substr", "date", "strftime", "trim", "abs"}

ALLOWED = {
    "calendar_events": {"calendar_id", "day", "event_id", "title", "description", "start_at", "end_at", "all_day"},
    "sheet_rows": {"day", "title", "planned_minutes", "efficiency", "effective_minutes", "lost_minutes"},
    "task_execution": {"day", "title", "category", "outcome", "planned_minutes"},
    "task_feedback": {"result", "todo_quality", "reason", "actual_minutes", "execution_id"},
}


def _authorize(action, table, column, db, origin):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and str(column).lower() in SAFE_FUNCTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and table in ALLOWED and (not column or column in ALLOWED[table]):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def query_readonly(sql: str, params: tuple = (), *, limit: int = 100) -> dict:
    """Execute one read-only SELECT in a private SQLite connection with strict quotas."""
    if not isinstance(sql, str) or len(sql) > 4000 or not 1 <= limit <= 200:
        raise ValueError("Truy vấn hoặc LIMIT không hợp lệ.")
    if not sql.lstrip().casefold().startswith(("select ", "with ", "select\n", "with\n")):
        raise ValueError("Chỉ cho phép SELECT/CTE chỉ đọc.")
    if not isinstance(params, (tuple, list)) or len(params) > 20:
        raise ValueError("Tham số truy vấn không hợp lệ.")
    uri = db_path().resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=2)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.set_authorizer(_authorize)
        budget = [0]

        def progress():
            budget[0] += 1
            return int(budget[0] > 1000)

        conn.set_progress_handler(progress, 1000)
        result = conn.execute(sql, tuple(params))
        rows = [dict(row) for row in result.fetchmany(limit + 1)]
        if sum(len(str(item)) for item in rows) > 65536:
            raise ValueError("Kết quả quá lớn, hãy thu hẹp truy vấn.")
        return {"rows": rows[:limit], "count": min(len(rows), limit),
                "truncated": len(rows) > limit, "limit": limit, "source": "local SQLite"}
    except sqlite3.Error as exc:
        raise ValueError("Truy vấn bị từ chối hoặc vượt giới hạn tài nguyên.") from exc
    finally:
        conn.close()


def task_history(start: date, end: date, limit: int = 100) -> dict:
    if start > end or (end - start).days > 186:
        raise ValueError("Khoảng truy vấn tối đa 6 tháng.")
    return query_readonly("""SELECT day,title,start_at,end_at,description
        FROM calendar_events WHERE day>=? AND day<=? AND title!='(Bận)'
        ORDER BY day DESC,start_at DESC LIMIT ?""", (start.isoformat(), end.isoformat(), limit + 1), limit=limit)


def performance_history(start: date, end: date) -> dict:
    if start > end or (end - start).days > 186:
        raise ValueError("Khoảng truy vấn tối đa 6 tháng.")
    return query_readonly("""SELECT day, COUNT(*) AS tasks,
        SUM(CASE WHEN efficiency IS NOT NULL THEN 1 ELSE 0 END) AS assessed,
        ROUND(SUM(CASE WHEN efficiency IS NOT NULL THEN effective_minutes ELSE 0 END) /
        NULLIF(SUM(CASE WHEN efficiency IS NOT NULL THEN planned_minutes ELSE 0 END),0),3)
        AS weighted_efficiency FROM sheet_rows WHERE day>=? AND day<=?
        GROUP BY day ORDER BY day DESC LIMIT 186""", (start.isoformat(), end.isoformat()), limit=186)
