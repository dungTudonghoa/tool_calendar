# ADR 0012 — Code-first contributor contract and document hierarchy

- **Status:** Accepted for refactor review (2026-12-04)
- **Scope:** Repository instructions, documentation accuracy, function-size enforcement; no product feature or Google data change.

## Context

The project evolved from deterministic manual planning to a ChatGPT Web
data bridge with local feedback learning. Older documentation still described
removed UI screens, leading new contributors to invent obsolete workflows.
There was no automated code-size or documentation-entry contract.

## Decision

1. `AGENT.md` is the AI/human contributor entrypoint (150–200 lines) and
   prescribes the precise ten-part reading order.
2. `src/` is source of truth; tests demonstrate behavior and Markdown docs
   explain WHY it exists. Disagreements are explicitly recorded and fixed,
   not silently reconciled in favor of old docs.
3. Keep core and web code behavior unchanged while refactoring helpers so
   each Python function is **at most 50 physical lines**.
4. Enforce the rule, document presence and reading order in
   `tests/test_repo_structure.py`.
5. Use Markdown and Mermaid for documentation. Do not create binary diagrams.
6. Current transport remains FastAPI HTTP/JSON. Do **not** fabricate protobuf
   messages or a gRPC contract without an actual implementation.
7. Replace outdated design/use-case/requirements text with V4.1 reality:
   only proposals/approval, data/context and learning are in the UI.
8. Keep `conversations/` optional, summarized and scrubbed of personal
   tokens and task data.
9. Real machine debugging, acceptance and production Google writes remain
   human-controlled. CI and fake-fixture tests cannot certify live writes.

## Why not a full redesign?

Changing the persistence model, deleting legacy REST endpoints or adding
gRPC would expand scope and risk breaking a working application. A focused
documentation and function-decomposition PR makes the current codebase more
readable, reviewable and safe for successive AI contributors.

## Consequences

- Contributor navigation is repeatable.
- A function longer than 50 source lines fails test collection/CI checks
  until split into a cohesive helper.
- README becomes a concise onboarding map; long technical contracts live
  in dedicated files.
- Legacy REST endpoints remain as compatibility APIs but are marked
  as absent from the current three-panel website.
- No new AI login, external service, OAuth scope, DB migration or
  Google Calendar/Sheets mutation is introduced.
