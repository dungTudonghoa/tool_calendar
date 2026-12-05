"""Human-approved, idempotent daily Google Calendar → December 2026 Sheet log.

The source is the Calendar schedule, NOT a verified completion report.
Column E (Hiệu suất) is never written; F/G remain blank until E is entered.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from .core import TIME_ZONE
from .private_files import write_private_text
from .sheet_layout import block_style_requests
from .google_calendar import CONFIG_DIR, SCOPES, get_service, list_calendars, list_events

SPREADSHEET_ID = os.getenv("TOOL_CALENDAR_SPREADSHEET_ID", "")
TARGET_TAB = "Tháng 12 (2026)"
TARGET_SHEET_ID = int(os.getenv("TOOL_CALENDAR_SHEET_GID", "1646448437"))
INITIAL_DATE = date(2026, 12, 3)
STATE_PATH = Path(os.environ.get("TOOL_CALENDAR_SYNC_STATE", "data/sheets_sync_state.json"))


@dataclass(frozen=True)
class LogEntry:
    key: str
    title: str
    day: date
    minutes: int
    notes: str
    start_time: datetime | None = None


def local_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, TIME_ZONE)
    return start, start + timedelta(days=1)


def event_log(event: dict[str, Any], calendar_id: str, day: date) -> LogEntry | None:
    if event.get("status") == "cancelled" or not event.get("start", {}).get("dateTime"):
        return None
    start_str = event["start"]["dateTime"]
    end_str = event.get("end", {}).get("dateTime")
    if not end_str:
        return None
    start = datetime.fromisoformat(start_str.replace("Z", "+00:00")).astimezone(TIME_ZONE)
    end = datetime.fromisoformat(end_str.replace("Z", "+00:00")).astimezone(TIME_ZONE)
    left, right = local_bounds(day)
    minutes = int(max(0, (min(right, end) - max(left, start)).total_seconds()) // 60)
    if not minutes:
        return None
    source_key = calendar_id + "|" + event["id"] + "|" + day.isoformat()
    key = hashlib.sha256(source_key.encode()).hexdigest()[:24]
    notes = "Nguồn: Google Calendar; chưa xác minh hoàn thành; sync_key=" + key
    return LogEntry(key, str(event.get("summary") or "(Không có tên)"),
                    day, minutes, notes, max(start, left))


def resolve_task_calendar_ids(service: Any, explicit_ids: list[str]) -> list[str]:
    if explicit_ids:
        return list(dict.fromkeys(explicit_ids))
    matched = [c["id"] for c in list_calendars(service)
               if c.get("summary", "").strip().lower() == "tasks"]
    if not matched:
        raise ValueError("Không tìm thấy lịch tên Tasks. Cung cấp --calendar-id để chọn nguồn.")
    if len(matched) > 1:
        raise ValueError("Có nhiều lịch tên Tasks. Chọn rõ bằng --calendar-id.")
    return matched


def collect_entries(service: Any, calendar_ids: list[str], day: date) -> list[LogEntry]:
    collected: list[LogEntry] = []
    for calendar_id in calendar_ids:
        events = list_events(service, calendar_id, day)
        for event in events:
            entry = event_log(event, calendar_id, day)
            if entry:
                collected.append(entry)
    return sorted(collected, key=lambda e: (
        e.start_time or datetime.combine(e.day, time.min, TIME_ZONE), e.key))


def get_sheets_service() -> Any:
    # Calendar auth refreshes the shared token before the additional Sheets client is built.
    get_service(interactive=False)
    token_path = Path(os.environ.get("GOOGLE_TOKEN_PATH", CONFIG_DIR / "token.json")).expanduser()
    credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    return build("sheets", "v4", credentials=credentials, cache_discovery=False)


def inspect_target(service: Any) -> tuple[int, int]:
    if not SPREADSHEET_ID:
        raise ValueError("Thiếu TOOL_CALENDAR_SPREADSHEET_ID trong cấu hình local.")
    result = service.spreadsheets().get(
        spreadsheetId=SPREADSHEET_ID, fields="sheets(properties(sheetId,title,gridProperties(rowCount)))"
    ).execute()
    matches = [s["properties"] for s in result.get("sheets", [])
               if s["properties"]["sheetId"] == TARGET_SHEET_ID
               and s["properties"]["title"] == TARGET_TAB]
    if len(matches) != 1:
        raise ValueError("Không tìm thấy đúng tab Tháng 12 (2026) với sheetId đã xác minh.")
    return matches[0]["sheetId"], matches[0]["gridProperties"]["rowCount"]


def existing_rows(service: Any, row_count: int) -> tuple[list[list[str]], set[str]]:
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID, range=f"'{TARGET_TAB}'!A1:H{row_count}",
        valueRenderOption="FORMATTED_VALUE",
    ).execute()
    rows = result.get("values", [])
    keys = set()
    for row in rows:
        if len(row) >= 8 and "sync_key=" in str(row[7]):
            keys.add(str(row[7]).split("sync_key=", 1)[1].split()[0].strip())
    return rows, keys


def append_start_row(rows: list[list[str]]) -> int:
    """Use the first row after all existing data; never overwrite template sections."""
    return max((i + 1 for i, row in enumerate(rows) if any(str(c).strip() for c in row)), default=0) + 1


def _sync_key(row: list[str]) -> str | None:
    if len(row) < 8 or "sync_key=" not in str(row[7]):
        return None
    return str(row[7]).split("sync_key=", 1)[1].split()[0].strip()


def _group_moves(group: list[tuple[int, str]], entries: dict[str, LogEntry]) -> list[dict]:
    """Sort only A:H; full-row moves would corrupt the separate month grid in L:N."""
    if len(group) < 2:
        return []
    original = [key for _, key in group]
    desired = sorted(original, key=lambda key: (
        entries[key].start_time or datetime.combine(entries[key].day, time.min, TIME_ZONE), key))
    if original == desired:
        return []
    first, last = group[0][0], group[-1][0] + 1
    order = {key: rank for rank, key in enumerate(desired, 1)}
    return [
        {"updateCells": {
            "start": {"sheetId": TARGET_SHEET_ID, "rowIndex": first, "columnIndex": 0},
            "rows": [{"values": [{"userEnteredValue": {"numberValue": order[key]}}]}
                     for _, key in group], "fields": "userEnteredValue"}},
        {"sortRange": {
            "range": {"sheetId": TARGET_SHEET_ID, "startRowIndex": first,
                      "endRowIndex": last, "startColumnIndex": 0, "endColumnIndex": 8},
            "sortSpecs": [{"dimensionIndex": 0, "sortOrder": "ASCENDING"}]}},
        {"updateCells": {
            "start": {"sheetId": TARGET_SHEET_ID, "rowIndex": first, "columnIndex": 5},
            "rows": [{"values": [
                {"userEnteredValue": {"formulaValue":
                    f'=IF(E{first + n + 1}="","",D{first + n + 1}*E{first + n + 1})'}},
                {"userEnteredValue": {"formulaValue":
                    f'=IF(E{first + n + 1}="","",D{first + n + 1}-F{first + n + 1})'}},
            ]} for n in range(len(group))], "fields": "userEnteredValue"}},
    ]


def reorder_requests(rows: list[list[str]], entries: list[LogEntry]) -> list[dict]:
    """Reorder only contiguous, recognized rows, moving entire rows incl. human E."""
    by_key = {entry.key: entry for entry in entries}
    requests: list[dict] = []
    group: list[tuple[int, str]] = []
    for index, row in enumerate([*rows, []]):
        key = _sync_key(row)
        if key in by_key:
            group.append((index, key))
        else:
            requests.extend(_group_moves(group, by_key))
            group = []
    return requests


def sheet_serial(day: date) -> int:
    return (day - date(1899, 12, 30)).days


def build_requests(entries: list[LogEntry], start_row: int, grid_rows: int) -> list[dict[str, Any]]:
    """Append a separated header → tasks → daily summary block."""
    if not entries:
        return []
    data_start = start_row + 1
    last_row = data_start + len(entries)
    requests: list[dict[str, Any]] = []
    if last_row > grid_rows:
        requests.append({"appendDimension": {
            "sheetId": TARGET_SHEET_ID, "dimension": "ROWS",
            "length": last_row - grid_rows,
        }})
    left_rows, right_rows = [], []
    for index, entry in enumerate(entries):
        row = data_start + index
        left_rows.append({"values": [
            {"userEnteredValue": {"numberValue": index + 1}},
            {"userEnteredValue": {"stringValue": entry.title}},
            {"userEnteredValue": {"numberValue": sheet_serial(entry.day)}},
            {"userEnteredValue": {"numberValue": entry.minutes}},
        ]})
        right_rows.append({"values": [
            {"userEnteredValue": {"formulaValue": f'=IF(E{row}="","",D{row}*E{row})'}},
            {"userEnteredValue": {"formulaValue": f'=IF(E{row}="","",D{row}-F{row})'}},
            {"userEnteredValue": {"stringValue": entry.notes}},
        ]})
    requests.extend(block_style_requests(TARGET_SHEET_ID, start_row, len(entries)))
    requests.extend([
        {"updateCells": {"start": {"sheetId": TARGET_SHEET_ID,
                                    "rowIndex": data_start - 1, "columnIndex": 0},
                         "rows": left_rows, "fields": "userEnteredValue"}},
        {"updateCells": {"start": {"sheetId": TARGET_SHEET_ID,
                                    "rowIndex": data_start - 1, "columnIndex": 5},
                         "rows": right_rows, "fields": "userEnteredValue"}},
    ])
    return requests


def sync_day(calendar: Any, sheets: Any, calendar_ids: list[str], day: date,
             apply: bool) -> dict[str, Any]:
    if day.year != 2026 or day.month != 12:
        raise ValueError("MVP chỉ ghi tab Tháng 12 (2026); không tự tạo tab tháng khác.")
    entries = collect_entries(calendar, calendar_ids, day)
    sheet_id, grid_rows = inspect_target(sheets)
    rows, known = existing_rows(sheets, grid_rows)
    pending = [entry for entry in entries if entry.key not in known]
    starting = append_start_row(rows) + 1  # Leave one blank separator row.
    if apply:
        requests = reorder_requests(rows, entries)
        requests.extend(build_requests(pending, starting, grid_rows))
        if requests:
            sheets.spreadsheets().batchUpdate(
                spreadsheetId=SPREADSHEET_ID, body={"requests": requests}
            ).execute()
    return {
        "day": day.isoformat(), "source_events": len(entries), "new_rows": len(pending),
        "start_row": starting, "applied": apply, "sheet_id": sheet_id,
    }


def read_last_synced(path: Path) -> date | None:
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return date.fromisoformat(raw["last_synced_date"])


def write_last_synced(path: Path, day: date) -> None:
    write_private_text(path, json.dumps({"last_synced_date": day.isoformat()}) + "\n")


def completed_day(today: date) -> date:
    """Only report on fully completed local days (D-1)."""
    return today - timedelta(days=1)


def dates_to_sync(last_synced: date | None, until: date,
                  first: date = INITIAL_DATE) -> list[date]:
    start = max(first, last_synced + timedelta(days=1)) if last_synced else first
    last = min(until, date(2026, 12, 31))
    if start > last:
        return []
    return [start + timedelta(days=n) for n in range((last - start).days + 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Google Calendar → Tháng 12 (2026)")
    parser.add_argument("--date", type=date.fromisoformat, help="Chạy lại một ngày cụ thể")
    parser.add_argument("--calendar-id", action="append", default=[], help="Có thể lặp lại")
    parser.add_argument("--apply", action="store_true", help="Cho phép ghi vào Google Sheets")
    args = parser.parse_args()
    today = datetime.now(TIME_ZONE).date()
    until = args.date or completed_day(today)
    if until >= today:
        parser.error("Chỉ chốt ngày đã kết thúc; không chốt ngày hôm nay hoặc tương lai.")
    calendar = get_service(interactive=False)
    sheets = get_sheets_service()
    source_ids = resolve_task_calendar_ids(calendar, args.calendar_id)
    last_synced = read_last_synced(STATE_PATH) if args.date is None else None
    days = [args.date] if args.date else dates_to_sync(last_synced, until)
    for day in days:
        result = sync_day(calendar, sheets, source_ids, day, args.apply)
        print(json.dumps(result, ensure_ascii=False))
        if args.apply and args.date is None:
            # Advance only after Google confirms each day's batch write.
            write_last_synced(STATE_PATH, day)


if __name__ == "__main__":
    main()
