"""Explicit READ-ONLY Google Calendar and Sheets ingestion into local SQLite.

Calendar/Sheets remain the sources of truth. Cache only bounded daily events,
the target month Sheet's metrics and source markers. Never transmit raw data
to a model automatically; context_builder controls what is exposed.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .core import TIME_ZONE
from .database import connect, now_iso
from .google_calendar import get_service, list_calendars, list_events
from .sheets_sync import get_sheets_service


def _day(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        try:
            return (date(1899, 12, 30) + timedelta(days=int(value))).isoformat()
        except (OverflowError, ValueError):
            return None
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value in ("", None):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result and abs(result) < 1e9 else None


def _efficiency(value: Any) -> float | None:
    if isinstance(value, str) and value.endswith("%"):
        n = _number(value.strip().rstrip("%"))
        return n / 100 if n is not None and 0 <= n <= 100 else None
    n = _number(value)
    return n if n is not None and 0 <= n <= 1 else None


def refresh_calendar(day: date, calendar_ids: list[str] | None = None) -> dict:
    service = get_service(interactive=False)
    all_calendars = list_calendars(service)
    if calendar_ids is None:
        # Task titles are private; other calendars contribute only busy windows.
        calendar_ids = [
            c["id"] for c in all_calendars
            if c.get("summary", "").strip().lower() == "tasks"
            or c.get("selected", False) and
            not any(x in c.get("summary", "").casefold()
                    for x in ("holiday", "ngày lễ"))
        ]
    allowed = {c["id"] for c in all_calendars}
    if not calendar_ids or any(cid not in allowed for cid in calendar_ids):
        raise ValueError("Không tìm thấy calendar được chọn.")
    tasks_ids = {c["id"] for c in all_calendars
                 if c.get("summary", "").strip().lower() == "tasks"}
    total = 0
    for cid in dict.fromkeys(calendar_ids):
        entries = list_events(service, cid, day)
        cached = now_iso()
        # Atomic per-calendar-day replacement avoids stale occurrences.
        with connect() as conn:
            conn.execute("DELETE FROM calendar_events WHERE calendar_id=? AND day=?",
                         (cid, day.isoformat()))
            for event in entries:
                if event.get("status") == "cancelled" or not event.get("id"):
                    continue
                timed = event.get("start", {})
                ended = event.get("end", {})
                is_task = cid in tasks_ids
                conn.execute("""INSERT INTO calendar_events
                    (calendar_id,day,event_id,title,description,start_at,end_at,
                     all_day,source_updated_at,cached_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (cid, day.isoformat(), str(event["id"]),
                     str(event.get("summary") or "Không có tên")[:180] if is_task else "(Bận)",
                     str(event.get("description") or "")[:3000] if is_task else "",
                     timed.get("dateTime") or timed.get("date"),
                     ended.get("dateTime") or ended.get("date"),
                     int(bool(timed.get("date"))), event.get("updated"), cached))
                total += 1
            conn.execute("""INSERT INTO calendar_snapshots VALUES(?,?,?)
                ON CONFLICT(calendar_id,day) DO UPDATE SET fetched_at=excluded.fetched_at""",
                (cid, day.isoformat(), cached))
    return {"day": day.isoformat(), "calendars": len(set(calendar_ids)),
            "events_cached": total}



