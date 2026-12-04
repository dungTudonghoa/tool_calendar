# ADR 0011 — Evidence-based, reversible learning loop (V4)

Status: implemented on feature branch (2026-12-04).

## Goal
The next day's recommendations should learn from the outcome of work performed,
not merely from user approval of an AI-generated proposal.

## Five lanes
1. Human selects tasks/goals.
2. Local processor reads Google Calendar/Sheet and caches into SQLite.
3. ChatGPT Web receives a filtered, short context via Remote Desktop Commander
   (no direct ChatGPT sign-in or AI API in the local website).
4. Human edits, approves or rejects each proposal. Calendar writes require
   a separate explicit confirmation.
5. Human evaluates a finished event (done/partial/notdone; 4-Todo usefulness;
   primary obstacle; optional measured time). The local learning engine derives
   experience used by the next ChatGPT context and deterministic fallback.

## Evidence threshold
- A learned four-action template is eligible only after at least **three**
  distinct explicitly rated events with identical steps and a rate of at least
  **75%** events both completed AND rated "good".
- Confidence is **high** after >=5 observations and >=80% successes;
  otherwise **medium** (if eligible) or **insufficient**.
- Lexical similarity to a past event title is required before using an
  eligible pattern in the local template generator. Different tasks in the
  same category do not automatically inherit one another's instructions.
- A user can disable any pattern, delete any feedback, or remove an AI proposal
  approval/rejection learning signal. Recalculation is deterministic and
  audit records are kept in SQLite.

## Time and priority signals
- Three or more explicit real-time measurements in a category produce a
  median actual/planned duration hint. Without measurements, no fabricated
  actual time is inferred from Calendar or blank Sheet values.
- Three or more ChatGPT proposal decisions in one category yield an acceptance
  frequency. This is **a preference signal, not proof of task importance**.
- Counts of user-reported problems are passed to ChatGPT as warnings.
- No learning rule autonomously changes the Calendar, Sheet or daily priority.

## Stored tables
- `task_execution`: original/final Todo snapshot after a Google write, or
  the content of a finished event explicitly evaluated by the user.
- `task_feedback`: one latest human evaluation per event/day (editable).
- `learning_patterns`: deterministic evidence counters, confidence, disable.
- `draft_initials`, `draft_decisions`: proposed vs edited Todos and human
  accept/reject signals.
- `learning_versions`: audit trail for feedback save/delete and toggles.

All are private in `data/tool_calendar.sqlite3`, never in GitHub.

## Non-goals and limits
This is **retrieval/evidence-based adaptation**, not fine-tuning or altering
ChatGPT model weights. ChatGPT Web is still an on-demand orchestrator through
an authorized Remote Desktop connection. The website cannot invoke a ChatGPT
Web session as a background AI API. Google Sheet date-locale mismatches remain
a source-data warning; those rows are not counted as real task completion.
