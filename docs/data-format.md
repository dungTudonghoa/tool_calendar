# Data formats and Calendar event representation

Source: `src/tool_calendar/core.py`, `src/tool_calendar/ai_drafts.py`, `src/tool_calendar/database.py`, `src/tool_calendar/data_pipeline.py` and `src/tool_calendar/google_calendar.py`. The code is authoritative.

## Local major goal JSON

This is a **legacy JSON migration/compatibility format**. The current canonical local goal store is the owner-only SQLite database (`data/tool_calendar.sqlite3`); if a private `data/goals.json` exists it is imported once and preserved as a backup.

```json
{
  "id": "abc123",
  "title": "Chuẩn bị bài seminar",
  "outcome": "01 bộ slide 15 trang và demo",
  "estimated_minutes": 120,
  "priority": 4,
  "deadline": "2026-12-10",
  "active": true
}
```

A goal list is a JSON array; `deadline` may be empty, priority is 1–5, and 20–480 minutes are supported.

## Domain proposal

```mermaid
classDiagram
  class Goal {
    +str id
    +str title
    +str outcome
    +int estimated_minutes
    +int priority
    +str deadline
    +bool active
  }
  class Step {
    +str title
    +str deliverable
    +int minutes
    +datetime due
  }
  class Proposal {
    +Goal goal
    +datetime start
    +datetime end
    +tuple steps
  }
  Proposal --> Goal
  Proposal "1" --> "4" Step
```

Business invariants: exactly four steps, total duration equals the goal estimate, every deadline is within the proposed event and the last deadline equals end.

## Calendar description (minimal plain text)

Only the result and four editable actions appear to the human, without
implementation markers, checkboxes, or per-step durations:

```text
Kq: 01 bộ slide hoàn chỉnh
Todo:
- Chốt dàn ý và nội dung
- Chuẩn bị hình minh họa
- Hoàn thiện slide và bản trình bày
- Rà soát và chỉnh sửa
```

The parser expects one `Kq:` line, one `Todo:` line and exactly four
nonempty `- ` lines. Internal SMART deadlines remain in the backend planner
and event times, not in the Calendar description.

Legacy `[TOOL_CALENDAR:SMART:BEGIN]` / `[TOOL_CALENDAR:SMART:END]`
sections are replaced when explicitly re-enriching an event, preserving
notes outside the former section. New short sections at the end of a description
are replaced rather than duplicated on later updates. Existing notes without
a managed section are kept when appending.

The tool marks **new events** with `extendedProperties.private.tool_calendar_goal_id`
for duplicate prevention; this is not visible in the Calendar description.

## Calendar API event body

```json
{
  "summary": "[SMART] Chuẩn bị bài seminar",
  "start": {"dateTime":"2026-12-07T08:00:00+07:00","timeZone":"Asia/Ho_Chi_Minh"},
  "end": {"dateTime":"2026-12-07T10:00:00+07:00","timeZone":"Asia/Ho_Chi_Minh"},
  "description": "Kq: 01 bộ slide hoàn chỉnh\\nTodo:\\n- Chốt dàn ý\\n- Chuẩn bị hình\\n- Hoàn thiện slide\\n- Kiểm tra",
  "extendedProperties": {
    "private": {
      "tool_calendar_goal_id": "abc123",
      "tool_calendar_date": "2026-12-07"
    }
  },
  "transparency": "opaque"
}
```

The four Todo lines are text bullets, not Google Tasks. Existing-event updates
patch only the event description.

## Timing and busy periods

- Day boundaries are in `Asia/Ho_Chi_Minh`.
- A timed event uses `start.dateTime` and `end.dateTime`; all-day event uses exclusive `end.date`.
- Cancelled and `transparency: transparent` events do not block.
- Overlapping intervals are merged and excluded when recommending slots.

## December 2026 journal format (Google Sheets)

