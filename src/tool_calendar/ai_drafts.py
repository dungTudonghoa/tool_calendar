"""Local ChatGPT Web handoff: stage drafts, require a human click to apply.

No ChatGPT login/API token in the web app. Remote Desktop Commander can invoke
the CLI to submit proposals; this module does not make any AI API request.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from .core import Goal, TIME_ZONE, busy_periods, proposal_for, valid_todo_description
from .database import connect, now_iso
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


def stage_proposals(day: date, items: list[dict]) -> list[str]:
    """Persist bounded proposals to SQLite; staging NEVER writes Google."""
    if not isinstance(items, list) or not 1 <= len(items) <= 3:
        raise ValueError("ChatGPT phải đề xuất từ 1 đến 3 việc.")
    with connect() as conn:
        allowed = {r["calendar_id"] for r in conn.execute(
            "SELECT calendar_id FROM calendar_snapshots WHERE day=?", (day.isoformat(),))}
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


def _apply_existing(service, row: dict) -> dict:
    event = service.events().get(
        calendarId=row["calendar_id"], eventId=row["event_id"]).execute()
    if (event.get("summary") or "") != (row["source_title"] or row["title"]):
        raise ValueError("Tiêu đề sự kiện đã thay đổi, vui lòng lập đề xuất mới.")
    start = _date_time(event.get("start", {}).get("dateTime", ""))
    end = _date_time(event.get("end", {}).get("dateTime", ""))
    if start.isoformat() != row["start_at"] or end.isoformat() != row["end_at"]:
        raise ValueError("Khung giờ sự kiện đã thay đổi, vui lòng lập đề xuất mới.")
    return enrich_existing_event(service, row["calendar_id"], row["event_id"],
                                 row["description"], row["expected_description"],
                                 title=row["title"], expected_title=row["source_title"] or row["title"])


def _apply_new(service, row: dict) -> dict:
    start, end = _date_time(row["start_at"]), _date_time(row["end_at"])
    if start < datetime.now(TIME_ZONE):
        raise ValueError("Thời gian bắt đầu đã qua; hãy lập đề xuất mới.")
    calendars = list_calendars(service)
    writable = {c["id"] for c in calendars if c.get("accessRole") in ("owner", "writer")}
    if row["calendar_id"] not in writable:
        raise ValueError("Không có quyền ghi vào Calendar đã chọn.")
    busy_ids = list(dict.fromkeys([
        c["id"] for c in calendars if c.get("selected") and
        not any(x in c.get("summary", "").casefold() for x in ("holiday", "ngày lễ"))
    ] + [row["calendar_id"]]))
    events = events_from_calendars(service, busy_ids, start.date())
    if any(left < end and start < right for left, right in busy_periods(events)):
        raise ValueError("Khung giờ đã có lịch khác; hãy chọn lại.")
    minutes = round((end - start).total_seconds() / 60)
    goal = Goal(row["id"], row["title"], row["outcome"], minutes)
    return create_proposal(service, row["calendar_id"],
                           proposal_for(goal, start), row["description"])


def edit_draft(draft_id: str, description: str, title: str | None = None) -> bool:
    """Edit private draft text/title; source title stays immutable for stale checks."""
    if not valid_todo_description(description) or len(description) > 16000:
        raise ValueError("Mô tả phải gồm Kq và đúng 4 dòng Todo.")
    if title is not None and (not title.strip() or len(title.strip()) > 180 or
                              "\n" in title or "\r" in title):
        raise ValueError("Tên sự kiện phải có từ 1 đến 180 ký tự trên một dòng.")
    with connect() as conn:
        if title is None:
            result = conn.execute("""UPDATE ai_drafts SET description=?,updated_at=?
                WHERE id=? AND status='proposed'""", (description, now_iso(), draft_id))
        else:
            result = conn.execute("""UPDATE ai_drafts SET title=?,description=?,updated_at=?
                WHERE id=? AND status='proposed'""",
                (title.strip(), description, now_iso(), draft_id))
        if result.rowcount != 1:
            raise ValueError("Đề xuất không còn khả dụng để sửa.")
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
