# Architecture

**Scope:** local-first single-user MVP. For exact runtime behavior, read `src/` first.

## Context and boundaries

```mermaid
flowchart LR
    H[Human via Browser] -->|HTTP JSON| UI[React + Vite]
    UI -->|/api requests| API[FastAPI Python]
    API --> D[SMART domain]
    API --> S[Local JSON goals]
    API --> O[Google OAuth client]
    O -->|Calendar API| G[Google Calendar]
    API -->|opt-in only| AI[OpenAI API]
    TIMER[systemd user timer] --> SYNC[Sheets journal CLI]
    SYNC -->|read timed Tasks| G
    SYNC -->|append A-D and F-H| SHEET[Tháng 12 (2026) Google Sheet]
    D --> API
```

**WHY:** Separating pure planning, Google service calls and frontend presentation allows algorithm tests without OAuth, and lets the UI evolve without modifying SMART logic. React replaces Streamlit following the user's explicit preference.

## Runtime directories

- `src/tool_calendar/core.py`: pure domain types, four-step generation, merge intervals, free-slot assignment, description rendering.
- `src/tool_calendar/storage.py`: local goal repository (`data/goals.json`, ignored by git).
- `src/tool_calendar/google_calendar.py`: OAuth, Calendar list, event list, create and patch adapter.
- `src/tool_calendar/ai.py`: optional AI substep authoring.
- `src/tool_calendar/api.py`: REST interface, validation and composition.
- `src/tool_calendar/cli.py`: explicit preview and opt-in apply mode.
- `src/frontend/src/`: React views/components, typed transport, local date formatting.
- `tests/`: deterministic domain and mocked API/Calendar tests.

## Daily proposal sequence

```mermaid
sequenceDiagram
    actor Human
    participant UI as React
    participant API as FastAPI
    participant Domain as SMART planner
    participant Google as Google Calendar
    Human->>UI: Select date, work window, goals
    UI->>API: POST /api/plan
    API->>Google: Read events from selected calendars (if connected)
    API->>Domain: plan_day(goals, events)
    Domain-->>API: up to N proposals + 4 steps each
    API-->>UI: proposal JSON
    UI-->>Human: Preview/edit description
    Human->>UI: Confirm one event
    UI->>API: POST /api/calendar/events
    API->>Google: Re-check busy intervals & duplicates
    API->>Google: Insert event with TODO description
    Google-->>UI: Created event URL via API
```

## Enrich existing event sequence

```mermaid
sequenceDiagram
    actor Human
    participant UI as React
    participant API as FastAPI
    participant Google as Google Calendar
    Human->>UI: Choose existing event
    UI->>API: POST /api/calendar/enrich-preview
    API->>Google: Read event
    API-->>UI: Four TODOs and expected description
    Human->>UI: Confirm description edit
    UI->>API: POST /api/calendar/enrich
    API->>Google: Read event again; verify description unchanged
    API->>Google: Patch description only
    Google-->>UI: Updated event URL via API
```

## Next-day journal

The `src/tool_calendar/sheets_sync.py` CLI is a separate write path from the interactive React UI. It is activated only when the human installs `deploy/tool-calendar-sheets-sync.timer` and the companion service. The timer closes the previous local day at 00:10, extracts timed Google Calendar events and appends them to the December 2026 sheet. Day-state and row-level stable keys avoid duplicates; column E remains untouched. There is no inferred task completion.

## Constraints

- All writes are interactive and user-confirmed.
- Runtime API binds to `127.0.0.1`; this is **not** a production authentication system.
- `security.py` validates Host/Origin and JSON mutation header, adds no-cache/CSP/frame/referrer controls; no permissive CORS. `private_files.py` writes OAuth tokens and personal state atomically with owner-only permissions.
- OAuth consent uses signed state + PKCE; the frontend never receives refresh tokens.
- Python package follows the `src` packaging layout; frontend is `src/frontend`.
- Events from multiple selected calendars may block proposals.
- There is no gRPC transport; see `docs/api.md` and ADR 0003.
- A text checkbox in Calendar description is **not** an actionable Google Tasks item.

## Offline recommendation + approved-example memory

`suggestions.py` classifies titles and results into fixed task groups and
returns four concise task-specific steps. It then checks only the **explicitly
approved** examples kept in `data/todo_examples.json` (private, gitignored).
The nearest example must pass a conservative lexical similarity threshold;
otherwise a deterministic group-specific template is used. No embeddings,
cloud calls, or background collection of Calendar descriptions occur.

Only a confirmed Calendar create/update or the separate user-clicked
`POST /api/suggestions/remember` records a sample; preview is read-only.
Example persistence errors after an already-successful Google write do not
cause a false Calendar-write failure. The built-in AI API remains optional
and disabled in the one-screen frontend.
