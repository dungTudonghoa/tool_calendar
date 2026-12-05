"""Local ChatGPT Web handoff: stage drafts, require a human click to apply.

No ChatGPT login/API token in the web app. Remote Desktop Commander can invoke
the CLI to submit proposals; this module does not make any AI API request.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from .core import Goal, TIME_ZONE, busy_periods, proposal_for, valid_todo_description
from .database import connect, now_iso
from .completion import completed_titles, is_completed
from .google_calendar import (
    create_proposal, enrich_existing_event, events_from_calendars,
    get_service, list_calendars,
)
from .suggestions import remember_approved
from .learning import capture_approved_draft
from .suggestions import category_of


def _date_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Ngày giờ đề xuất phải có múi giờ.")
    return parsed.astimezone(TIME_ZONE)



def _draft_values(conn, day: date, item: dict, valid_calendars: set[str]) -> tuple:
    if not isinstance(item, dict):
        raise ValueError("Mỗi đề xuất phải là JSON object.")
    kind, cid = item.get("kind"), item.get("calendar_id")
    title = str(item.get("title", "")).strip()
    outcome = str(item.get("outcome", "")).strip()
    todos = item.get("todos")
    if kind not in ("new", "existing") or cid not in valid_calendars:
        raise ValueError("Loại việc hoặc Calendar không nằm trong snapshot đã đọc.")
    if (not title or len(title) > 180 or not outcome or len(outcome) > 450
            or not isinstance(todos, list) or len(todos) != 4
            or any(not isinstance(t, str) or not t.strip() or
                   "\n" in t or len(t) > 240 for t in todos)):
        raise ValueError("Cần Kq và đúng 4 Todo ngắn, có nội dung.")
    desc = "\n".join(["Kq: " + outcome, "Todo:"] +
                     ["- " + t.strip() for t in todos])
    if not valid_todo_description(desc):
        raise ValueError("Mô tả không đúng Kq/Todo.")
    event_id, expected = None, None
    if kind == "existing":
        event_id = str(item.get("event_id", ""))
        source = conn.execute(
            """SELECT * FROM calendar_events WHERE
            calendar_id=? AND day=? AND event_id=?""",
            (cid, day.isoformat(), event_id)).fetchone()
        if source is None or source["all_day"] or source["title"] != title:
            raise ValueError("Sự kiện phải tồn tại và trùng tiêu đề trong snapshot.")
        expected = source["description"]
        start, end = _date_time(source["start_at"]), _date_time(source["end_at"])
    else:
        start = _date_time(str(item.get("start", "")))
        end = _date_time(str(item.get("end", "")))
    duration = (end - start).total_seconds() / 60
    if (start.date() != day or end.date() != day or
            not 20 <= duration <= 480 or int(duration) != duration):
        raise ValueError("Ngày/giờ hoặc thời lượng không hợp lệ (20–480 phút).")
    return (uuid4().hex, day.isoformat(), kind, cid, event_id,
            title, outcome, title if kind == "existing" else None, start.isoformat(), end.isoformat(),
            desc, expected, "proposed", now_iso(), now_iso())


MAX_DAILY_TASKS = 5


def _daily_task_keys(conn, day: date) -> set[tuple[str, str]]:
    """Count visible Tasks as events and unapproved new work as unique tasks."""
    day_str = day.isoformat()
    existing = {(r["calendar_id"], r["event_id"]) for r in conn.execute(
        "SELECT calendar_id,event_id FROM calendar_events "
        "WHERE day=? AND title!='(Bận)'", (day_str,))}
    for row in conn.execute(
        "SELECT id,kind,calendar_id,event_id FROM ai_drafts "
        "WHERE day=? AND status IN ('proposed','applying')", (day_str,)):
        if row["kind"] == "new":
            existing.add(("draft", row["id"]))
        else:
            existing.add((row["calendar_id"], row["event_id"]))
    return existing


def stage_proposals(day: date, items: list[dict]) -> list[str]:
    """Persist bounded proposals to SQLite; staging NEVER writes Google."""
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_DAILY_TASKS:
        raise ValueError("ChatGPT phải đề xuất từ 1 đến 5 việc mỗi lượt.")
    with connect() as conn:
        allowed = {r["calendar_id"] for r in conn.execute(
            "SELECT calendar_id FROM calendar_snapshots WHERE day=?", (day.isoformat(),))}
        keys = _daily_task_keys(conn, day)
        existing_drafts = {(r["calendar_id"], r["event_id"]) for r in conn.execute(
            "SELECT calendar_id,event_id FROM ai_drafts "
            "WHERE day=? AND kind='existing' AND status IN ('proposed','applying')",
            (day.isoformat(),))}
        pending_new = {(r["calendar_id"], r["title"], r["start_at"]) for r in conn.execute(
            "SELECT calendar_id,title,start_at FROM ai_drafts "
            "WHERE day=? AND kind='new' AND status IN ('proposed','applying')",
            (day.isoformat(),))}
        done = completed_titles(conn, day)
        for item in items:
            if isinstance(item, dict) and is_completed(str(item.get("title", "")), done):
                raise ValueError("Công việc đã đạt Hiệu suất 100% trên Sheet; không đề xuất lại.")
        for index, item in enumerate(items):
            if isinstance(item, dict) and item.get("kind") == "existing":
                key = (item.get("calendar_id"), item.get("event_id"))
                if key in existing_drafts:
                    raise ValueError("Sự kiện này đã có bản nháp chờ duyệt.")
                keys.add(key)
                existing_drafts.add(key)
            else:
                if isinstance(item, dict):
                    key = (item.get("calendar_id"), str(item.get("title", "")).strip(),
                           item.get("start"))
                    if key in pending_new:
                        raise ValueError("Công việc này đã có bản nháp cùng tên và giờ.")
                    pending_new.add(key)
                keys.add(("new_item", str(index)))
        if len(keys) > MAX_DAILY_TASKS:
            raise ValueError("Tổng số công việc trong Calendar và bản nháp vượt 5/ngày.")
        drafts = [_draft_values(conn, day, item, allowed) for item in items]
        conn.executemany("""INSERT INTO ai_drafts
            (id,day,kind,calendar_id,event_id,title,outcome,source_title,start_at,end_at,
            description,expected_description,status,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", drafts)
        conn.executemany("""INSERT INTO draft_initials
            (draft_id,initial_description,created_at) VALUES(?,?,?)""",
            [(row[0], row[10], now_iso()) for row in drafts])
    return [row[0] for row in drafts]


def list_drafts(day: date) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("""SELECT id,day,kind,calendar_id,event_id,title,
            outcome,start_at,end_at,description,status,created_at
            FROM ai_drafts WHERE day=? AND status='proposed'
            ORDER BY created_at DESC, id LIMIT 30""",
            (day.isoformat(),)).fetchall()
    return [dict(row) for row in rows]


def _check_existing(service, row: dict) -> None:
    event = service.events().get(
        calendarId=row["calendar_id"], eventId=row["event_id"]).execute()
    if (event.get("summary") or "") != (row["source_title"] or row["title"]):
        raise ValueError("Tên sự kiện gốc đã thay đổi trên Google. Tải lại dữ liệu trước khi duyệt.")
    start = _date_time(event.get("start", {}).get("dateTime", ""))
    end = _date_time(event.get("end", {}).get("dateTime", ""))
    if start.isoformat() != row["start_at"] or end.isoformat() != row["end_at"]:
        raise ValueError("Khung giờ sự kiện gốc đã thay đổi trên Google. Tải lại trước khi duyệt.")
    if (event.get("description") or "") != (row["expected_description"] or ""):
        raise ValueError("Mô tả sự kiện gốc đã thay đổi trên Google. Tải lại trước khi duyệt.")


def _check_new(service, row: dict) -> None:
    start, end = _date_time(row["start_at"]), _date_time(row["end_at"])
    if start < datetime.now(TIME_ZONE):
        raise ValueError("Giờ bắt đầu đã qua. Sửa khung giờ trước khi duyệt.")
    calendars = list_calendars(service)
    writable = {c["id"] for c in calendars if c.get("accessRole") in ("owner", "writer")}
    if row["calendar_id"] not in writable:
        raise ValueError("Calendar đích không có quyền ghi. Chọn Calendar khác.")
    busy_ids = list(dict.fromkeys([
        c["id"] for c in calendars if c.get("selected") and
        not any(x in c.get("summary", "").casefold() for x in ("holiday", "ngày lễ"))
    ] + [row["calendar_id"]]))
    events = events_from_calendars(service, busy_ids, start.date())
    clashes = [(left, right) for left, right in busy_periods(events)
               if left < end and start < right]
    if clashes:
        left, right = clashes[0]
        raise ValueError(f"Trùng lịch {left:%H:%M}–{right:%H:%M}. Hãy đổi giờ trước khi duyệt.")


def preflight_draft(draft_id: str) -> dict:
    """READ-ONLY verification of Google state before asking human confirmation."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM ai_drafts WHERE id=? AND status='proposed'",
                           (draft_id,)).fetchone()
    if row is None:
        raise ValueError("Không còn đề xuất chờ duyệt.")
    draft = dict(row)
    service = get_service(interactive=False)
    if draft["kind"] == "existing":
        _check_existing(service, draft)
    else:
        _check_new(service, draft)
    return {"ready": True, "kind": draft["kind"], "title": draft["title"],
            "start": draft["start_at"], "end": draft["end_at"]}


def _apply_existing(service, row: dict) -> dict:
    _check_existing(service, row)
    return enrich_existing_event(service, row["calendar_id"], row["event_id"],
                                 row["description"], row["expected_description"],
                                 title=row["title"], expected_title=row["source_title"] or row["title"])


def _apply_new(service, row: dict) -> dict:
    _check_new(service, row)
    start, end = _date_time(row["start_at"]), _date_time(row["end_at"])
    minutes = round((end - start).total_seconds() / 60)
    goal = Goal(row["id"], row["title"], row["outcome"], minutes)
    return create_proposal(service, row["calendar_id"],
                           proposal_for(goal, start), row["description"])


def edit_draft(draft_id: str, description: str, title: str | None = None,
               start_at: str | None = None, end_at: str | None = None) -> bool:
    """Update private proposed draft; existing Google event times are immutable."""
    if not valid_todo_description(description) or len(description) > 16000:
        raise ValueError("Mô tả phải gồm Kq và đúng 4 dòng Todo.")
    if title is not None and (not title.strip() or len(title.strip()) > 180 or
                              "\n" in title or "\r" in title):
        raise ValueError("Tên sự kiện phải có từ 1 đến 180 ký tự trên một dòng.")
    with connect() as conn:
        row = conn.execute("SELECT * FROM ai_drafts WHERE id=? AND status='proposed'",
                           (draft_id,)).fetchone()
        if row is None:
            raise ValueError("Đề xuất không còn khả dụng để sửa.")
        if (start_at is not None or end_at is not None) and row["kind"] != "new":
            raise ValueError("Không thể đổi khung giờ sự kiện đã tồn tại.")
        start = _date_time(start_at or row["start_at"])
        end = _date_time(end_at or row["end_at"])
        duration = (end - start).total_seconds() / 60
        if (start.date().isoformat() != row["day"] or
                end.date().isoformat() != row["day"] or
                not 20 <= duration <= 480 or int(duration) != duration):
            raise ValueError("Khung giờ mới phải trong ngày và kéo dài 20–480 phút.")
        conn.execute("""UPDATE ai_drafts SET title=?,description=?,start_at=?,
            end_at=?,updated_at=? WHERE id=? AND status='proposed'""",
            (title.strip() if title is not None else row["title"], description,
             start.isoformat(), end.isoformat(), now_iso(), draft_id))
    return True


def dismiss_draft(draft_id: str) -> dict:
    """Human rejects a proposed draft; store feedback for future prioritisation."""
    with connect() as conn:
        row = conn.execute("SELECT title,outcome FROM ai_drafts WHERE id=? AND status='proposed'",
                           (draft_id,)).fetchone()
        if row is None:
            raise ValueError("Đề xuất không tồn tại hoặc đã được xử lý.")
        conn.execute("DELETE FROM ai_drafts WHERE id=? AND status='proposed'", (draft_id,))
        conn.execute("""INSERT INTO draft_decisions
            (draft_id,category,title,decision,decided_at) VALUES(?,?,?,?,?)""",
            (draft_id, category_of(row["title"], row["outcome"]),
             row["title"], "rejected", now_iso()))
    return {"dismissed": True}


def apply_draft(draft_id: str) -> dict:
    """Called ONLY by the human-confirmed UI endpoint, never by staging CLI."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM ai_drafts WHERE id=?", (draft_id,)).fetchone()
        if row is None:
            raise ValueError("Không tìm thấy đề xuất.")
        updated = conn.execute("""UPDATE ai_drafts SET status='applying',
            updated_at=? WHERE id=? AND status='proposed'""",
            (now_iso(), draft_id))
        if updated.rowcount != 1:
            raise ValueError("Đề xuất đã được xử lý hoặc đang chờ xác nhận khác.")
        record = dict(row)
    try:
        service = get_service(interactive=False)
        event = (_apply_existing(service, record) if record["kind"] == "existing"
                 else _apply_new(service, record))
    except Exception:
        with connect() as conn:
            conn.execute("""UPDATE ai_drafts SET status='proposed',updated_at=?
                WHERE id=? AND status='applying'""", (now_iso(), draft_id))
        raise
    with connect() as conn:
        conn.execute("UPDATE ai_drafts SET status='applied',updated_at=? WHERE id=?",
                     (now_iso(), draft_id))
        conn.execute("""INSERT OR IGNORE INTO draft_decisions
            (draft_id,category,title,decision,decided_at) VALUES(?,?,?,?,?)""",
            (draft_id, category_of(record["title"], record["outcome"]),
             record["title"], "approved", now_iso()))
    try:
        remember_approved(record["title"], record["description"])
        capture_approved_draft(record, event)
    except Exception:
        # The Google write already succeeded. Local learning must never make
        # the UI claim it failed or encourage repeating the write.
        pass
    return {"applied": True, "event_url": event.get("htmlLink"),
            "kind": record["kind"], "draft_id": draft_id}
