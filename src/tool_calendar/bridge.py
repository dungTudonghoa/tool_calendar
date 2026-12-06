"""Explicit ChatGPT Web ↔ local app handoff through Remote Desktop Commander.

Example (from authorised local terminal/Remote Desktop tool):
  python -m tool_calendar.bridge refresh --day 2026-12-05
  python -m tool_calendar.bridge context --day 2026-12-05
  python -m tool_calendar.bridge stage --file data/ai_draft_input.json

Staging NEVER writes to Google. Only the local website's Confirm action does.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime

from .core import TIME_ZONE

from .ai_drafts import list_drafts, stage_proposals
from .context_builder import build_context
from .data_pipeline import refresh_day
from .database import connect, db_path, import_legacy_once
from .suggestions import approved_count
from .learning import context_lessons
from .history_sync import refresh_six_month_history
from .sql_reader import query_readonly, task_history, performance_history
from .local_env import load_local_env


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Tool Calendar local ChatGPT bridge")
    sub = parser.add_subparsers(dest="operation", required=True)
    for command in ("refresh", "context", "drafts"):
        p = sub.add_parser(command)
        p.add_argument("--day", required=True, type=date.fromisoformat)
    sub.add_parser("status")
    sub.add_parser("learning")
    history = sub.add_parser("history-refresh", help="Read-only Google six-month backfill; local SQLite update")
    history.add_argument("--day", type=date.fromisoformat, default=datetime.now(TIME_ZONE).date())
    sql = sub.add_parser("query", help="Bounded read-only analytical SELECT")
    sql.add_argument("--sql", required=True)
    sql.add_argument("--params", default="[]", help="JSON positional parameters")
    sql.add_argument("--limit", type=int, default=100)
    for name in ("tasks", "performance"):
        command = sub.add_parser(name)
        command.add_argument("--from-day", type=date.fromisoformat, required=True)
        command.add_argument("--to-day", type=date.fromisoformat, required=True)

    stage = sub.add_parser("stage")
    stage.add_argument("--file", required=True)
    return parser


def main() -> None:
    args = _parser().parse_args()
    load_local_env()
    if args.operation == "refresh":
        output = refresh_day(args.day)
    elif args.operation == "context":
        output = build_context(args.day)
    elif args.operation == "drafts":
        output = {"items": list_drafts(args.day)}
    elif args.operation == "history-refresh":
        output = refresh_six_month_history(args.day)
    elif args.operation == "query":
        output = query_readonly(args.sql, json.loads(args.params), limit=args.limit)
    elif args.operation == "tasks":
        output = task_history(args.from_day, args.to_day)
    elif args.operation == "performance":
        output = performance_history(args.from_day, args.to_day)
    elif args.operation == "learning":
        output = context_lessons()
    elif args.operation == "status":
        with connect() as conn:
            migrated = import_legacy_once(conn)
            tables = {row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        output = {"database": str(db_path()), "sqlite_ready": True,
                  "tables": sorted(tables), "approved_count": approved_count(),
                  "legacy_import_now": migrated}
    else:
        path = os.path.expanduser(args.file)
        if os.stat(path).st_mode & 0o077:
            raise ValueError("Chỉ nhận file đề xuất riêng tư (chmod 600).")
        with open(path, encoding="utf-8") as f:
            value = json.load(f)
        if not isinstance(value, dict) or "day" not in value:
            raise ValueError("Cần JSON object với day và items.")
        day = date.fromisoformat(value["day"])
        output = {"staged_ids": stage_proposals(day, value.get("items"))}
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
