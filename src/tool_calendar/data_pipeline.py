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


def refresh_sheet(limit: int = 1000) -> dict:
    spreadsheet = os.getenv("TOOL_CALENDAR_SPREADSHEET_ID", "").strip()
    gid = int(os.getenv("TOOL_CALENDAR_SHEET_GID", "1646448437"))
    if not spreadsheet or not 1 <= limit <= 5000:
        raise ValueError("Cấu hình Sheet hoặc giới hạn dòng không hợp lệ.")
    # This v1 integration intentionally targets the existing December 2026 tab.
    service = get_sheets_service()
    metadata = service.spreadsheets().get(
        spreadsheetId=spreadsheet,
        fields="sheets(properties(sheetId,title))",
    ).execute()
    if not any(item.get("properties", {}).get("sheetId") == gid and
               item.get("properties", {}).get("title") == "Tháng 12 (2026)"
               for item in metadata.get("sheets", [])):
        raise ValueError("Không tìm thấy tab Sheet đã cấu hình.")
    values = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet, range=f"'Tháng 12 (2026)'!A1:H{limit}",
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute().get("values", [])
    # Some older rows were entered with dd/mm/YYYY into an en_US Sheet,
    # so the underlying serial may accidentally represent January 12 while
    # the user intended December 1. Compare both representations and warn.
    displays = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet, range=f"'Tháng 12 (2026)'!A1:H{limit}",
        valueRenderOption="FORMATTED_VALUE",
    ).execute().get("values", [])
    cached = now_iso()
    count = 0
    mismatches = 0
    with connect() as conn:
        conn.execute("DELETE FROM sheet_rows WHERE spreadsheet_id=? AND tab_gid=?",
                     (spreadsheet, gid))
        for row_idx, row in enumerate(values, 1):
            if len(row) < 4:
                continue
            day = _day(row[2]) if len(row) > 2 else None
            displayed = displays[row_idx-1] if row_idx-1 < len(displays) else []
            displayed_day = (
                _day(displayed[2]) if len(displayed) > 2 and
                isinstance(displayed[2], str) else None
            )
            # The tab name explicitly declares December 2026. This fix is
            # only for the local analytical cache, never a Google Sheet write.
            if (day and day[:7] != "2026-12" and displayed_day and
                    displayed_day[:7] == "2026-12"):
                day = displayed_day
                mismatches += 1
            minutes = _number(row[3])
            if not day or minutes is None or minutes < 0:
                continue
            efficiency = _efficiency(row[4]) if len(row) > 4 else None
            effective = minutes * efficiency if efficiency is not None else None
            lost = minutes - effective if effective is not None else None
            conn.execute("""INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                         (spreadsheet, gid, row_idx, day, str(row[1])[:180],
                          minutes, efficiency, effective, lost,
                          str(row[7])[:600] if len(row) > 7 else "", cached))
            count += 1
        conn.execute("""INSERT INTO sheet_snapshots VALUES(?,?,?)
            ON CONFLICT(spreadsheet_id,tab_gid)
            DO UPDATE SET fetched_at=excluded.fetched_at""",
            (spreadsheet, gid, cached))
        conn.execute("""INSERT INTO meta(key,value)
            VALUES('sheet_date_mismatch_count',?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (str(mismatches),))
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
