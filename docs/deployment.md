# Local deployment and verification

**Deployment target:** trusted local development machine (not public Internet hosting).

## Prerequisites

- Python >=3.11, Node.js >=20 and npm.
- Google account with access to intended calendars (Tasks, Blocks, Meetings are common choices).
- Google Cloud project with **Google Calendar API** enabled.
- OAuth consent configured and OAuth Client ID created for a **Desktop application**.
- Downloaded Desktop OAuth JSON saved locally as `credentials.json`.
- This JSON and refresh token must never enter Git.

## Setup

```bash
git clone https://github.com/dungTudonghoa/tool_calendar.git
cd tool_calendar
git checkout feat/daily-smart-planner
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

If using optional AI, install `pip install -e ".[ai,dev]"` and export `OPENAI_API_KEY`; otherwise AI is disabled.

## Start backend

```bash
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000
```

FastAPI reads the local JSON backlog (`data/goals.json`), creates it when a goal is saved, and keeps Google token in `~/.config/tool_calendar/token.json`. Optionally set `GOOGLE_CREDENTIALS_PATH`, `GOOGLE_TOKEN_PATH`, `TOOL_CALENDAR_DATA` and `SESSION_SECRET`.

## Start React frontend

```bash
cd src/frontend
npm install
npm run dev
```

Open **http://localhost:5173** and use **Connect Google Calendar**. Vite proxies `/api` to backend at `http://127.0.0.1:8000`. OAuth callback defaults to `http://127.0.0.1:8000/api/auth/callback`; successful auth returns to `http://localhost:5173`.

## Tests

```bash
python -m unittest discover -s tests -v
pytest -q tests
cd src/frontend
npm run build
```

The human running the real machine supplies command output and stack traces for any failures. AI analyzes evidence and suggests a patch; human verifies and applies.

## Static build (optional)

```bash
cd src/frontend
npm run build
cd ../..
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000
```

When `src/frontend/dist` exists, FastAPI can serve the built static frontend at **http://127.0.0.1:8000**. If OAuth returns to the dev frontend, set `FRONTEND_ORIGIN=http://127.0.0.1:8000` on the backend before launching.

## Security notes

- Do not expose port 8000 or 5173 on a shared/public interface.
- A single-user app is **not** an authenticated multi-user service.
- Prefer a machine-local session; browser/server host should be trusted.
- Ignore `credentials.json`, `token.json`, `.env`, and `data/goals.json` in git.
- Test using dummy events before applying to a real Calendar.
- User confirmation is mandatory before a Calendar insert or patch.

## Human–AI debugging contract

1. Human starts service and reproduces the issue.
2. Human copies redacted stack trace, error log or dmesg output when relevant.
3. AI identifies likely cause and prepares a minimally scoped patch.
4. Human validates changes locally and approves deployment.
