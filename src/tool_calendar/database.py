"""Private SQLite persistence for local planner, cached Google data and AI drafts.

Google Calendar / Sheets remain sources of truth; this DB is a local replica.
No credentials, refresh tokens or ChatGPT session data are stored here.
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

DEFAULT_DB = Path("data/tool_calendar.sqlite3")

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS goals (
  id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS monthly_goals (
  month TEXT NOT NULL, position INTEGER NOT NULL,
  title TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY(month,position)
);
CREATE TABLE IF NOT EXISTS approved_examples (
  id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL, outcome TEXT NOT NULL, category TEXT NOT NULL,
  steps_json TEXT NOT NULL, approved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calendar_events (
  calendar_id TEXT NOT NULL, day TEXT NOT NULL, event_id TEXT NOT NULL,
  title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  start_at TEXT, end_at TEXT, all_day INTEGER NOT NULL DEFAULT 0,
  source_updated_at TEXT, cached_at TEXT NOT NULL,
  PRIMARY KEY(calendar_id, day, event_id)
);
CREATE INDEX IF NOT EXISTS calendar_by_day ON calendar_events(day);
CREATE INDEX IF NOT EXISTS calendar_by_day_start ON calendar_events(day,start_at);
CREATE TABLE IF NOT EXISTS calendar_snapshots (
  calendar_id TEXT NOT NULL, day TEXT NOT NULL, fetched_at TEXT NOT NULL,
  PRIMARY KEY(calendar_id, day)
);
CREATE TABLE IF NOT EXISTS sheet_rows (
  spreadsheet_id TEXT NOT NULL, tab_gid INTEGER NOT NULL, row_index INTEGER NOT NULL,
  day TEXT, title TEXT NOT NULL, planned_minutes REAL,
  efficiency REAL, effective_minutes REAL, lost_minutes REAL,
  note TEXT NOT NULL, cached_at TEXT NOT NULL,
  PRIMARY KEY(spreadsheet_id, tab_gid, row_index)
);
CREATE INDEX IF NOT EXISTS sheets_by_day ON sheet_rows(day);
CREATE INDEX IF NOT EXISTS sheets_by_day_eff ON sheet_rows(day,efficiency);
CREATE TABLE IF NOT EXISTS sheet_snapshots (
  spreadsheet_id TEXT NOT NULL, tab_gid INTEGER NOT NULL, fetched_at TEXT NOT NULL,
  PRIMARY KEY(spreadsheet_id, tab_gid)
);
CREATE TABLE IF NOT EXISTS ai_drafts (
  id TEXT PRIMARY KEY, day TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('existing','new')),
  calendar_id TEXT NOT NULL, event_id TEXT,
  title TEXT NOT NULL, outcome TEXT NOT NULL,
  source_title TEXT,
  start_at TEXT NOT NULL, end_at TEXT NOT NULL,
  description TEXT NOT NULL, expected_description TEXT,
  status TEXT NOT NULL DEFAULT 'proposed'
    CHECK(status IN ('proposed','applying','applied','error')),
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS drafts_by_day ON ai_drafts(day, status);
CREATE TABLE IF NOT EXISTS task_execution (
  id TEXT PRIMARY KEY,
  calendar_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  day TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  outcome TEXT NOT NULL,
  approved_description TEXT NOT NULL DEFAULT '',
  initial_description TEXT,
  planned_minutes INTEGER,
  source_draft_id TEXT,
  recorded_at TEXT NOT NULL,
  UNIQUE(calendar_id, event_id, day)
);
CREATE INDEX IF NOT EXISTS execution_by_day ON task_execution(day);
CREATE TABLE IF NOT EXISTS task_feedback (
  id TEXT PRIMARY KEY,
  execution_id TEXT NOT NULL UNIQUE,
  result TEXT NOT NULL CHECK(result IN ('done','partial','notdone')),
  todo_quality TEXT NOT NULL CHECK(todo_quality IN ('good','edited','poor')),
  reason TEXT NOT NULL CHECK(reason IN ('none','time','context','steps','other')),
  actual_minutes INTEGER,
  recorded_at TEXT NOT NULL,
  FOREIGN KEY(execution_id) REFERENCES task_execution(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS learning_patterns (
  fingerprint TEXT PRIMARY KEY,
  category TEXT NOT NULL,
  steps_json TEXT NOT NULL,
  example_title TEXT NOT NULL,
  observed_count INTEGER NOT NULL DEFAULT 0,
  positive_count INTEGER NOT NULL DEFAULT 0,
  confidence TEXT NOT NULL,
  disabled INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS draft_initials (
  draft_id TEXT PRIMARY KEY,
  initial_description TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS draft_decisions (
  draft_id TEXT PRIMARY KEY,
  category TEXT NOT NULL,
  title TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
  decided_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learning_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  change_type TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  detail_json TEXT NOT NULL
);
"""


