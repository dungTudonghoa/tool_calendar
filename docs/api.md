# API specification

**Implemented transport:** HTTP JSON via FastAPI under `/api`. No gRPC service or protobuf schema exists yet. Code in `src/tool_calendar/api.py` is the authoritative interface. Do not implement or document imaginary protobuf RPCs.

## Common conventions

- Requests/responses: `application/json`.
- Datetimes: timezone-aware RFC 3339 / ISO 8601, e.g. `2026-12-07T09:00:00+07:00`.
- Dates: `YYYY-MM-DD`, interpreted in `Asia/Ho_Chi_Minh`.
- Google OAuth tokens: server-side only.
- Errors: JSON `{"detail":"message"}`; typical codes 400, 401, 404, 409, 502.
- This API is single-user and is only safe on loopback; it **has no public-client authentication**.

## Implemented endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service/timezone/AI flag |
| GET | `/api/auth/status` | Whether Google OAuth is available |
| GET | `/api/auth/connect` | Begin Google OAuth redirect |
| GET | `/api/auth/callback` | Exchange Google OAuth code |
| GET | `/api/calendars` | List accessible calendars and write permission |
| GET | `/api/goals` | Get locally stored major goals |
| POST | `/api/goals` | Create a goal |
| PATCH | `/api/goals/{goal_id}` | Set goal's active state |
| DELETE | `/api/goals/{goal_id}` | Remove goal from local backlog |
| POST | `/api/plan` | Preview SMART proposals for a day |
| POST | `/api/calendar/events` | Explicitly create one confirmed event |
| GET | `/api/calendar/events` | Read events of selected calendar/day |
| POST | `/api/calendar/enrich-preview` | Prepare description change |
| POST | `/api/calendar/enrich` | Explicitly patch description only |

## HTTP contract examples

### POST /api/goals

```json
{
  "title": "Chuẩn bị seminar",
  "outcome": "01 bộ slide 15 trang và một demo chạy được",
  "estimated_minutes": 120,
  "priority": 4,
  "deadline": "2026-12-10"
}
```

Response 201: `Goal` object, with generated `id` and `active: true`.

### POST /api/plan

```json
{
  "day": "2026-12-07",
  "start_hour": 8,
  "end_hour": 18,
  "max_goals": 3,
  "busy_calendar_ids": ["primary"],
  "target_calendar_id": "primary",
  "use_ai": false
}
```

Response 200:

```json
{
  "items": [
    {
      "goal": {
        "id": "demo",
        "title": "Chuẩn bị seminar",
        "outcome": "01 bộ slide 15 trang và một demo chạy được",
        "estimated_minutes": 120,
        "priority": 4,
        "deadline": "",
        "active": true
      },
      "start": "2026-12-07T08:00:00+07:00",
      "end": "2026-12-07T10:00:00+07:00",
      "description": "Kq: Kết quả\\nTodo:\\n- Việc 1\\n- Việc 2\\n- Việc 3\\n- Việc 4",
      "steps": [
        {"title":"Xác định...", "deliverable":"01 checklist", "minutes":20, "due":"2026-12-07T08:20:00+07:00"}
      ]
    }
  ],
  "skipped": [],
  "calendar_connected": false,
  "busy_calendars_checked": []
}
```

The `steps` shown above are abbreviated for brevity; runtime always returns **exactly four**.

### POST /api/calendar/events

```json
{
  "calendar_id": "primary",
  "goal_id": "demo",
  "start": "2026-12-07T08:00:00+07:00",
  "description": "Kq: 01 bộ slide\\nTodo:\\n- Chốt nội dung\\n- Chuẩn bị tư liệu\\n- Làm slide\\n- Kiểm tra",
  "busy_calendar_ids": ["primary"]
}
```

Response 201: `{"id":"...","url":"...","summary":"[SMART] ..."}`. Service rechecks slots and duplicates.

### POST /api/calendar/enrich-preview

```json
{
  "calendar_id": "primary",
  "event_id": "google-event-id",
  "outcome": "01 báo cáo hoàn thành",
  "use_ai": false
}
```

Response 200: `block`, `expected_description`, `summary`, `start`, `end`.

### POST /api/calendar/enrich

```json
{
  "calendar_id": "primary",
  "event_id": "google-event-id",
  "expected_description": "Ghi chú trước khi cập nhật",
  "block": "Kq: 01 báo cáo\\nTodo:\\n- Chốt dàn ý\\n- Gom tư liệu\\n- Viết báo cáo\\n- Review"
}
```

Response 200: `{"updated":true,"url":"..."}`. Server rejects stale description.

## gRPC / protobuf / interfaces

- **gRPC:** not implemented.
- **Protobuf:** no `.proto` definitions; adding one now would duplicate a REST contract without a consumer.
- **Interfaces:** concrete typed Pydantic input models in `src/tool_calendar/api.py` and plain JavaScript request/response handling in `src/tool_calendar/static/app.js`. The former React/TypeScript frontend has been removed from the current source.
- Any future migration to gRPC requires an approved ADR specifying services, messages, error mapping, auth and deployment.

## Non-HTTP integration: scheduled Google Sheets journal

