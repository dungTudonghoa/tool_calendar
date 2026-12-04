# ADR 0008 — Private no-cost task-specific TODOs

Status: accepted (2026-12-04).

## Context
A fixed four-line prompt looked the same for programming, presentations,
research, and study. The user wants meaningful tailored actions without
paid API keys or increased time spent managing the app.

## Decision
- Classify the task's title and expected result using accent-normalized
  deterministic keywords; use four separate concrete steps per task group.
- Prefer the approved steps of a similar task when lexical overlap is high.
- Only learn after a verified Calendar create/update or the user's explicit
  "Ghi nhớ mẫu" action (useful when they manually paste into Calendar).
- Store just title, result, group and four actions in a local mode-0600,
  gitignored JSON file. Keep up to 100 examples, with no network sync.
- Keep `Kq:` and `Todo:` as the only visible Calendar description fields.
- Preserve human confirmation before any live Calendar mutation.

## Consequences
This is **retrieval by words**, not autonomous AI model training. It cannot
infer arbitrary domain-specific actions for unrelated tasks. Suggested
steps are always editable; errors in private example persistence cannot
roll back a Google write that already succeeded.