def db_path() -> Path:
    return Path(os.getenv("TOOL_CALENDAR_DB_PATH", str(DEFAULT_DB))).expanduser()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(target.parent, 0o700)
    fd = os.open(target, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    os.chmod(target, 0o600)
    connection = sqlite3.connect(target, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)
        # Non-destructive migration for drafts created before title editing.
        columns = {r["name"] for r in connection.execute("PRAGMA table_info(ai_drafts)")}
        if "source_title" not in columns:
            connection.execute("ALTER TABLE ai_drafts ADD COLUMN source_title TEXT")
        connection.execute("""UPDATE ai_drafts SET source_title=title
            WHERE kind='existing' AND source_title IS NULL""")
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def import_legacy_once(
    conn: sqlite3.Connection,
    goals_path: Path | None = None,
    examples_path: Path | None = None,
) -> dict[str, int]:
    """Copy old JSON to SQLite once, leave original files untouched as backups."""
    goals_path = goals_path or Path(os.getenv("TOOL_CALENDAR_DATA", "data/goals.json"))
    examples_path = examples_path or Path(os.getenv(
        "TOOL_CALENDAR_TODO_EXAMPLES", "data/todo_examples.json"))
    result = {"goals": 0, "examples": 0}
    if not conn.execute("SELECT 1 FROM meta WHERE key='goals_imported'").fetchone():
        if goals_path.is_file():
            rows = json.loads(goals_path.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                raise ValueError("Legacy goals.json must be a list")
            for row in rows:
                if not isinstance(row, dict) or not row.get("id"):
                    raise ValueError("Legacy goal entry invalid")
                conn.execute("INSERT OR IGNORE INTO goals VALUES(?,?,?)",
                             (str(row["id"]), json.dumps(row, ensure_ascii=False), now_iso()))
                result["goals"] += 1
        conn.execute("INSERT INTO meta VALUES('goals_imported',?)", (now_iso(),))
    if not conn.execute("SELECT 1 FROM meta WHERE key='examples_imported'").fetchone():
        if examples_path.is_file():
            rows = json.loads(examples_path.read_text(encoding="utf-8"))
            if not isinstance(rows, dict) or not isinstance(rows.get("items"), list):
                raise ValueError("Legacy approved examples JSON invalid")
            from hashlib import sha256
            from .suggestions import normalize
            for row in rows["items"]:
                if not isinstance(row, dict) or not isinstance(row.get("steps"), list):
                    continue
                fingerprint = sha256((normalize(str(row.get("title", ""))) + "|" +
                                      normalize(str(row.get("outcome", "")))).encode()).hexdigest()
                conn.execute("""INSERT OR IGNORE INTO approved_examples
                    (fingerprint,title,outcome,category,steps_json,approved_at)
                    VALUES(?,?,?,?,?,?)""",
                    (fingerprint, str(row.get("title", "")), str(row.get("outcome", "")),
                     str(row.get("category", "general")),
                     json.dumps(row["steps"], ensure_ascii=False), now_iso()))
                result["examples"] += 1
        conn.execute("INSERT INTO meta VALUES('examples_imported',?)", (now_iso(),))
    return result
