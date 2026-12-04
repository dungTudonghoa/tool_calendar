# ADR 0004 — Append-only next-day Google Calendar to Google Sheets journal

**Status:** Accepted (2026-12-04).

## Context

The user provided a working Google Sheets workbook and requested that the next morning's update add the previous day's Google Calendar results to the existing `Tháng 12 (2026)` tab. The user explicitly asked not to fill **Hiệu suất**.

## Decision

- Implement a **separate** Python CLI with an explicit `--apply` write flag.
- Provide an optional **human-installed** systemd user timer for 00:10 `Asia/Ho_Chi_Minh`.
- Read scheduled timed events from the calendar named `Tasks` by default.
- Append only into new rows below all used A:H content; no modification to prior rows.
- Fill A/B/C/D/H and conditional F/G formulas; **leave column E untouched**.
- Use `sync_key` in H for repeat-safe event/day deduplication.
- Checkpoint only after successful API completion; replay missed days.
- Keep the private spreadsheet ID in local env, not in the public GitHub repository.
- Limit initial scope to the existing December 2026 tab only.

## WHY

Google Calendar indicates scheduled work, not objectively completed work. Any automatic performance percentage would be a fabricated metric. Append-only writes respect existing manual reports, calculations, and formatting. Stable keys make timer retries safe; explicit local installation respects the human-run deployment boundary.

## Consequences

- The human must configure OAuth for Google Sheets, local workbook ID and systemd timer once.
- A manually edited or removed `sync_key` can permit an accidental duplicate on retry.
- Timed events spanning midnight contribute only their local-day duration; all-day events are skipped.
- No reconciliation of edited past events is attempted.
- Future months require a new approved sheet mapping or design.
