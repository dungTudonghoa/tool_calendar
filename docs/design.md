# Design — ChatGPT Web data bridge (V4.1)

## Product definition

The local website is a **routing, context-reduction and human-approval surface**, not a duplicate Calendar UI or AI inference service. Source of truth: `src/tool_calendar/static/` (UI), `api.py` (HTTP contract). Google Calendar is the event viewer.

## Current interaction

```mermaid
flowchart LR
  A[Prepare Google read-only data] --> B[Short local context]
  B --> C[ChatGPT Web via authorised Remote Desktop Commander]
  C --> D[Staged proposals]
  D --> E{Human approves?}
  E -->|Yes| F[Google Calendar write]
  E -->|No| G[Discard + record decision]
  F --> H[Optional later outcome feedback]
  H --> I[Reversible learning]
  I -.-> B
```

## Exactly three user-facing panels

| Panel | Purpose | Deliberately omitted |
| --- | --- | --- |
| `chatgpt` — Đề xuất & duyệt | Read/edit/reject/approve up to 3 proposed tasks × 4 Todo | A separate task-list or Calendar editor |
| `data` — Bộ xử lý dữ liệu | Show refresh status and a bounded context payload | Full private Google export |
| `learning` — Vòng tự học | Outcome ratings, lesson evidence and undo controls | Automatic inference that scheduled = completed |

Header has a date selector and read-only **Chuẩn bị dữ liệu** action. Human approval remains a separate explicit button on each draft. After an approved Google write, the UI may show the real Calendar link. Navigation to ChatGPT Web and Calendar is by ordinary external link.

## Formatting and UX rationale

- Present only `Kq:`, `Todo:` and **four** short `- ` actions inside a proposal. Longer SMART metadata is kept out of the Calendar description.
- Use real text nodes (`textContent`) for external/task text, not interpreted HTML.
- Show useful, human-readable connection/error/refresh states; never claim a write happened before Google confirms.
- Mobile-responsive HTML/CSS/JavaScript uses no React/Vite runtime, build step or AI API key.
- Expose history/learning confidence, make feedback deletion and pattern deactivation possible.
- Keep timezone `Asia/Ho_Chi_Minh`; Google Sheet column E remains human-controlled.

## Backend compatibility

The previous deterministic goal/planning domain objects and REST routes still exist but are **not called by the current website**. These are intentional compatibility surfaces, not current navigation options. Update this document if UI behavior changes.

## Non-goals and limits

ChatGPT Web is accessed **on demand in an authorised conversation**, never by trying to reuse a user's web login tokens. This is not an always-on agent or model fine-tuning system. Public hosting and automated Calendar changes without human confirmation are outside scope.
