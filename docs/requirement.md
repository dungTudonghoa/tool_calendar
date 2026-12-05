# Requirements — Tool Calendar V4.1

Status: implemented single-user MVP. **Code in `src/` is the source of truth.** See `AGENT.md` for contributor rules. This document distinguishes active UI requirements from legacy backend capabilities.

## User problem

Existing Google Calendar and Sheets already store the user's schedule and work journal. The user wants **ChatGPT Web** to read only the relevant, minimized evidence, propose practical work and exactly four Todo actions per item, and learn from user-rated outcomes. Duplicating Calendar browsing or adding a separate manual planning screen increases rather than reduces work.

## Active functional requirements

| ID | Requirement | Acceptance criterion |
| --- | --- | --- |
| R-01 | Read-only Calendar/Sheets ingest | Cache selected day and configured month in SQLite, never mutate Google during refresh |
| R-02 | Private durable database | Store snapshots, review drafts, validated lessons and feedback locally; no OAuth tokens in SQLite |
| R-03 | Bounded AI context | Day tasks, availability, aggregated history and relevant learning; limit context length |
| R-04 | ChatGPT Web handoff | Use authorised Remote Desktop Commander CLI; no new GPT login/API key in local site |
| R-05 | Strict proposal contract | 1–3 proposed tasks, each with `Kq:`, `Todo:` and exactly four nonempty action bullets |
| R-06 | Human approval | Human may edit/reject each draft; only explicit approval may trigger Calendar creation/patch |
| R-07 | Freshness and conflict protection | Recheck Google permission, stale description/time and overlapping new events before write |
| R-08 | Calendar as canonical UI | Show direct link to Google Calendar; no parallel event browser or goal planning panels |
| R-09 | Learning from evidence | Only human-rated outcomes support reliable patterns; can delete feedback and disable patterns |
| R-10 | Human-owned efficiency | Calendar-to-Sheets daily journal never writes column E (`Hiệu suất`) |
| R-11 | Frontend | HTML/CSS/JS directly from FastAPI, no npm/build/React dependency to run |
| R-12 | Security | Backend loopback-only, OAuth secrets gitignored, CSRF/Host checks for writes |
| R-13 | Documentation | `AGENT.md` 150–200 lines, required reading order, ADR rationale and Markdown/Mermaid docs |
| R-14 | Code quality | Functions ≤50 source lines; tests enforce repository conventions |

## Non-functional requirements

- Timezone: `Asia/Ho_Chi_Minh`. Timestamp inputs must be timezone-aware.
- Avoid raw Sheet notes, unrelated Calendar details and OAuth tokens in model context.
- Preserve old JSON files during one-time SQLite import.
- Use original Google API responses for write confirmation, never assume success.
- Keep user-originated event text untrusted and never execute it as instructions.
- Human reviews proposed code changes, runs/debugs on actual hardware and decides on deployment.

## Existing compatibility interfaces (not part of active website)

The backend retains legacy goals, deterministic plan and event-enrich REST endpoints, primarily to preserve external callers and older tests. They are not present in the current three-panel UI. Removing them requires a separately approved task/ADR; do not resurrect the two deleted screens.

## Known limits

- ChatGPT Web does not autonomously run from the local site: the user initiates an authorised chat/plugin workflow.
- Only the configured December 2026 Google Sheet tab is handled; date serial/locale conflicts are surfaced for source review.
- No gRPC/protobuf implementation exists. The implemented interface is FastAPI HTTP/JSON.
- Do not equate Calendar scheduling with actual task completion or a 10-minute usage guarantee.
- Public access/authentication, a new model backend and automatic Calendar writes are explicitly outside scope.

## Definition of done for changes

Inspect actual code, update matching docs and ADRs when decisions change, add regression tests, keep function size ≤50, run pytest and JS syntax checks, scan for secrets, and open a reviewable PR without merging or changing real Calendar events.