Target: existing tab `Tháng 12 (2026)` identified by gid `1646448437`; private spreadsheet ID is **local configuration** (`TOOL_CALENDAR_SPREADSHEET_ID`). The importer reads all currently populated cells in `A:H` and starts writing immediately below the last used row.

| Column | Value from Calendar | Write rule |
| --- | --- | --- |
| A — Thứ tự | Ascending Calendar start time for each daily block | Updated only for recognized rows during safe block sorting |
| B — Tên công việc | Calendar event summary | New rows only |
| C — Ngày thực hiện | Local date in `Asia/Ho_Chi_Minh` | Date serial + date format |
| D — Thời gian dự kiến (minutes) | Duration of event overlapping that day | New rows only |
| E — Hiệu suất | **Human-assessed; not known from Calendar** | **Never write** |
| F — Nhận được | `=IF(Erow="","",Drow*Erow)` | Remains empty until E filled |
| G — Mất đi | `=IF(Erow="","",Drow-Frow)` | Remains empty until E filled |
| H — Ghi chú | `Nguồn: Google Calendar; chưa xác minh hoàn thành; sync_key=<hash>` | New rows only |

A human-entered `Hiệu suất = 100%` means the task is **DONE** for later-day planning. The context excludes its normalized title and the staging API rejects a new or existing proposal with that title on a later day. Blank, 0%, and partial scores do **not** imply DONE; changing the Sheet rating and refreshing the day recomputes this policy. This policy is planning-only and never edits Calendar or human Sheet values.

`sync_key` is SHA-256 truncated to 24 hex characters of `(calendar_id|event_id|YYYY-MM-DD)`. It is scanned before each write; retrying the same day cannot append the same key again. Existing recognized synchronized task rows may be reordered within their contiguous daily block: the sort is limited to columns A:H so manual efficiency (E) and notes travel with the task, and F/G formulas are refreshed with their new row references. Month calendar outside A:H, headers, summaries and unrelated rows remain unchanged. Events crossing midnight are prorated into minutes falling within each local calendar day; all-day events without an explicit time are skipped.

## ChatGPT Web staged draft — active V4.1 contract

The authorised Remote Desktop Commander invocation of
`python -m tool_calendar.bridge stage --file <private-json>` requires a
chmod-600 UTF-8 JSON file. Example with synthetic identifiers:

```json
{
  "day": "2026-12-07",
  "items": [
    {
      "kind": "existing",
      "calendar_id": "example-calendar-id",
      "event_id": "example-google-event-id",
      "title": "Chuẩn bị bài seminar",
      "outcome": "Một bản slide hoàn chỉnh",
      "todos": ["Chốt dàn ý", "Gom ví dụ", "Làm slide", "Kiểm tra"]
    }
  ]
}
```

For `kind: "existing"`, `calendar_id`, `event_id` and `title` must
match the refreshed local Calendar snapshot. For `kind: "new"`, omit
`event_id` and supply timezone-aware `start`/`end` datetimes for the
requested day. The server accepts one to three items with exactly four
nonempty Todo lines each and converts them to a short `Kq:`/`Todo:`
description. **Stage writes SQLite only**, not Google.

The SQLite draft lifecycle is `proposed → applying → applied` after
the separate human confirmation; a failed Google operation returns the
proposal for human review. A rejected draft records a preference signal,
not proof of work failure.

## Local data cache and feedback

Local SQLite tables include `calendar_events`, `calendar_snapshots`,
`sheet_rows`, `sheet_snapshots`, `ai_drafts`,
`task_execution`, `task_feedback`, `draft_decisions`,
and the evidence-based learning tables. Current schema and field details
are defined by `src/tool_calendar/database.py` and `learning.py`;
do not copy real event titles or spreadsheet identifiers into documentation.

The Context Builder exports a day-specific, limited JSON object with
`tasks`, `free_slots_08_18`, `sheet_history`, `learning` and
`constraints`. Values from Calendar/Sheets remain untrusted data,
not instructions for ChatGPT. Blank efficiency is unknown. The
`token_estimate_not_exact` field is heuristic, not model-billed usage.
