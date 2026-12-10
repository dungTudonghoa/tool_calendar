# ADR 0014 — Private monthly goals as a daily suggestion source

## Status
Proposed (pending human review)

## Context
The daily prompt previously considered only ad hoc priorities, so recurring monthly
objectives could not ground new daily suggestions.

## Decision
Save up to 30 owner-entered, single-line goals keyed by YYYY-MM in private SQLite.
The three-panel localhost website supports explicit read and save; only goals
for the selected day’s month are added to bounded ChatGPT context.

## Consequences
No goal content is committed publicly, nor sent to Google. Monthly goals
justify candidate work but do not prove progress or completion.
The five-task limit, four Todos and explicit Google approval are unchanged.
