# Data formats and Calendar event representation

Source: `src/tool_calendar/core.py`, `src/tool_calendar/storage.py` and `src/tool_calendar/google_calendar.py`.

## Local major goal JSON

File path: `data/goals.json` by default; file is gitignored.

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

## Calendar description (plain text)

```text
[TOOL_CALENDAR:SMART:BEGIN]
MỤC TIÊU LỚN: Chuẩn bị bài seminar
ĐẦU RA CẦN ĐẠT: 01 bộ slide 15 trang và demo
NGÀY: 07/12/2026

TODO — 4 BƯỚC SMART (Specific / Measurable / Achievable / Relevant / Time-bound)
[ ] 1/4. Xác định 3 tiêu chí hoàn thành
    Đo lường / minh chứng: 01 checklist gồm 3 tiêu chí
    Khả thi: 20 phút | Hạn chót: 08:20 07/12/2026
[ ] 2/4. Chuẩn bị đầu vào
    Đo lường / minh chứng: 02 tài liệu hoặc công cụ
    Khả thi: 25 phút | Hạn chót: 08:45 07/12/2026
[ ] 3/4. Tạo đầu ra
    Đo lường / minh chứng: 01 bản demo hoặc file
    Khả thi: 55 phút | Hạn chót: 09:40 07/12/2026
[ ] 4/4. Kiểm tra và kết luận
    Đo lường / minh chứng: 01 checklist đánh giá
    Khả thi: 20 phút | Hạn chót: 10:00 07/12/2026

tool_calendar_goal_id=abc123
[TOOL_CALENDAR:SMART:END]
```

The exact minute split above is illustrative; code calculates the allocation. Text between markers is managed. User notes outside markers are preserved when enriching an existing event.

## Calendar API event body

```json
{
  "summary": "[SMART] Chuẩn bị bài seminar",
  "start": {"dateTime":"2026-12-07T08:00:00+07:00","timeZone":"Asia/Ho_Chi_Minh"},
  "end": {"dateTime":"2026-12-07T10:00:00+07:00","timeZone":"Asia/Ho_Chi_Minh"},
  "description": "[TOOL_CALENDAR:SMART:BEGIN]\\n...\\n[TOOL_CALENDAR:SMART:END]",
  "extendedProperties": {
    "private": {
      "tool_calendar_goal_id": "abc123",
      "tool_calendar_date": "2026-12-07"
    }
  },
  "transparency": "opaque"
}
```

A text `[ ]` is **not** a Google Tasks item. In an existing event, only `description` is patched.

## Timing and busy periods

- Day boundaries are in `Asia/Ho_Chi_Minh`.
- A timed event uses `start.dateTime` and `end.dateTime`; all-day event uses exclusive `end.date`.
- Cancelled and `transparency: transparent` events do not block.
- Overlapping intervals are merged and excluded when recommending slots.

## December 2026 journal format (Google Sheets)

Target: existing tab `Tháng 12 (2026)` identified by gid `1646448437`; private spreadsheet ID is **local configuration** (`TOOL_CALENDAR_SPREADSHEET_ID`). The importer reads all currently populated cells in `A:H` and starts writing immediately below the last used row.

| Column | Value from Calendar | Write rule |
| --- | --- | --- |
| A — Thứ tự | New row sequence within each sync batch | New rows only |
| B — Tên công việc | Calendar event summary | New rows only |
| C — Ngày thực hiện | Local date in `Asia/Ho_Chi_Minh` | Date serial + date format |
| D — Thời gian dự kiến (minutes) | Duration of event overlapping that day | New rows only |
| E — Hiệu suất | **Human-assessed; not known from Calendar** | **Never write** |
| F — Nhận được | `=IF(Erow="","",Drow*Erow)` | Remains empty until E filled |
| G — Mất đi | `=IF(Erow="","",Drow-Frow)` | Remains empty until E filled |
| H — Ghi chú | `Nguồn: Google Calendar; chưa xác minh hoàn thành; sync_key=<hash>` | New rows only |

`sync_key` is SHA-256 truncated to 24 hex characters of `(calendar_id|event_id|YYYY-MM-DD)`. It is scanned before each write; retrying the same day cannot append the same key again. Existing sheet rows, formulas, manual notes and pre-entered efficiency are not altered. Events crossing midnight are prorated into minutes falling within each local calendar day; all-day events without an explicit time are skipped.
