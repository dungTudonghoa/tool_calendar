"""Opt-in six-calendar-month Google READ sync, with atomic local rotation."""
from __future__ import annotations

import calendar
import os
import re
from datetime import date, datetime, time, timedelta
from typing import Any

from .core import TIME_ZONE
from .database import connect, now_iso
from .data_pipeline import _day, _sheet_cache_row
from .google_calendar import get_service, list_calendars
from .sheets_sync import get_sheets_service

TAB_PATTERN = re.compile(r"^Tháng\s+(\d{1,2})\s*\((\d{4})\)$", re.IGNORECASE)


def six_month_cutoff(today: date) -> date:
    """Keep exactly six calendar months looking back, inclusive of today."""
    month_index = today.year * 12 + today.month - 1 - 6
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    return date(year, month, min(today.day, calendar.monthrange(year, month)[1]))


def _days(first: date, last: date):
    for offset in range((last - first).days + 1):
        yield first + timedelta(days=offset)


def _calendar_ids(calendars: list[dict]) -> tuple[list[str], set[str]]:
    tasks = {c["id"] for c in calendars if c.get("summary", "").strip().lower() == "tasks"}
    selected = [c["id"] for c in calendars if c.get("selected", False) and
                not any(x in c.get("summary", "").casefold() for x in ("holiday", "ngày lễ"))]
    return list(dict.fromkeys(sorted(tasks) + selected)), tasks


def _get_events(service, cid: str, start: date, end: date) -> list[dict]:
    begin = datetime.combine(start, time.min, TIME_ZONE)
    finish = datetime.combine(end + timedelta(days=1), time.min, TIME_ZONE)
    items, token = [], None
    while True:
        params = dict(calendarId=cid, timeMin=begin.isoformat(),
                      timeMax=finish.isoformat(), singleEvents=True,
                      showDeleted=False, maxResults=2500)
        if token:
            params["pageToken"] = token
        result = service.events().list(**params).execute()
        items.extend(result.get("items", []))
        token = result.get("nextPageToken")
        if not token:
            return items


def _event_dates(event: dict, first: date, last: date):
    start, end = event.get("start", {}), event.get("end", {})
    try:
        if start.get("date"):
            left, right = date.fromisoformat(start["date"]), date.fromisoformat(end["date"])
        else:
            left = datetime.fromisoformat(start["dateTime"].replace("Z", "+00:00")).astimezone(TIME_ZONE).date()
            ended = datetime.fromisoformat(end["dateTime"].replace("Z", "+00:00")).astimezone(TIME_ZONE)
            right = (ended - timedelta(microseconds=1)).date() + timedelta(days=1)
    except (KeyError, ValueError, TypeError):
        return
    for day in _days(max(first, left), min(last, right - timedelta(days=1))):
        yield day


def _event_rows(cid: str, events: list[dict], tasks: set[str],
                first: date, last: date, fetched: str) -> list[tuple]:
    rows = []
    for event in events:
        if event.get("status") == "cancelled" or not event.get("id"):
            continue
        start, end = event.get("start", {}), event.get("end", {})
        is_task = cid in tasks
        for day in _event_dates(event, first, last):
            rows.append((cid, day.isoformat(), str(event["id"]),
                         str(event.get("summary") or "Không có tên")[:180] if is_task else "(Bận)",
                         str(event.get("description") or "")[:3000] if is_task else "",
                         start.get("dateTime") or start.get("date"),
                         end.get("dateTime") or end.get("date"),
                         int(bool(start.get("date"))), event.get("updated"), fetched))
    return rows


def _expected_months(first: date, last: date) -> list[str]:
    index = first.year * 12 + first.month - 1
    end = last.year * 12 + last.month - 1
    months = []
    for value in range(index, end + 1):
        year, zero_month = divmod(value, 12)
        months.append(f"Tháng {zero_month + 1} ({year})")
    return months


def _sheet_tabs(service, spreadsheet: str, first: date, last: date) -> list[dict]:
    meta = service.spreadsheets().get(
        spreadsheetId=spreadsheet, fields="sheets(properties(sheetId,title))").execute()
    tabs = []
    for sheet in meta.get("sheets", []):
        props = sheet.get("properties", {})
        match = TAB_PATTERN.fullmatch(props.get("title", ""))
        if not match:
            continue
        month, year = map(int, match.groups())
        if not 1 <= month <= 12:
            continue
        start = date(year, month, 1)
        finish = date(year, month, calendar.monthrange(year, month)[1])
        if start <= last and finish >= first:
            tabs.append(props)
    return tabs


def _sheet_row_in_tab(row: tuple, display: list, tab: dict) -> tuple:
    match = TAB_PATTERN.fullmatch(tab["title"])
    month, year = map(int, match.groups())
    day = date.fromisoformat(row[0])
    shown = _day(display[2]) if len(display) > 2 else None
    if (day.month, day.year) != (month, year) and shown:
        parsed = date.fromisoformat(shown)
        if (parsed.month, parsed.year) == (month, year):
            return (shown, *row[1:-1], True)
    return row