def _read_sheet_values(service: Any, spreadsheet: str, gid: int,
                       limit: int) -> tuple[list, list]:
    metadata = service.spreadsheets().get(
        spreadsheetId=spreadsheet,
        fields="sheets(properties(sheetId,title))",
    ).execute()
    if not any(item.get("properties", {}).get("sheetId") == gid and
               item.get("properties", {}).get("title") == "Tháng 12 (2026)"
               for item in metadata.get("sheets", [])):
        raise ValueError("Không tìm thấy tab Sheet đã cấu hình.")
    query = {"spreadsheetId": spreadsheet,
             "range": f"'Tháng 12 (2026)'!A1:H{limit}"}
    values = service.spreadsheets().values().get(
        **query, valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
    displays = service.spreadsheets().values().get(
        **query, valueRenderOption="FORMATTED_VALUE").execute().get("values", [])
    return values, displays


def _sheet_cache_row(row: list, displayed: list) -> tuple | None:
    if len(row) < 4:
        return None
    day = _day(row[2]) if len(row) > 2 else None
    shown_day = (_day(displayed[2]) if len(displayed) > 2 and
                 isinstance(displayed[2], str) else None)
    inferred = bool(day and day[:7] != "2026-12" and shown_day and
                    shown_day[:7] == "2026-12")
    if inferred:
        # Locale conversion only affects analytics; never patch the source Sheet.
        day = shown_day
    minutes = _number(row[3])
    if not day or minutes is None or minutes < 0:
        return None
    efficiency = _efficiency(row[4]) if len(row) > 4 else None
    effective = minutes * efficiency if efficiency is not None else None
    return (day, str(row[1])[:180], minutes, efficiency,
            effective, minutes - effective if effective is not None else None,
            str(row[7])[:600] if len(row) > 7 else "", inferred)


def _cache_sheet_values(spreadsheet: str, gid: int, values: list,
                        displays: list) -> tuple[int, int]:
    cached, count, mismatches = now_iso(), 0, 0
    with connect() as conn:
        conn.execute("DELETE FROM sheet_rows WHERE spreadsheet_id=? AND tab_gid=?",
                     (spreadsheet, gid))
        for row_idx, row in enumerate(values, 1):
            displayed = displays[row_idx-1] if row_idx-1 < len(displays) else []
            cleaned = _sheet_cache_row(row, displayed)
            if cleaned is None:
                continue
            day, title, minutes, eff, effective, lost, note, inferred = cleaned
            conn.execute("""INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                         (spreadsheet, gid, row_idx, day, title,
                          minutes, eff, effective, lost, note, cached))
            count += 1
            mismatches += int(inferred)
        conn.execute("""INSERT INTO sheet_snapshots VALUES(?,?,?)
            ON CONFLICT(spreadsheet_id,tab_gid)
            DO UPDATE SET fetched_at=excluded.fetched_at""",
            (spreadsheet, gid, cached))
        conn.execute("""INSERT INTO meta(key,value)
            VALUES('sheet_date_mismatch_count',?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (str(mismatches),))
    return count, mismatches


def refresh_sheet(limit: int = 1000) -> dict:
    spreadsheet = os.getenv("TOOL_CALENDAR_SPREADSHEET_ID", "").strip()
    gid = int(os.getenv("TOOL_CALENDAR_SHEET_GID", "1646448437"))
    if not spreadsheet:
        raise ValueError("Thiếu TOOL_CALENDAR_SPREADSHEET_ID trong .env hoặc môi trường CLI.")
    if not 1 <= limit <= 5000:
        raise ValueError("Giới hạn dòng Sheet phải từ 1 đến 5000.")
    # Keep the single existing December tab boundary until scope is changed.
    values, displays = _read_sheet_values(get_sheets_service(), spreadsheet, gid, limit)
    count, mismatches = _cache_sheet_values(spreadsheet, gid, values, displays)
    return {"tab": "Tháng 12 (2026)", "rows_cached": count,
            "date_locale_mismatches_inferred": mismatches,
            "warning": ("Some displayed December dates disagree with Sheet date serial; "
                        "check spreadsheet locale en_US / dd-mm format at source")
                        if mismatches else None,
            "efficiency_source": "column E (human entered; blank is unknown)"}


def refresh_day(day: date, *, sheet: bool = True) -> dict:
    """Explicit remote/user-invoked refresh; no Google writes."""
    result = {"calendar": refresh_calendar(day)}
    if sheet:
        result["sheet"] = refresh_sheet()
    return result