There is **no REST endpoint** for daily sync. The installed local command is `python -m tool_calendar.sheets_sync [--date YYYY-MM-DD] [--calendar-id ID] [--apply]`. Without `--apply`, it reports the planned append without modifying the workbook. It reads timed events with Calendar API v3 and makes one Google Sheets v4 `batchUpdate` per day containing A–D, F–H writes and C date formatting. The existing `Hiệu suất` E column is never sent in a write range. The source calendar defaults to an unambiguous calendar named `Tasks`. The private target sheet ID is read from local `TOOL_CALENDAR_SPREADSHEET_ID` and the known gid from `TOOL_CALENDAR_SHEET_GID` (default `1646448437`).

## Short Calendar description contract

Confirmed Calendar writes require exactly one `Kq:` line, one `Todo:`
line and four `- ` bullet lines. The API rejects malformed edits with
HTTP 400. No visible implementation markers or per-step time allocations
are stored in the description. Legacy managed descriptions are migrated
when the human next explicitly updates that event.


## Local ChatGPT Web handoff (v0.3)

The frontend is plain HTML/JS served at `/` by FastAPI.

| Method | Route | Description |
| --- | --- | --- |
| POST | `/api/data/refresh` | READ ONLY Google Calendar/Sheets and cache bounded data in SQLite, payload `{"day":"YYYY-MM-DD"}` |
| GET | `/api/data/context?day=YYYY-MM-DD` | Bounded day snapshot (tasks, free slots, aggregate Sheet efficiency), no Google request |
| GET | `/api/ai/drafts?day=YYYY-MM-DD` | List pending ChatGPT suggestions |
| POST | `/api/ai/drafts/import` | JSON `{ "day": "YYYY-MM-DD", "items": [...] }`, 1–5 items, stage in SQLite only (no Google write); response `staged_ids`, `count`, `google_written:false` |
| PATCH | `/api/ai/drafts/{id}` | Human edits proposed `{"title":"New event title","description":"Kq: ...\\nTodo:\\n- ..."}` (`title` optional) |
| POST | `/api/ai/drafts/{id}/preflight` | **READ ONLY** live Google title/time/description, access and busy-window check; body `{}` |
| POST | `/api/ai/drafts/{id}/apply` | Human-approved Google Calendar mutation; body `{}` |

All local mutation APIs retain Origin + Host checks and require
`X-Tool-Calendar-Request: 1`, `Content-Type: application/json`.
A browser cannot call the user's ChatGPT Web session as an API.

The trusted remote CLI `python -m tool_calendar.bridge` supports:
`status`, `refresh --day`, `context --day`, `drafts --day`,
`stage --file <chmod-600-json>`. The CLI `stage` validates one to
three tasks with exactly four Todo bullets each and writes **only SQLite
drafts**, never Google. Google event creation/patch occurs only via the
explicit confirm action in the website. Existing event drafts compare the
cached description plus current Google event title/time to reject stale edits.

Google Sheet ingestion does not touch column E. Some old rows in a December
tab can display dd/mm/YYYY while carrying an en_US numeric date serial; the
processor flags and temporarily interprets obvious December mismatches for
analytics, leaving the original spreadsheet unchanged. User review of the
source locale is still required.

Draft edits may update the proposed title before confirmation. For existing events, SQLite preserves the original Google title separately and refuses approval if the source title or times change. No Google write occurs on PATCH.

Review UI validates edited titles and optional start/end time (`start_at`, `end_at`, timezone-aware, only for new drafts) in SQLite, then runs Google read-only preflight **before** the human confirmation prompt. A detected Calendar conflict explains its time window so the human can reschedule; only the separate `apply` request may write Google. Preflight is advisory: apply re-checks live Google state to prevent races. An approval popup alone does not mean the write succeeded; success requires `applied=true` from the API.

### Explicit Calendar → Sheets manual sync

`POST /api/sheets/sync` accepts `{"day":"2026-12-05"}` with the same
localhost mutation header and trusted Origin rules as other POST routes.
The selected day must be December 2026 and cannot be in the future
(Asia/Ho_Chi_Minh). The server uses the configured `Tasks` Calendar and
December Sheet, reads existing `sync_key` values and writes only absent
timed event/day rows. It preserves the human-owned E column and returns
`day`, `source_events`, `new_rows`, `start_row`, `applied`, `sheet_id`.
The browser requires explicit user confirmation before POST. It does not
update the independent nightly sync checkpoint or certify task completion.
Google auth failure returns 401; invalid dates/configuration return 400;
upstream failures return a generic 502. The distinct
`POST /api/data/refresh` remains Google read-only.

### Clipboard import without Remote Desktop Commander

The browser's **Copy context + prompt** button reads the cached bounded context and a writable target Calendar ID, then copies a structured ChatGPT request. The user pastes it into ChatGPT Web, copies the JSON reply into the import textarea, and clicks **Import JSON**. The backend calls the same validated `stage_proposals` logic as the trusted bridge CLI. Import remains subject to the 5-total-daily-task rule and all snapshot/4-Todo/timezone checks. It never calls Google write APIs. Only a distinct human-confirmed **apply** call can write Google Calendar. Keep the backend bound to loopback.

## Monthly goals
GET /api/monthly-goals?month=YYYY-MM reads a list of goals from private SQLite.
PUT /api/monthly-goals?month=YYYY-MM accepts JSON {"items":["Học C++"]} to
replace that month’s list (0–30 unique titles, 1–180 characters each).
PUT requires the existing mutation header; neither route writes Google.
The bounded daily context includes monthly_goals only for the selected month.
