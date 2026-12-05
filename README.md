# Tool Calendar — ChatGPT Web data bridge

Local-first **HTML/CSS/JS + FastAPI + SQLite** tool for preparing compact
Google Calendar/Sheets context for ChatGPT Web, staging its proposals and
learning from explicit outcome feedback. Google Calendar is the **schedule
viewer and source of truth**. This is not a separate manual planner.

## Quick start (Fedora)

```bash
cd /home/dungna/Documents/2.Code/tool_calendar
systemctl --user status tool-calendar-web.service
```

Open **http://127.0.0.1:8000/** on the same Fedora machine. The web backend
must already be running. For fresh installation, read `docs/deployment.md`;
do not copy or commit OAuth credentials.

### Three screens only

- **Đề xuất & duyệt:** review up to three ChatGPT Web drafts, with exactly
  four Todo actions per task; edit, reject, or explicitly approve the
  Google Calendar write. The approved event link opens in Google Calendar.
- **Bộ xử lý dữ liệu:** Google Calendar/Sheets read-only ingest → private
  SQLite → bounded model context; warns when Sheet date formatting is ambiguous.
- **Vòng tự học:** rate outcomes/usefulness and record actual duration;
  manage transparent, reversible learned patterns.

### Bridge CLI configuration

The bridge CLI loads the private project `.env` (or the current working
directory's `.env`) automatically. Exported environment variables take
precedence. Set `TOOL_CALENDAR_SPREADSHEET_ID` and the matching
`TOOL_CALENDAR_SHEET_GID` in your **untracked** `.env` before running
`python -m tool_calendar.bridge refresh --day YYYY-MM-DD`.
Never commit the spreadsheet ID, OAuth token or local `.env` to GitHub.

### Daily workflow

1. Open the local URL and click **Chuẩn bị dữ liệu** (Google reads only).
2. Click **Sao chép yêu cầu ChatGPT**, use it in the existing ChatGPT Web
   conversation with authorised **Remote Desktop Commander**.
3. ChatGPT invokes the local `bridge context`/ `bridge stage` workflow
   and sends **up to 5 tasks/day (Calendar + pending drafts) × 4 Todo** to private SQLite.
4. Back in the website, click **Nhận đề xuất ChatGPT**, edit and approve
   only the entries you want written. Browse them on Google Calendar.
5. After work, rate actual results in **Vòng tự học**; context for later
   suggestions includes only evidence-validated, relevant lessons.

**Important:** the website does **not** call a ChatGPT Web API on its own.
The ChatGPT conversation has to be started/used explicitly; the local
FastAPI server has no public multi-user authentication.

## Architecture

```mermaid
flowchart LR
  G[Google Calendar + Sheets] -->|READ| D[Local SQLite cache]
  D --> C[Context Builder]
  C --> R[Remote Desktop Commander]
  R <--> A[ChatGPT Web]
  R --> S[Staged proposals]
  S --> H[Human approval]
  H -->|WRITE only after confirmation| G
  H --> L[Feedback + Learning]
  L --> D
```

Google Calendar remains canonical. SQLite is local evidence/cache;
Google OAuth tokens stay separate and gitignored. Background daily
**Calendar → Sheets** journaling is an independently configured service
that never writes `Hiệu suất` column E.

## Developer checks

```bash
.venv/bin/python -m pytest -q tests
.venv/bin/python -m unittest discover -s tests -q
node --check src/tool_calendar/static/app.js
git diff --check
```

There is no React/Vite frontend build requirement. Changes should be made
on a feature branch and reviewed via pull request. Do not use live
Google events for unit tests.

## Contributor documentation (mandatory reading order)

1. **[AGENT.md](AGENT.md)** — rules, context and required reading order
2. **[docs/architect.md](docs/architect.md)** — architecture
3. **[src/](src/)** — code, the authoritative behavior
4. **[tests/](tests/)** — regression contracts
5. **[docs/decisions/](docs/decisions/)** — ADRs and rationale
6. **[docs/api.md](docs/api.md)** — real HTTP/JSON API (no gRPC implemented)
7. **[docs/data-format.md](docs/data-format.md)** — domain/event/storage formats
8. **[docs/use-cases.md](docs/use-cases.md)** — active user flows
9. **[docs/deployment.md](docs/deployment.md)** — local installation and diagnostics
10. **[conversations/](conversations/)** — optional summarized history

Additional documents: [requirements](docs/requirement.md),
[design](docs/design.md), [V4 acceptance](docs/acceptance-v4.md).

**Rule:** Code is source of truth. If docs conflict with code, inspect and
correct the docs; do not invent behavior. Explain **WHY** for decisions,
keep Python functions ≤50 source lines, and let the human verify real
machine changes and Google writes.
