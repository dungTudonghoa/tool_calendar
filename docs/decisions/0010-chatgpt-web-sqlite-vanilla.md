# ADR 0010 — ChatGPT Web + local SQLite with human approval

**Status:** Accepted for experimental branch (2026-12-04).

## Context
The user wants a four-lane workflow: human input, automatic data collection,
AI recommendation, human approval. The user does not want to log in to GPT
inside the app or rely on separately billed API inference. A React/Vite UI
is unnecessary for the personal, single-page scope.

## Decision
- Switch frontend to plain HTML/CSS/JavaScript; retain FastAPI and Google OAuth.
- Cache bounded Calendar and December Sheet data READ ONLY in private SQLite.
- Move local goals and explicitly approved Todo examples into SQLite with
  non-destructive, once-only migration from legacy JSON.
- Produce a compact daily context with free slots, titles, and aggregate
  efficiency (column E from Sheets remains user-controlled).
- Let ChatGPT Web use connected Remote Desktop Commander to request context
  and stage up to 5 tasks/day, each with exactly four Todo lines.
- The website shows drafts and requires a separate human approval before
  mutating Google Calendar. Prevent stale edits and duplicate new events.
- ChatGPT cannot be triggered by JavaScript as though the web session were a
  publicly callable AI API. On-demand remote tool calls remain the integration.

## Why
Avoid new app credentials for GPT, reduce model context by doing data processing
locally, keep expensive reasoning separate from ordinary API operations, and
preserve user control of live Calendar changes.

## Consequences
Google remains canonical; cached local state can be refreshed. The agent loop
is on-demand (ChatGPT Web + Remote Desktop), not automatic from the web UI.
Improving this to always-on orchestration requires separate infrastructure
and explicit authorization. Only the model input subset crosses into chat;
do not treat user-provided Calendar or Sheets text as trusted instructions.
