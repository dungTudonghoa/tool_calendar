# Tool Calendar

**Local-first daily work planner** using **React + TypeScript + Vite**, **FastAPI**, and **Google Calendar**. Each major goal is broken down into **exactly four SMART TODOs**, stored as **a short result and four bullets inside a Google Calendar event description**. The user previews and confirms changes before they are written.

## Required reading order

1. [AGENT.md](AGENT.md) — human/AI rules, constraints, source-of-truth policy
2. [docs/architect.md](docs/architect.md) — architecture
3. [src/](src/) — **code is the source of truth**
4. [tests/](tests/) — test cases
5. [docs/decisions/](docs/decisions/) — Architecture Decision Records
6. [docs/api.md](docs/api.md) — implemented HTTP JSON contracts
7. [docs/data-format.md](docs/data-format.md) — goal/event formats
8. [docs/use-cases.md](docs/use-cases.md) — scenarios
9. [docs/deployment.md](docs/deployment.md) — local deployment
10. [conversations/](conversations/) — decisions discussed with users, when needed

More context: [Requirements](docs/requirement.md) · [UI/behavior design](docs/design.md).

## Project layout

```text
.
├── AGENT.md                       # 190-line contributor contract
├── README.md
├── src/
│   ├── tool_calendar/             # Python package: domain, OAuth, API, storage, CLI
│   │   ├── api.py                  # FastAPI routes
│   │   ├── core.py                 # Pure SMART and calendar-free-slot algorithms
│   │   ├── google_calendar.py      # Google Calendar API adapter
│   │   ├── ai.py                   # Optional AI
│   │   ├── storage.py
│   │   └── cli.py
│   └── frontend/                  # Vite React TypeScript application
│       └── src/                   # Components, pages, API client, CSS
├── tests/                         # Python unit/API regression tests
├── docs/
│   ├── requirement.md
│   ├── architect.md
│   ├── design.md
│   ├── decisions/
│   ├── api.md
│   ├── data-format.md
│   ├── use-cases.md
│   └── deployment.md
├── conversations/                 # Non-sensitive decision summaries
├── data/goals.example.json
└── pyproject.toml
```

## One-screen Calendar/Sheets workflow

Keep three browser tabs open: tool_calendar (one-screen assistant), Google Calendar, and Google Sheets. Select an existing Calendar event or propose a new slot, inspect exactly four SMART TODOs, edit the description, and click **Sao chép nội dung / Sao chép TODO** to paste into Calendar. You can also choose a confirmed direct Calendar write. The deterministic SMART mode is free and is the only mode exposed in this lightweight assistant.

The next-day local timer imports timed events from the Calendar **Tasks** into the existing Sheet. Only **E / Hiệu suất** needs human input; F/G are conditional formulas, and the importer never writes E. The timer must be activated on the user's actual machine; a configured destination or visible status alone is not proof that scheduling runs.

## Quick start (local machine)

Requires **Python 3.11+** and **Node.js 20+**.

```bash
git clone https://github.com/dungTudonghoa/tool_calendar.git
cd tool_calendar
git checkout feat/daily-smart-planner

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

In a **second terminal**:

```bash
cd src/frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Without Google authorization, you can create local goals and preview offline suggestions. Google Calendar sync requires OAuth Desktop credentials; see [deployment guide](docs/deployment.md).

## Tests and verification

```bash
python -m unittest discover -s tests -v
pytest -q tests
cd src/frontend
npm run build
```

Tests must be run on a machine with the dependencies installed. Do not claim verification without the actual results. Test fixtures do not write to real Google Calendar.

## Automatic next-day Google Sheets logging

At **00:10 Asia/Ho_Chi_Minh**, a local systemd user timer can run `python -m tool_calendar.sheets_sync --apply` to copy the **previous completed day** of timed tasks from the Google Calendar named **Tasks** into the existing **Tháng 12 (2026)** tab. If the computer was offline, the next run catches up missing dates from **2026-12-04**, with `sync_key` deduplication. **This timer is shipped but is not installed/enabled automatically.** See [docs/deployment.md](docs/deployment.md).

The existing sheet is never cleared: the sync appends beneath the last used A:H row. Columns **A** (sequence), **B** (task), **C** (date), **D** (minutes), **H** (source marker) are populated; **E / Hiệu suất is never touched**. F/G receive conditional formulas and remain visually empty until the user enters E. Google Calendar data proves scheduled work, **not completion**. The private spreadsheet ID is configured in a gitignored local `.env`, never committed.

## Limits

- A major task becomes **one Calendar event**; its description contains four text TODOs, not four independent Google Tasks.
- API is **HTTP JSON (REST)**; no gRPC or protobuf server has been implemented, as documented in [docs/api.md](docs/api.md).
- No autonomous recurring **planning** or auto-writing to Calendar events. The separately authorized Sheets journal is a local scheduled import.
- Single-user localhost service, **not authenticated for public Internet hosting**.
- Optional OpenAI-powered subtask text requires a separately configured API key; the deterministic template needs none.

## Security

The local web now protects write requests with a browser CSRF header and Origin/Host validation, sends CSP and other security headers, uses Google OAuth state + PKCE, and atomically stores local tokens with 0600 permissions. Start Uvicorn with `--no-access-log` to avoid exposing OAuth callback codes in request logs. This remains a **single-user loopback service**, not a public or LAN application.

The daily Sheets import requires a **new Google OAuth consent** for the Sheets scope. The human must enable the timer locally; see the deployment guide.

Never commit `credentials.json`, `token.json`, personal event contents, `.env`, or API keys. OAuth tokens are saved on the local machine. Human reviews and applies live changes; see AGENT.md.

## Minimal description format

Calendar event descriptions now contain only `Kq:` and `Todo:` with
four editable `- ` bullet lines. Detailed timing and measurable deliverables
stay in the internal planner; legacy long SMART sections are replaced
when the user explicitly updates that event. The app never changes existing
Google Calendar events automatically.

## Personalised free TODO suggestions

Without an API key, the app selects short four-step templates for debugging,
Calendar/Sheets syncing, slide preparation, studying, research, data analysis,
software, writing and planning. If a job looks similar to one already approved,
it reuses the four steps from the approved example (strict lexical matching;
not machine learning). The suggestion source is shown on the web.

Only **confirmed Calendar writes** and an explicit **Ghi nhớ mẫu** click store
an example. A preview, copy action or merely reading the Calendar does not.
Approved samples remain **only on the user's machine**, in gitignored
`data/todo_examples.json` (mode 0600), up to 100 examples; deleting that file
clears the learned templates. Old Calendar descriptions are never scanned
for training. A suggestion is always editable and never auto-committed.

A future optional Ollama local model may improve unusual tasks; **it is not
installed or used by this feature**, and no paid AI API is required.
