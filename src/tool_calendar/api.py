"""Local FastAPI backend for a one-page Google Calendar companion.

Start with:
    uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000
This is a single-user localhost application, not an Internet-facing service.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .private_files import write_private_text
from .security import security_headers

from .ai import suggest_four_steps
from .suggestions import approved_count, choose_outline, remember_approved
from .ai_drafts import apply_draft, dismiss_draft, edit_draft, list_drafts, preflight_draft, stage_proposals
from .context_builder import build_context
from .monthly_goals import list_monthly_goals, save_monthly_goals
from .data_pipeline import refresh_day
from .database import connect
from .learning import (
    delete_decision, delete_feedback, disable_pattern, learning_summary, list_feedback,
    save_feedback,
)
from .core import (
    TIME_ZONE, Goal, busy_periods, event_marker,
    plan_day, proposal_for, todo_description, valid_todo_description,
)
from .google_calendar import (
    CONFIG_DIR, SCOPES, create_proposal, enrich_existing_event,
    events_from_calendars, get_service, list_calendars, list_events,
)
from .storage import load_goals, new_goal, save_goals
from .sheets_sync import get_sheets_service, resolve_task_calendar_ids, sync_day


app = FastAPI(title="Tool Calendar", version="0.4.1")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("SESSION_SECRET") or secrets.token_urlsafe(32),
    same_site="lax", session_cookie="tool_calendar_session",
    https_only=False,  # Loopback HTTP only; do not expose this service publicly.
)
app.middleware("http")(security_headers)
app.add_middleware(TrustedHostMiddleware,
                   allowed_hosts=["localhost", "127.0.0.1", "testserver"],
                   www_redirect=False)


class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    outcome: str = Field(min_length=1, max_length=450)
    estimated_minutes: int = Field(default=120, ge=20, le=480)
    priority: int = Field(default=3, ge=1, le=5)
    deadline: date | None = None


class GoalToggle(BaseModel):
    active: bool


class PlanInput(BaseModel):
    day: date
    start_hour: int = Field(default=8, ge=0, le=23)
    end_hour: int = Field(default=18, ge=1, le=24)
    max_goals: int = Field(default=3, ge=1, le=20)
    busy_calendar_ids: list[str] = Field(default_factory=list, max_length=30)
    target_calendar_id: str | None = None
    use_ai: bool = False


class EventCreate(BaseModel):
    calendar_id: str = Field(min_length=1)
    goal_id: str = Field(min_length=1)
    start: datetime
    description: str = Field(min_length=1, max_length=16000)
    busy_calendar_ids: list[str] = Field(default_factory=list, max_length=30)


class EnrichPreview(BaseModel):
    calendar_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    outcome: str = Field(min_length=1, max_length=450)
    use_ai: bool = False


class RememberTodo(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=16000)


class DataRefresh(BaseModel):
    day: date


class SheetSyncInput(BaseModel):
    day: date


class DraftImport(BaseModel):
    day: date
    items: list[dict[str, Any]] = Field(min_length=1, max_length=5)


class MonthlyGoalsInput(BaseModel):
    items: list[str] = Field(max_length=30)


class DraftEdit(BaseModel):
    description: str = Field(min_length=1, max_length=16000)
    title: str | None = Field(default=None, min_length=1, max_length=180)
    start_at: str | None = None
    end_at: str | None = None


class FeedbackInput(BaseModel):
    calendar_id: str = Field(min_length=1, max_length=320)
    event_id: str = Field(min_length=1, max_length=320)
    day: date
    result: str = Field(min_length=1, max_length=20)
    todo_quality: str = Field(min_length=1, max_length=20)
    reason: str = Field(default="none", max_length=20)
    actual_minutes: int | None = Field(default=None, ge=0, le=1440)


class PatternToggle(BaseModel):
    disabled: bool


class EnrichApply(BaseModel):
    calendar_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    expected_description: str
    block: str = Field(min_length=1, max_length=16000)


def api_error(exc: Exception) -> HTTPException:
    """Do not expose credentials, OAuth query strings or verbose service errors."""
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, (ValueError, KeyError)):
        return HTTPException(status_code=400, detail=str(exc))
    return HTTPException(status_code=502, detail="Không kết nối được với dịch vụ. Kiểm tra cấu hình hoặc thử lại.")


def connected_service() -> Any:
    try:
        return get_service(interactive=False)
    except Exception as exc:
        raise HTTPException(
            status_code=401, detail="Chưa kết nối Google Calendar. Hãy đăng nhập trước."
        ) from exc


def goal_dict(goal: Goal) -> dict[str, Any]:
    return goal.to_dict()


def proposal_dict(p: Any) -> dict[str, Any]:
    return {
        "goal": goal_dict(p.goal),
        "start": p.start.isoformat(),
        "end": p.end.isoformat(),
        "description": todo_description(p),
        "steps": [
            {"title": s.title, "deliverable": s.deliverable,
             "minutes": s.minutes, "due": s.due.isoformat()}
            for s in p.steps
        ],
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "timezone": TIME_ZONE.key,
        "ai_available": bool(os.environ.get("OPENAI_API_KEY")),
        "version": "0.4.1",
    }


@app.get("/api/sheets/status")
def sheets_status() -> dict[str, Any]:
    """Read-only status. A configured destination does NOT prove the timer is enabled."""
    sheet_id = os.environ.get("TOOL_CALENDAR_SPREADSHEET_ID", "").strip()
    gid = os.environ.get("TOOL_CALENDAR_SHEET_GID", "1646448437").strip()
    valid = bool(re.fullmatch(r"[A-Za-z0-9_-]+", sheet_id) and gid.isdigit())
    link = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit#gid={gid}" if valid else None
    state_path = Path(os.environ.get("TOOL_CALENDAR_SYNC_STATE", "data/sheets_sync_state.json"))
    last_synced = None
    if state_path.is_file():
        try:
            marker = json.loads(state_path.read_text(encoding="utf-8"))
            last_synced = date.fromisoformat(marker["last_synced_date"]).isoformat()
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return {
        "configured": bool(link), "sheet_url": link,
        "last_synced_date": last_synced, "schedule": "00:10 Asia/Ho_Chi_Minh",
    }


@app.post("/api/sheets/sync")
def sheets_sync_now(payload: SheetSyncInput) -> dict[str, Any]:
    """Explicit on-demand Calendar → Sheets write; independent of nightly checkpoint."""
    today = datetime.now(TIME_ZONE).date()
    if payload.day > today:
        raise HTTPException(status_code=400, detail="Không thể đồng bộ ngày trong tương lai.")
    if (payload.day.year, payload.day.month) != (2026, 12):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ tab Tháng 12 (2026).")
    calendar = connected_service()
    try:
        ids = resolve_task_calendar_ids(calendar, [])
        return sync_day(calendar, get_sheets_service(), ids, payload.day, apply=True)
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/auth/status")
def auth_status() -> dict[str, Any]:
    try:
        get_service(interactive=False)
        return {"connected": True}
    except Exception:
        return {"connected": False}


@app.get("/api/auth/connect")
def auth_connect(request: Request) -> RedirectResponse:
    """Server-side installed-app OAuth for the loopback-only local service."""
    from google_auth_oauthlib.flow import Flow

    credentials_path = Path(
        os.environ.get("GOOGLE_CREDENTIALS_PATH", "credentials.json")
    ).expanduser()
    if not credentials_path.is_file():
        raise HTTPException(
            status_code=400,
            detail="Thiếu credentials.json OAuth Desktop. Xem hướng dẫn trong README.",
        )
    redirect_uri = os.getenv(
        "GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/auth/callback"
    )
    flow = Flow.from_client_secrets_file(
        str(credentials_path), scopes=SCOPES, redirect_uri=redirect_uri,
        autogenerate_code_verifier=True,
    )
    url, state = flow.authorization_url(
        access_type="offline", prompt="consent", include_granted_scopes="true"
    )
    request.session["google_oauth_state"] = state
    request.session["google_code_verifier"] = flow.code_verifier
    return RedirectResponse(url)


@app.get("/api/auth/callback")
def auth_callback(request: Request) -> RedirectResponse:
    """Verify state, exchange code, then keep refresh token on the local machine."""
    from google_auth_oauthlib.flow import Flow

    oauth_state = request.session.pop("google_oauth_state", None)
    code_verifier = request.session.pop("google_code_verifier", None)
    if not code_verifier or not oauth_state or not secrets.compare_digest(
        oauth_state, str(request.query_params.get("state") or "")
    ):
        raise HTTPException(status_code=400, detail="OAuth state không hợp lệ.")
    credentials_path = Path(
        os.environ.get("GOOGLE_CREDENTIALS_PATH", "credentials.json")
    ).expanduser()
    flow = Flow.from_client_secrets_file(
        str(credentials_path), scopes=SCOPES, state=oauth_state,
        code_verifier=code_verifier,
        redirect_uri=os.getenv(
            "GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/auth/callback"
        ),
    )
    try:
        # oauthlib rejects HTTP callback URLs, even for localhost; Google
        # InstalledAppFlow uses the same HTTPS-for-parsing workaround.
        # The actual redirect URI and browser callback remain HTTP loopback.
        authorization_response = str(request.url.replace(scheme="https"))
        flow.fetch_token(authorization_response=authorization_response)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Google OAuth chưa được xác nhận.") from exc

    token_file = Path(os.environ.get(
        "GOOGLE_TOKEN_PATH", CONFIG_DIR / "token.json"
    )).expanduser()
    write_private_text(token_file, flow.credentials.to_json())
    return RedirectResponse(os.environ.get(
        "FRONTEND_ORIGIN", "http://localhost:5173"
    ))


@app.get("/api/calendars")
def calendars() -> dict[str, Any]:
    try:
        service = connected_service()
        items = list_calendars(service)
        return {
            "items": [
                {"id": c["id"], "name": c.get("summary", c["id"]),
                 "color": c.get("backgroundColor", "#7c7b9a"),
                 "selected": bool(c.get("selected", False)),
                 "writable": c.get("accessRole") in ("owner", "writer"),
                 "primary": bool(c.get("primary", False))}
                for c in items
            ]
        }
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/goals")
def goals() -> dict[str, Any]:
    try:
        return {"items": [goal_dict(goal) for goal in load_goals()]}
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/goals", status_code=201)
def add_goal(payload: GoalCreate) -> dict[str, Any]:
    try:
        current = load_goals()
        goal = new_goal(
            payload.title, payload.outcome, payload.estimated_minutes,
            payload.priority, payload.deadline.isoformat() if payload.deadline else "",
        )
        current.append(goal)
        save_goals(current)
        return goal_dict(goal)
    except Exception as exc:
        raise api_error(exc) from exc


@app.patch("/api/goals/{goal_id}")
def toggle_goal(goal_id: str, payload: GoalToggle) -> dict[str, Any]:
    goals_list = load_goals()
    if not any(goal.id == goal_id for goal in goals_list):
        raise HTTPException(status_code=404, detail="Không tìm thấy công việc.")
    updated = [
        Goal.from_dict({**g.to_dict(), "active": payload.active}) if g.id == goal_id else g
        for g in goals_list
    ]
    save_goals(updated)
    return {"items": [goal_dict(goal) for goal in updated]}


@app.delete("/api/goals/{goal_id}")
def delete_goal(goal_id: str) -> dict[str, bool]:
    items = load_goals()
    if not any(goal.id == goal_id for goal in items):
        raise HTTPException(status_code=404, detail="Không tìm thấy công việc.")
    save_goals([goal for goal in items if goal.id != goal_id])
    return {"deleted": True}


@app.post("/api/plan")
def generate_plan(payload: PlanInput) -> dict[str, Any]:
    if payload.start_hour >= payload.end_hour:
        raise HTTPException(status_code=400, detail="Giờ kết thúc phải sau giờ bắt đầu.")
    service = None
    try:
        service = get_service(interactive=False)
    except Exception:
        pass
    try:
        busy_ids = list(dict.fromkeys(
            payload.busy_calendar_ids +
            ([payload.target_calendar_id] if payload.target_calendar_id else [])
        ))
        busy = events_from_calendars(
            service, busy_ids, payload.day,
        ) if service and busy_ids else []
        plans, skipped = plan_day(
            load_goals(), payload.day, busy,
            now=datetime.now(TIME_ZONE), start_hour=payload.start_hour,
            end_hour=payload.end_hour, max_goals=payload.max_goals,
        )
        if payload.use_ai and not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("Chưa cấu hình AI API key.")
        items = []
        for plan in plans:
            outline, source = (suggest_four_steps(plan.goal), "AI") if payload.use_ai else choose_outline(plan.goal)
            updated = proposal_for(plan.goal, plan.start, outline)
            items.append({**proposal_dict(updated), "suggestion_source": source})
        return {
            "items": items,
            "skipped": skipped,
            "calendar_connected": service is not None,
            "busy_calendars_checked": busy_ids if service is not None else [],
        }
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/calendar/events", status_code=201)
def save_event(payload: EventCreate) -> dict[str, Any]:
    """Revalidate occupied slots on every selected calendar at write time."""
    service = connected_service()
    goal = next((g for g in load_goals()
                 if g.id == payload.goal_id and g.active), None)
    if goal is None:
        raise HTTPException(status_code=404, detail="Công việc không còn tồn tại hoặc đã tắt.")
    if payload.start.tzinfo is None:
        raise HTTPException(status_code=400, detail="Thời gian phải có múi giờ.")
    start = payload.start.astimezone(TIME_ZONE)
    if start < datetime.now(TIME_ZONE):
        raise HTTPException(status_code=409, detail="Khung giờ bắt đầu đã qua. Hãy tạo lại đề xuất.")
    if not valid_todo_description(payload.description):
        raise HTTPException(
            status_code=400,
            detail="Mô tả cần dạng Kq: / Todo: và đúng 4 dòng bắt đầu bằng '- '.",
        )
    p = proposal_for(goal, start)
    try:
        ids = list(dict.fromkeys(payload.busy_calendar_ids + [payload.calendar_id]))
        existing = events_from_calendars(service, ids, p.start.date())
        if any(event_marker(event) == goal.id for event in existing):
            raise HTTPException(status_code=409, detail="Công việc đã có trên lịch.")
        if any(left < p.end and p.start < right for left, right in busy_periods(existing)):
            raise HTTPException(
                status_code=409,
                detail="Khung giờ vừa bị chiếm. Hãy tạo lại đề xuất.",
            )
        event = create_proposal(service, payload.calendar_id, p, payload.description)
        # The Calendar write succeeded; failure to persist a private example
        # must never turn a successful event creation into a retryable error.
        try:
            learned = remember_approved(goal.title, payload.description)
        except (OSError, ValueError, TypeError):
            learned = False
        return {
            "learned": learned,
            "id": event.get("id"),
            "url": event.get("htmlLink"),
            "summary": event.get("summary"),
        }
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/calendar/events")
def read_events(calendar_id: str, day: date) -> dict[str, Any]:
    service = connected_service()
    try:
        items = list_events(service, calendar_id, day)
        return {
            "items": [
                {
                    "id": e["id"], "summary": e.get("summary", "(Không có tên)"),
                    "description": e.get("description") or "",
                    "start": e.get("start", {}).get("dateTime"),
                    "end": e.get("end", {}).get("dateTime"),
                    "url": e.get("htmlLink"),
                    "all_day": bool(e.get("start", {}).get("date")),
                }
                for e in items if e.get("status") != "cancelled"
            ]
        }
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/calendar/enrich-preview")
def enrich_preview(payload: EnrichPreview) -> dict[str, Any]:
    service = connected_service()
    try:
        event = service.events().get(
            calendarId=payload.calendar_id, eventId=payload.event_id
        ).execute()
        start_raw = (event.get("start") or {}).get("dateTime")
        end_raw = (event.get("end") or {}).get("dateTime")
        if not start_raw or not end_raw:
            raise ValueError("Chỉ hỗ trợ sự kiện có giờ bắt đầu/kết thúc cụ thể.")
        start = datetime.fromisoformat(start_raw.replace("Z", "+00:00")).astimezone(TIME_ZONE)
        end = datetime.fromisoformat(end_raw.replace("Z", "+00:00")).astimezone(TIME_ZONE)
        minutes = round((end - start).total_seconds() / 60)
        if not 20 <= minutes <= 480:
            raise ValueError("Sự kiện phải dài từ 20 đến 480 phút.")
        goal = Goal(
            id=f"event_{payload.event_id}",
            title=event.get("summary") or "Công việc",
            outcome=payload.outcome, estimated_minutes=minutes,
        )
        outline, source = (suggest_four_steps(goal), "AI") if payload.use_ai else choose_outline(goal)
        proposal = proposal_for(goal, start, outline)
        return {
            "suggestion_source": source,
            "block": todo_description(proposal),
            "expected_description": event.get("description") or "",
            "summary": goal.title, "start": start.isoformat(),
            "end": end.isoformat(),
        }
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/calendar/enrich")
def apply_enrich(payload: EnrichApply) -> dict[str, Any]:
    service = connected_service()
    if not valid_todo_description(payload.block):
        raise HTTPException(
            status_code=400,
            detail="Nội dung cần Kq: / Todo: và đúng 4 dòng '- '.",
        )
    try:
        event = enrich_existing_event(
            service, payload.calendar_id, payload.event_id,
            payload.block, payload.expected_description,
        )
        try:
            learned = remember_approved(event.get("summary") or "", payload.block)
        except (OSError, ValueError, TypeError):
            learned = False
        return {"updated": True, "learned": learned, "url": event.get("htmlLink")}
    except Exception as exc:
        raise api_error(exc) from exc



@app.get("/api/suggestions/status")
def suggestions_status() -> dict[str, int]:
    try:
        return {"approved_examples": approved_count()}
    except (OSError, ValueError):
        return {"approved_examples": 0}


@app.post("/api/suggestions/remember")
def remember_todo(payload: RememberTodo) -> dict[str, bool]:
    """Explicitly save a manually copied/reviewed template; no Google write."""
    try:
        return {"saved": remember_approved(payload.title, payload.description)}
    except Exception as exc:
        raise api_error(exc) from exc



@app.get("/api/monthly-goals")
def monthly_goals_read(month: str) -> dict[str, Any]:
    try:
        return {"month": month, "items": list_monthly_goals(month)}
    except Exception as exc:
        raise api_error(exc) from exc


@app.put("/api/monthly-goals")
def monthly_goals_write(month: str, payload: MonthlyGoalsInput) -> dict[str, Any]:
    """Only user-initiated local SQLite changes; never writes Google."""
    try:
        return {"month": month, "items": save_monthly_goals(month, payload.items)}
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/data/context")
def data_context(day: date) -> dict[str, Any]:
    try:
        return build_context(day)
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/data/refresh")
def data_refresh(payload: DataRefresh) -> dict[str, Any]:
    """User-initiated Google READ only; never mutates Calendar or Sheet."""
    try:
        return refresh_day(payload.day)
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/ai/drafts")
def ai_drafts(day: date) -> dict[str, Any]:
    try:
        return {"items": list_drafts(day)}
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/ai/drafts/import")
def import_ai_drafts(payload: DraftImport) -> dict[str, Any]:
    """Stage reviewed ChatGPT JSON in local SQLite; never call Google writes."""
    try:
        ids = stage_proposals(payload.day, payload.items)
        return {"staged_ids": ids, "count": len(ids), "google_written": False}
    except Exception as exc:
        raise api_error(exc) from exc


@app.patch("/api/ai/drafts/{draft_id}")
def update_ai_draft(draft_id: str, payload: DraftEdit) -> dict[str, bool]:
    if not re.fullmatch(r"[0-9a-f]{32}", draft_id):
        raise HTTPException(status_code=400, detail="Mã đề xuất không hợp lệ.")
    try:
        return {"saved": edit_draft(draft_id, payload.description, payload.title,
                                 payload.start_at, payload.end_at)}
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/ai/drafts/{draft_id}/dismiss")
def reject_ai_draft(draft_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{32}", draft_id):
        raise HTTPException(status_code=400, detail="Mã đề xuất không hợp lệ.")
    try:
        return dismiss_draft(draft_id)
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/ai/drafts/{draft_id}/preflight")
def check_ai_draft(draft_id: str) -> dict[str, Any]:
    """Google READ only; do not treat preflight as approval."""
    if not re.fullmatch(r"[0-9a-f]{32}", draft_id):
        raise HTTPException(status_code=400, detail="Mã đề xuất không hợp lệ.")
    try:
        return preflight_draft(draft_id)
    except Exception as exc:
        raise api_error(exc) from exc


@app.post("/api/ai/drafts/{draft_id}/apply")
def approve_ai_draft(draft_id: str) -> dict[str, Any]:
    """ONLY an explicit local UI confirmation should call this write endpoint."""
    if not re.fullmatch(r"[0-9a-f]{32}", draft_id):
        raise HTTPException(status_code=400, detail="Mã đề xuất không hợp lệ.")
    try:
        return apply_draft(draft_id)
    except Exception as exc:
        raise api_error(exc) from exc


@app.get("/api/learning/events")
def learning_events(day: date) -> dict[str, Any]:
    """Only a small list of cached Tasks events used for feedback; no Calendar browse UI."""
    with connect() as conn:
        rows = conn.execute("""
            SELECT calendar_id,event_id,title,start_at,end_at
            FROM calendar_events
            WHERE day=? AND title!='(Bận)' AND all_day=0
              AND start_at IS NOT NULL AND end_at IS NOT NULL
            ORDER BY start_at,event_id LIMIT 100
        """, (day.isoformat(),)).fetchall()
    return {"items": [
        {"calendar_id": row["calendar_id"], "event_id": row["event_id"],
         "title": row["title"], "start": row["start_at"], "end": row["end_at"]}
        for row in rows
    ]}


@app.get("/api/learning/summary")
def learning_read_summary() -> dict[str, Any]:
    return learning_summary()


@app.get("/api/learning/feedback")
def learning_read_feedback() -> dict[str, Any]:
    return {"items": list_feedback()}


@app.post("/api/learning/feedback")
def learning_submit_feedback(payload: FeedbackInput) -> dict[str, Any]:
    """Google READ to verify the event; update only local SQLite."""
    service = connected_service()
    try:
        event = service.events().get(
            calendarId=payload.calendar_id, eventId=payload.event_id
        ).execute()
        return save_feedback(
            payload.calendar_id, payload.event_id, payload.day, event,
            payload.result, payload.todo_quality, payload.reason,
            payload.actual_minutes)
    except Exception as exc:
        raise api_error(exc) from exc


@app.delete("/api/learning/feedback/{feedback_id}")
def learning_remove_feedback(feedback_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{32}", feedback_id):
        raise HTTPException(status_code=400, detail="Mã phản hồi không hợp lệ.")
    try:
        return delete_feedback(feedback_id)
    except Exception as exc:
        raise api_error(exc) from exc


@app.delete("/api/learning/decisions/{draft_id}")
def learning_delete_decision(draft_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{32}", draft_id):
        raise HTTPException(status_code=400, detail="Mã quyết định không hợp lệ.")
    try:
        return delete_decision(draft_id)
    except Exception as exc:
        raise api_error(exc) from exc


@app.patch("/api/learning/patterns/{fingerprint}")
def learning_toggle_pattern(fingerprint: str, payload: PatternToggle) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise HTTPException(status_code=400, detail="Mã mẫu học không hợp lệ.")
    try:
        return disable_pattern(fingerprint, payload.disabled)
    except Exception as exc:
        raise api_error(exc) from exc


static_dir = Path(__file__).resolve().parent / "static"
if static_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="frontend")
