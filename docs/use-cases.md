# Use cases

## UC-01 — Create a major goal

**Actor:** Human. **Precondition:** Local API is running.

1. Open the Goals page.
2. Enter title, measurable outcome, total duration, priority and optional deadline.
3. Save the goal locally.
4. Expect it to appear in the backlog, with a stable ID.
5. No Google Calendar event is created at this stage.

**Alternative:** Invalid duration/title is rejected with an explanation.

## UC-02 — Generate today's suggestions

**Actor:** Human. **Preconditions:** At least one active goal.

1. Choose date, workday window, maximum number of goals and calendars to consult.
2. Optionally enable AI only if configured.
3. Click **Generate**; server reads busy events when authorized.
4. Core sorts active goals by priority/deadline and locates free slots.
5. Each proposed event contains **exactly 4 SMART steps**.
6. Human reviews steps and optional edits to the description.
7. No event is written until confirmation.

**Alternatives:** No calendar connection => offline preview; no free slots => explanation instead of invented schedule; previously planned goal marker => skip duplicate.

## UC-03 — Confirm one proposed Calendar event

1. Human chooses a proposal and presses the Calendar save button.
2. Server rechecks stale timing, duplicates and busy events.
3. Calendar receives one event with the 4 TODOs in `description`.
4. UI shows success and link after Google confirms creation.

**Failures:** Unauthorized, stale schedule, duplicate goal ID, or Google API error must not be shown as success.

## UC-04 — Enrich an existing Calendar event

1. Human opens SMART for Existing Events.
2. Selects writable Calendar, day and one timed event.
3. Specifies a measurable intended outcome.
4. Previews 4 SMART TODOs and optionally edits the managed block.
5. Confirms; backend checks original description has not changed.
6. Backend patches only `description`; existing notes outside the managed block remain.

**Failure:** If the description changed concurrently, request is rejected; reload before retrying.

## UC-05 — Pause/delete a local goal

1. Human selects a goal in the backlog.
2. Pausing excludes it from new proposals; activating restores it.
3. Deleting removes only the local goal entry; existing Calendar events remain unchanged.

## Scope boundaries

- No silent recurring background execution.
- No Google Tasks or bidirectional checkbox synchronization.
- No manual editing of other people's event metadata.
- Real-machine execution/debugging and final verification are human responsibilities.

## UC-06 — Next morning, log yesterday's calendar into Sheets

**Actor:** local systemd timer authorized by the human. **Preconditions:** Google OAuth Calendar + Sheets scopes, configured private spreadsheet ID, user-installed timer; local clock follows IANA timezone conversion.

1. At 00:10 `Asia/Ho_Chi_Minh`, the local service runs the sync CLI with `--apply`.
2. CLI selects completed dates from **2026-12-04** through yesterday, excluding dates already checkpointed.
3. Read timed Google Calendar events from the calendar named `Tasks` (or manually configured source IDs).
4. Deduplicate each event/day using `sync_key` already present in column H.
5. Append new rows after existing A:H content, filling A–D and H; add conditional F/G formulas.
6. Do **not** write E / `Hiệu suất`. No completion status is inferred from scheduling.
7. Save the last synced date only after successful Google Sheets API acknowledgment.

**Alternatives:** OAuth missing => fail without writing; no Tasks calendar => require a configured `--calendar-id`; service offline => `Persistent=true` timer triggers once when machine returns and CLI replays missed days; events with no explicit start/end clock times are ignored; future months require separate approval and sheet mapping.
