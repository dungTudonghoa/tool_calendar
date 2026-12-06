# ADR 0013 — Rolling six-month SQLite history and local AI SQL bridge

Status: proposed, implemented in review branch; **not deployed**.

## Context

A single selected-day snapshot held three days of events even though Calendar
and Sheets had more. The user wants six calendar months of history while
retaining the existing ChatGPT Web conversation and Remote Desktop Commander.
The Fedora machine already runs a localhost FastAPI service. The user chose
to keep only the browser-based interface and not develop a Desktop App.

## Decision

- Keep Google authoritative; read (never mutate) its historical Calendar and
  monthly Sheets snapshots. Rotate local SQLite only after successful reads.
- Use a six-calendar-month cutoff with end-of-month clamping, not an arbitrary
  180-day period. The interval includes the cutoff date and current day.
- Never assert coverage for missing Sheet tabs; report it explicitly.
- Keep SQL on the machine with read-only SQLite mode, authorizer, quotas and
  parameter binding. Offer `tasks` / `performance` before arbitrary SELECT.
- Keep ChatGPT Web handoff via authorized Remote Desktop Commander. Avoid a
  public FastAPI/SQLite server, AI API token, and speculative browser automation.
- Keep the existing website at `http://127.0.0.1:8000/` as the only UI.
  Do not ship desktop launchers, Electron, Tauri or Chrome app mode.
- Installing the optional history timer is a separate human action; merging
  the PR will not change an active service or production SQLite.

## Consequences

History backfill consumes additional Calendar/Sheets API reads. Six-month
SQLite rotation is destructive to *local* records older than the cutoff, so
back up first. Missing Sheets monthly tabs yield partial coverage; the
December-only Sheets writer is unchanged. Feedback and derived learning from
out-of-window work are retired, so learning confidence may decrease.

## Rejected alternatives

Opening unauthenticated localhost FastAPI to Internet, granting ChatGPT direct
write access to SQLite, migrating to PostgreSQL for this single-user workload,
and using a separate AI API key solely to copy JSON between the existing tools.
