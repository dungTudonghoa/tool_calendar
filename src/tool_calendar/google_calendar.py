"""Google Calendar OAuth and event adapters. Writes are user-initiated."""
from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from .core import BEGIN, END, Proposal, merge_description, todo_description, TIME_ZONE

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]
CONFIG_DIR = Path.home() / ".config" / "tool_calendar"


def get_service(interactive: bool = False) -> Any:
    """Authorize using local desktop OAuth. Nothing opens unless interactive=True."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    token_file = Path(os.environ.get("GOOGLE_TOKEN_PATH", CONFIG_DIR / "token.json")).expanduser()
    client_file = Path(os.environ.get("GOOGLE_CREDENTIALS_PATH", "credentials.json")).expanduser()
    credentials = None
    if token_file.exists():
        credentials = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    if not credentials or not credentials.valid:
        if not interactive:
            raise RuntimeError("Chưa kết nối Google. Bấm Kết nối Google Calendar ở thanh bên.")
        if not client_file.exists():
            raise FileNotFoundError(
                f"Thiếu {client_file}. Tạo OAuth Client ID loại Desktop và tải JSON từ Google Cloud."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(client_file), SCOPES)
        credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(credentials.to_json(), encoding="utf-8")
    os.chmod(token_file, 0o600)
    return build("calendar", "v3", credentials=credentials, cache_discovery=False)


def list_calendars(service: Any) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    page_token = None
    while True:
        payload = service.calendarList().list(pageToken=page_token, maxResults=250).execute()
        entries.extend(payload.get("items", []))
        page_token = payload.get("nextPageToken")
        if not page_token:
            return entries


def list_events(service: Any, calendar_id: str, day: date) -> list[dict[str, Any]]:
    """Fetch all events touching a local day (supports pagination and all-day)."""
    begin = datetime.combine(day, time.min, TIME_ZONE)
    finish = begin + timedelta(days=1)
    items: list[dict[str, Any]] = []
    token = None
    while True:
        params = dict(
            calendarId=calendar_id, timeMin=begin.isoformat(),
            timeMax=finish.isoformat(), singleEvents=True,
            showDeleted=False, maxResults=2500,
        )
        if token:
            params["pageToken"] = token
        result = service.events().list(**params).execute()
        items.extend(result.get("items", []))
        token = result.get("nextPageToken")
        if not token:
            return items


def events_from_calendars(service: Any, calendar_ids: list[str], day: date) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for calendar_id in dict.fromkeys(calendar_ids):
        events.extend(list_events(service, calendar_id, day))
    return events


def create_proposal(service: Any, calendar_id: str, proposal: Proposal, description: str | None = None) -> dict[str, Any]:
    """Check for duplicates immediately before creating a single event."""
    current = list_events(service, calendar_id, proposal.start.date())
    goal_id = proposal.goal.id
    from .core import event_marker
    if any(event_marker(event) == goal_id for event in current):
        raise ValueError("Công việc này đã tồn tại trong lịch đích; không tạo bản sao.")
    body = {
        "summary": f"[SMART] {proposal.goal.title}",
        "start": {"dateTime": proposal.start.isoformat(), "timeZone": TIME_ZONE.key},
        "end": {"dateTime": proposal.end.isoformat(), "timeZone": TIME_ZONE.key},
        "description": description if description is not None else todo_description(proposal),
        "extendedProperties": {"private": {
            "tool_calendar_goal_id": goal_id,
            "tool_calendar_date": proposal.start.date().isoformat(),
        }},
        "transparency": "opaque",
    }
    return service.events().insert(calendarId=calendar_id, body=body, sendUpdates="none").execute()


def enrich_existing_event(
    service: Any,
    calendar_id: str,
    event_id: str,
    block: str,
    expected_description: str,
) -> dict[str, Any]:
    """Preserve event metadata and external notes; protect against stale edits."""
    if BEGIN not in block or END not in block:
        raise ValueError("Nội dung TODO SMART chưa đúng cấu trúc.")
    event = service.events().get(calendarId=calendar_id, eventId=event_id).execute()
    actual = event.get("description") or ""
    if actual != expected_description:
        raise ValueError("Mô tả sự kiện đã thay đổi. Tải lại trước khi cập nhật.")
    updated = merge_description(actual, block)
    if updated == actual:
        return event
    return service.events().patch(
        calendarId=calendar_id, eventId=event_id,
        body={"description": updated}, sendUpdates="none",
    ).execute()
