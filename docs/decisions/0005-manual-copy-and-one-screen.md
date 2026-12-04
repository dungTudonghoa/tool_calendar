# ADR 0005 — One-screen assistant and manual Calendar copy

Status: accepted, 2026-12-04.

## Why
Google Calendar and Sheets are the user's primary workspaces.
A four-page dashboard duplicates their functions. The assistant should
suggest SMART TODOs, not become a separate task management product.

## Decision
- One URL, one screen with an existing-event/default and new-goal mode.
- Exactly 4 SMART TODOs, editable before manual clipboard copy.
- Direct Calendar write remains available only after an explicit click.
- Local timer imports yesterday's Calendar Tasks into Sheet; the user
  enters only column E (Hiệu suất). F/G formulas remain blank until E is set.
- Always show timer activation as conditional, not as a completed operation.
- Prefer free deterministic planning; no paid AI mode in the visible UI.
