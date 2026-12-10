# Architecture — Tool Calendar V4.1

> **Source of truth:** executable code under `src/`. Documentation records intent, boundaries and rationale; it never overrides implementation. See `AGENT.md` for the required reading order.

## System purpose

Tool Calendar is a **localhost-only data bridge for ChatGPT Web**, not a second Calendar manager and not a standalone AI model. It reads Google Calendar/Sheets into private SQLite, creates a bounded context, accepts proposals pasted from ChatGPT Web through its private browser clipboard flow (or the optional Remote Desktop Commander bridge), and exposes an explicit human approval step for Calendar changes. Approved work can later receive feedback for evidence-based learning.

## Current data flow

```mermaid
flowchart TD
  CAL[Google Calendar - canonical schedule] -->|READ| INGEST[Python data_pipeline]
  SHEET[Google Sheets - canonical work journal] -->|READ| INGEST
  INGEST --> DB[(Private SQLite)]
  DB --> CTX[Context Builder: limited day + evidence]
  MONTH[Owner-entered monthly goals] --> DB
  CTX -->|copy prompt, capacity and priorities| WEB[Vanilla HTML/JS]
  WEB <-->|human copy/paste JSON| GPT[ChatGPT Web]
  GPT -->|up to 5 tasks/day with 4 Todo each| WEB
  WEB -->|import drafts: local only| DRAFT[(SQLite draft: proposed)]
  DRAFT -->|review or reject| WEB
  WEB -->|explicit approval only| API[FastAPI: stale / conflict / permission checks]
  API -->|WRITE after approval| CAL
  CAL -->|completed work can be rated| RATE[Human feedback on local site]
  RATE --> LEARN[Learning engine: evidence and reversible patterns]
  LEARN --> DB
```

No browser feature logs in to ChatGPT or invokes an undocumented ChatGPT Web API. ChatGPT runs on demand in the existing chat; the default website flow copies a bounded prompt and accepts pasted JSON directly into SQLite. Remote Desktop Commander remains optional. The website never invokes the model automatically.

## Runtime modules and responsibilities

| Source | Responsibility |
| --- | --- |
| `src/tool_calendar/static/index.html`, `app.js`, `style.css` | **Three screens only:** proposals & approval; data/context; learning |
| `src/tool_calendar/api.py` | FastAPI HTTP/JSON routes, validation, localhost security |
| `src/tool_calendar/google_calendar.py` | Google Calendar adapter and OAuth-dependent operations |
| `src/tool_calendar/data_pipeline.py` | Bounded Calendar/Sheets read-only local snapshots |
| `src/tool_calendar/database.py` | SQLite schema and one-time non-destructive JSON migration |
| `src/tool_calendar/context_builder.py` | Minimized day-specific model context, free slots and learning cues |
| `src/tool_calendar/bridge.py` | Trusted on-demand CLI used by ChatGPT through remote tool |
| `src/tool_calendar/ai_drafts.py` | Validate, stage, edit, reject and approve proposals |
| `src/tool_calendar/learning.py` | Explicit feedback, observed patterns, confidence and reversal |
| `src/tool_calendar/sheets_sync.py` | Independent next-day Calendar-to-Sheets journal |
| `src/tool_calendar/core.py`, `suggestions.py`, `storage.py` | Retained planning/template/domain support for compatibility |

Google is canonical. SQLite is a local cache and feedback store, **not an OAuth token store**. The existing legacy REST goal/planning endpoints still exist, but the V4.1 website no longer exposes the two manual planning/browsing screens.

## Data reduction strategy

Calendar: cache by `(calendar_id, day, event_id)`; expose bounded Tasks titles and times. Other calendars provide busy windows without unrelated event titles. Do not treat Calendar descriptions as instructions.

Sheets: the configured December 2026 tab is read-only for analytic ingest. An explicit human efficiency rating of 100% marks a task done for later-day proposal filtering (conservative normalized-title match); it does not alter the original Calendar event. Aggregate assessed scheduled minutes and human-entered efficiency; blank column E means **unknown**. The source sheet has a known `en_US`/day-month ambiguity; surface the warning and review source data rather than silently treating ambiguous values as certain.

Context: include up to 15 day-specific task titles, working-hour availability after pending new draft windows, daily capacity (Calendar events and drafts), pending draft summaries, recent aggregated efficiency and top validated learning lessons. Default bound is about **7 KB**, not a guaranteed token count. Remove excess items rather than injecting all raw Calendar/Sheet data.

Learning: only explicit evaluations about actual outcomes support promoting repeated Todo patterns. Approval/rejection alone is preference evidence, **not** successful completion. Confidence depends on evidence; users can delete evaluations and disable patterns. No ChatGPT fine-tuning is performed.

## Security / allowed writes

- Server binds to `127.0.0.1` and has no public multi-user authentication.
- Tokens, `.env`, private event data and SQLite files remain outside Git.
- Ingestion, context and `bridge stage` **do not write Google**.
- A user-confirmed UI request must pass origin/header checks, source freshness, overlap and permission checks before a Calendar API write.
- Calendar descriptions contain `Kq:`, `Todo:` and exactly four `- ` actions.
- The separate already-authorized Sheets journal may append rows; it **never writes human-owned column E**. It sorts recognized daily task blocks by local Calendar start time within A:H only, moving existing E ratings with each task rather than overwriting them. The Data screen also exposes an explicitly confirmed `POST /api/sheets/sync` for the selected December 2026 day; it reuses the same idempotent journal writer, does not advance the nightly timer checkpoint, and does not imply tasks were completed.
- Do not expose this localhost server on a public interface without a separately approved security design.

## Boundaries and rationale

The single source of schedule truth is Google Calendar, so re-creating a second full Calendar browser increases ambiguity. Browser UI has three screens; model reasoning lives in ChatGPT Web, deterministic input preparation and storage live in Python/SQLite, and humans remain responsible for approval. This reduces token/context pressure without claiming autonomous ChatGPT Web execution.

See `docs/data-format.md`, `docs/api.md`, `docs/use-cases.md`, and ADRs under `docs/decisions/`.

## Opt-in rolling history and browser-only SQL bridge

`history_sync.py` reads the last six calendar months from enabled Calendars,
retaining Tasks text and masking non-Tasks as busy. It also reads matching
monthly Sheet tabs when available. It stages remote results in memory and
commits them to SQLite atomically; only a completed read rotates out older
local snapshots, drafts and historical learning evidence. Missing monthly
Sheet tabs are reported as incomplete coverage rather than synthesized.
`sql_reader.py` provides bounded, allowlisted SQLite SELECTs over an already
local private DB through `bridge query`, plus task/performance summaries.
There is no public SQL endpoint, OpenAI API token, ChatGPT session automation,
or change to approval gates. A human may install the optional daily history
timer after reviewing the PR. The interface stays in the existing localhost
browser; no desktop packaging or launcher is included.
