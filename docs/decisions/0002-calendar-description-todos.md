# ADR 0002 — Four SMART TODOs inside event description

**Status:** Accepted (2026-12-04).

## Context

The user asked for exactly four sub-tasks for each major task, according to SMART, written as TODOs in the Google Calendar description.

## Decision

Create **one Calendar event per major task**. Represent four SMART steps as textual `[ ]` checklist lines with measurable outputs, allocated minutes and local deadlines. Mark generated content with `[TOOL_CALENDAR:SMART:BEGIN]` / `[TOOL_CALENDAR:SMART:END]`.

## WHY

- Keeps a large goal and its four steps together in one readable place.
- Allows preview, editing and preservation of unrelated human notes.
- Avoids adding Google Tasks API integration that was not requested.

## Consequences

- Text checkboxes are not clickable Google Tasks and do not synchronize completion state.
- Stable markers permit idempotent updates and duplicate detection.
- Google Calendar description is an interoperability format; keep changes backward-compatible.
