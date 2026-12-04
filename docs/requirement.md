# Requirements — Tool Calendar

Status: MVP scope, 2026-12-04. Code in `src/` is authoritative if discrepancies are discovered.

## Problem

Users store major tasks across Google Calendar but lack a consistent daily method for turning a major task into concrete, measurable smaller actions.

## Functional requirements

| ID | Requirement | Acceptance criterion |
| --- | --- | --- |
| R-01 | Manage local major goals | Create, list, pause and delete goals with title, outcome, priority, duration and optional deadline |
| R-02 | Recommend daily slots | Choose date, work window and maximum count; prioritize goals and avoid busy Calendar events |
| R-03 | Decompose major task | Exactly 4 SMART steps with action, measurable deliverable, duration and deadline |
| R-04 | Store TODO in description | One Calendar event per goal, with `Kq:`, `Todo:` and exactly 4 short `- ` lines in description |
| R-05 | User approval | Preview and edit before each Calendar write; never auto-write on page load |
| R-06 | Enrich existing events | Preview and confirm adding 4 TODOs, while preserving unrelated notes and event metadata |
| R-07 | Calendar selection | Read selected calendars for conflicts and select writable target calendar |
| R-08 | Duplicate protection | Do not insert a duplicate goal marker into a Calendar already containing the goal |
| R-09 | Optional AI | AI generates four specialized steps only when explicitly enabled and an API key exists |
| R-10 | Local-first UI | Plain HTML/CSS/JS interface served by Python FastAPI; no frontend build or framework |
| R-11 | Daily month journal | At 00:10 next day, log prior day's timed Calendar events to existing December tab; E never written |
| R-12 | Recovery and deduplication | Replay missed days safely, skip existing event/day sync keys without disturbing old rows |
| R-13 | Calendar manual paste | Preview/edit and copy SMART descriptions without a Google Calendar write; optional confirmed direct write |
| R-14 | Manual efficiency only | Import A-D/H, keep E untouched; conditional formulas calculate F/G when E is filled |

## Non-functional requirements

- All proposed slots and displayed deadlines use `Asia/Ho_Chi_Minh`.
- Keep secrets out of GitHub and browser persistent storage.
- Support offline deterministic preview when Google is not connected.
- Human reviews, runs and debugs on the real machine.
- Code functions should target at most ~50 lines, with WHY-oriented comments.
- Documentation is Markdown and Mermaid.
- API preview/write paths require explicit UI action.

## Non-goals

- Google Tasks API synchronization or interactive Google Tasks checkmarks.
- Multi-user accounts, SaaS deployment or public hosting.
- Automatic recurring **planning** and Google Calendar event creation; the separately authorized Sheets journal uses an explicit local timer.
- gRPC/protobuf implementation without a separate product decision.
- Event deletion, moving, rescheduling or editing unrelated event fields.

## Definition of done

Code moved under `src/`, documented architecture and ADRs, stable import/build paths, tests added for affected behavior, no Streamlit, reviewable PR. Human confirmation is needed for production Calendar operations.

## Offline personalized recommendations (2026-12-04)

- R-15: Classify a task by title and outcome; suggest exactly four short
  domain-specific actions without AI or network calls.
- R-16: Reuse four human-approved steps only for closely matching work.
- R-17: Learn only from confirmed Calendar writes or an explicit `Ghi nhớ mẫu`
  action; never scrape events or learn from previews.
- R-18: Store at most 100 approved examples locally in gitignored private JSON;
  preserve a simple way to reset examples and never send them to GitHub.


## V3 user acceptance requirements (2026-12-04)

| ID | Criterion |
| --- | --- |
| R-19 | Four lanes: you supply goal, read-only automated ingest, ChatGPT Web proposes, you approve |
| R-20 | No React/Vite or Node runtime; HTML/CSS/JS ES modules only |
| R-21 | Calendar/Sheet data, goals and approved Todo templates live in a user-owned SQLite database |
| R-22 | SQLite migration preserves old JSON backups and never stores Google OAuth tokens |
| R-23 | Calendar read cache scopes by day, masks non-task calendar titles and respects timezone |
| R-24 | Sheet processor treats missing E as unknown and warns on date locale mismatches |
| R-25 | Context Builder selects only a bounded daily subset and estimates payload size |
| R-26 | ChatGPT Web uses the connected Remote Desktop tool and needs no second GPT login or OpenAI API key |
| R-27 | AI drafts: maximum three tasks, exactly four Todo lines each, stored locally pending human review |
| R-28 | User edits and explicitly approves each draft; no Google writes from ingest, preview or staging |
| R-29 | Regression tests cover migration, data cleaning, approval gate, stale edits and CSRF |
| R-30 | A live 10-minute routine and end-to-end ChatGPT Web integration require real-device verification |