def _sheet_data(service, spreadsheet: str, tabs: list[dict], first: date,
                last: date, fetched: str) -> tuple[list[tuple], list[tuple]]:
    records, snapshots = [], []
    for tab in tabs:
        gid, name = tab["sheetId"], tab["title"]
        escaped = name.replace("'", "''")
        params = dict(spreadsheetId=spreadsheet, range=f"'{escaped}'!A1:H5000")
        raw = service.spreadsheets().values().get(
            **params, valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
        shown = service.spreadsheets().values().get(
            **params, valueRenderOption="FORMATTED_VALUE").execute().get("values", [])
        for i, row in enumerate(raw, 1):
            display = shown[i - 1] if i - 1 < len(shown) else []
            cleaned = _sheet_cache_row(row, display)
            if cleaned:
                cleaned = _sheet_row_in_tab(cleaned, display, tab)
            if cleaned and first.isoformat() <= cleaned[0] <= last.isoformat():
                day, title, minutes, eff, effective, lost, note, _ = cleaned
                records.append((spreadsheet, gid, i, day, title, minutes,
                                eff, effective, lost, note, fetched))
        snapshots.append((spreadsheet, gid, fetched))
    return records, snapshots


def _persist(first: date, last: date, batches: list[tuple],
             snapshots: list[tuple], sheets: list[tuple], sheet_sources: list[tuple]) -> None:
    with connect() as conn:
        for cid, _ in batches:
            conn.execute("DELETE FROM calendar_events WHERE calendar_id=? AND day BETWEEN ? AND ?",
                         (cid, first.isoformat(), last.isoformat()))
            conn.execute("DELETE FROM calendar_snapshots WHERE calendar_id=? AND day BETWEEN ? AND ?",
                         (cid, first.isoformat(), last.isoformat()))
        for _, rows in batches:
            conn.executemany("INSERT INTO calendar_events VALUES(?,?,?,?,?,?,?,?,?,?)", rows)
        conn.executemany("INSERT INTO calendar_snapshots VALUES(?,?,?)", snapshots)
        for spreadsheet, gid, _ in sheet_sources:
            conn.execute("DELETE FROM sheet_rows WHERE spreadsheet_id=? AND tab_gid=?", (spreadsheet, gid))
        conn.executemany("INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)", sheets)
        conn.executemany("INSERT INTO sheet_snapshots VALUES(?,?,?) ON CONFLICT(spreadsheet_id,tab_gid) DO UPDATE SET fetched_at=excluded.fetched_at", sheet_sources)
        conn.execute("DELETE FROM calendar_events WHERE day<?", (first.isoformat(),))
        conn.execute("DELETE FROM calendar_snapshots WHERE day<?", (first.isoformat(),))
        conn.execute("DELETE FROM sheet_rows WHERE day<?", (first.isoformat(),))
        # Keep current/future drafts: a past draft can still have approval history.
        conn.execute("DELETE FROM ai_drafts WHERE day<?", (first.isoformat(),))
        conn.execute("DELETE FROM draft_decisions WHERE decided_at<?", (first.isoformat(),))
        conn.execute("DELETE FROM task_execution WHERE day<?", (first.isoformat(),))
        from .learning import _rebuild
        _rebuild(conn)
        conn.execute("DELETE FROM draft_initials WHERE draft_id NOT IN (SELECT id FROM ai_drafts)")
        conn.execute("DELETE FROM learning_versions WHERE created_at<?", (first.isoformat(),))
        conn.execute("DELETE FROM approved_examples WHERE approved_at<?", (first.isoformat(),))
        conn.execute("DELETE FROM sheet_snapshots WHERE (spreadsheet_id,tab_gid) NOT IN (SELECT spreadsheet_id,tab_gid FROM sheet_rows)")
        conn.execute("INSERT INTO meta(key,value) VALUES('history_last_success',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (now_iso(),))


def refresh_six_month_history(today: date) -> dict:
    """Read all sources first; commit source snapshots and expiration atomically."""
    if today > datetime.now(TIME_ZONE).date():
        raise ValueError("Không đồng bộ ngày trong tương lai.")
    first, fetched = six_month_cutoff(today), now_iso()
    service = get_service(interactive=False)
    cids, tasks = _calendar_ids(list_calendars(service))
    if not cids or not tasks:
        raise ValueError("Không tìm thấy lịch Tasks hoặc các Calendar để đồng bộ.")
    batches = [(cid, _event_rows(cid, _get_events(service, cid, first, today),
                                 tasks, first, today, fetched)) for cid in cids]
    snapshots = [(cid, day.isoformat(), fetched) for cid in cids for day in _days(first, today)]
    spreadsheet = os.getenv("TOOL_CALENDAR_SPREADSHEET_ID", "").strip()
    if not spreadsheet:
        raise ValueError("Thiếu TOOL_CALENDAR_SPREADSHEET_ID; chưa thay đổi SQLite.")
    sheets_service = get_sheets_service()
    tabs = _sheet_tabs(sheets_service, spreadsheet, first, today)
    if not tabs:
        raise ValueError("Không có tab Sheets trong 6 tháng; chưa thay đổi SQLite.")
    sheet_rows, sheet_sources = _sheet_data(sheets_service, spreadsheet, tabs, first, today, fetched)
    _persist(first, today, batches, snapshots, sheet_rows, sheet_sources)
    missing = sorted(set(_expected_months(first, today)) - {t["title"] for t in tabs})
    return {"from": first.isoformat(), "to": today.isoformat(),
            "calendars": len(cids), "calendar_rows": sum(len(rows) for _, rows in batches),
            "sheet_tabs": [tab["title"] for tab in tabs], "sheet_rows": len(sheet_rows),
            "sheet_coverage_partial": bool(missing), "missing_sheet_tabs": missing,
            "sqlite_updated": True, "google_written": False}
