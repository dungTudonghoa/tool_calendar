# Architecture — human-in-the-loop Tool Calendar V3

## Business swimlanes

```mermaid
flowchart LR
    USER[User: choose goals and approve] --> PREVIEW[Vanilla HTML CSS JS]
    CAL[Google Calendar - source of truth] -->|READ ONLY| PROCESS[Python Calendar Processor]
    SHEET[Google Sheets - source of truth] -->|READ ONLY| PROCESS2[Python Sheets Processor]
    PROCESS --> DB[(Private SQLite)]
    PROCESS2 --> DB
    DB --> CTX[Context Builder: bounded daily JSON]
    CTX --> RDC[Remote Desktop Commander authorised tool]
    RDC --> GPT[ChatGPT Web: main planning reasoning]
    GPT -->|1-3 tasks x 4 TODOs| RDC
    RDC --> STAGE[stage draft JSON in SQLite]
    STAGE --> PREVIEW
    PREVIEW -->|user approves EACH item| API[FastAPI: revalidate OAuth, busy, stale]
    API -->|explicitly approved write only| CAL
```

## Clear separation of responsibility

| Layer | Responsibility | No responsibility for |
| --- | --- | --- |
| Google Calendar | Canonical events/time/description | Proof of task completion |
| Google Sheets | Canonical journal; E manually entered | AI inference |
| Python processors | Normalize time, dedupe, read-only snapshot | Predict user intentions |
| SQLite | Private goal, example, snapshot, AI draft cache | OAuth credentials |
| Context Builder | Select relevant inputs, aggregate performance, cap bytes | Agent reasoning |
| ChatGPT Web | Prioritize up to three tasks, propose four concrete TODOs each | Write to Google without approval |
| Vanilla HTML/JS | Display, edit and request explicit approval | Log in to ChatGPT or access OAuth tokens |
| FastAPI | Permission checks, collision checks, safe Google writes | Automatic AI generation |

## Key files

- `src/tool_calendar/static/`: no-build vanilla frontend, ES modules.
- `database.py`: SQLite schema, owner-only mode and one-time JSON imports.
- `storage.py`: canonical SQLite goals (legacy direct-path JSON testing supported).
- `suggestions.py`: approved patterns in SQLite, templates otherwise.
- `data_pipeline.py`: bounded Calendar/Sheet GET requests and cache writes.
- `context_builder.py`: daily free intervals and 7-day aggregated metrics.
- `bridge.py`: explicit local CLI for authorised ChatGPT Web remote actions.
- `ai_drafts.py`: staging/editing/approval state machine, no Google write on stage.
- `api.py`: existing FastAPI routes plus context and approval endpoints.
- `sheets_sync.py`: original next-day Calendar → Sheets job, **separate**.

## Data strategy

Calendar: read event IDs/titles/time and bounded description for Tasks only;
mask other calendars' titles to busy blocks. Cache by (calendar ID, local day,
event ID). New explicit refresh replaces that day's cached rows atomically.

Sheets: December 2026 tab only, A:H range bounded to 1000 rows by default.
Parse date and scheduled minutes; E must be a valid 0..1 fraction or explicit
percent string. Empty E is *unknown*, never 0%. Derive weighted efficiency
from assessed entries only. Do not forward raw Sheet notes to ChatGPT. Always
preserve the original Google Sheet unchanged in the ingestion process.

Context Builder: day-specific tasks (at most 15) + free slots + 7-day
efficiency summary + number of previously approved examples + constraints.
A default 7 KB cap omits tasks as needed; token estimate is heuristic.
There is no embeddings store or unlimited conversation history.

## Security and lifecycle

- Server binds to 127.0.0.1; Google OAuth is Desktop app and tokens remain
  in owner-only local private files, not SQLite.
- Existing Origin checks, custom CSRF header and CSP remain in FastAPI.
- ChatGPT calls *only* via an authorised existing Remote Desktop connection
  and explicit user request; it cannot directly control browser UI or call
  a ChatGPT Web API from the local site.
- Stage validates 1–3 goals, exactly four nonempty Todo lines, calendar IDs
  present in the snapshot and dates/durations; **no Google write**.
- Review can edit draft; application is atomic by draft status CAS. Existing
  event edits reject stale title, time and description. New event creation
  rejects elapsed/occupied time and duplicates. User confirmation is separate.
- SQLite is gitignored, 0600; legacy JSON remains untouched as backup.
  Never commit personal task data, event descriptions, OAuth tokens or sheets.


## V4 feedback learning

`learning.py` captures explicit user result/usefulness ratings, reconstructs
deterministic learned patterns with a conservative >=3, >=75% success threshold,
and exposes only validated top lessons to the Context Builder. The median of
explicitly measured actual/planned time (minimum three samples per category)
is a descriptive hint; approval/rejection frequency is preference evidence,
not a guarantee of task importance. All feedback/history and controls reside
in owner-only SQLite. No weights are trained and no Google write occurs during
feedback. Previous proposal snapshots are preserved by `draft_initials`;
a successful human-confirmed Calendar write is stored in `task_execution`.
