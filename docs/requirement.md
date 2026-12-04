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
| R-10 | Local-first UI | React web interface with Python service, no Streamlit dependency |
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
