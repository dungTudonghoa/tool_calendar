# ADR 0007 — Minimal Calendar description

Status: accepted (2026-12-04). Supersedes the human-facing description
format in [ADR 0002](0002-calendar-description-todos.md).

## Context

Verbose SMART descriptions with begin/end markers, long measurable proofs,
time allocations and dates are hard to scan during a 10-minute morning review.

## Decision

Calendar descriptions contain only:

```text
Kq: <kết quả>
Todo:
- <việc 1>
- <việc 2>
- <việc 3>
- <việc 4>
```

Keep SMART timing and deliverables in the backend planning model. Let the user
edit the four bullet lines. Preserve notes outside legacy managed blocks and
recognize/replace trailing short blocks on subsequent updates.
Google event private extendedProperties retain goal IDs for duplication checks.

## Consequences

The text bullets are not Google Tasks checkboxes. Existing Calendar
descriptions remain unchanged until the human explicitly patches them.
Legacy managed blocks are recognized for backward-compatible replacement.
The free deterministic generator only suggests generic task outlines;
specific domain subtasks are edited by the human.
