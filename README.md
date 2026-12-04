# Tool Calendar

**Local-first daily work planner** using **React + TypeScript + Vite**, **FastAPI**, and **Google Calendar**. Each major goal is broken down into **exactly four SMART TODOs**, stored as **plain-text checkboxes inside a Google Calendar event description**. The user previews and confirms changes before they are written.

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
├── AGENT.md                       # 181-line contributor contract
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

## Quick start (local machine)

Requires **Python 3.11+** and **Node.js 20+**.

```bash
git clone https://github.com/dungTudonghoa/tool_calendar.git
cd tool_calendar
git checkout feat/daily-smart-planner

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000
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

## Limits

- A major task becomes **one Calendar event**; its description contains four text TODOs, not four independent Google Tasks.
- API is **HTTP JSON (REST)**; no gRPC or protobuf server has been implemented, as documented in [docs/api.md](docs/api.md).
- No autonomous recurring planning or auto-writing to calendars in this MVP.
- Single-user localhost service, **not authenticated for public Internet hosting**.
- Optional OpenAI-powered subtask text requires a separately configured API key; the deterministic template needs none.

## Security

Never commit `credentials.json`, `token.json`, personal event contents, `.env`, or API keys. OAuth tokens are saved on the local machine. Human reviews and applies live changes; see AGENT.md.
