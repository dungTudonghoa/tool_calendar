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
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000 --no-access-log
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
uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

When `src/frontend/dist` exists, FastAPI can serve the built static frontend at **http://127.0.0.1:8000**. If OAuth returns to the dev frontend, set `FRONTEND_ORIGIN=http://127.0.0.1:8000` on the backend before launching.

## Security notes

**Security update (December 2026):** Run Uvicorn with `--no-access-log` to
avoid putting authorization codes from the OAuth callback into access logs.
The server accepts only loopback Host names, and rejects browser cross-site
writes (Host/Origin and a mandatory custom `X-Tool-Calendar-Request: 1`
header on JSON mutations). The React client adds the header automatically.
No permissive CORS is configured. Direct CLI API clients must include it.

Google OAuth uses a signed state cookie and PKCE. Credentials, OAuth tokens,
local goals and sync state are written with atomic owner-only (0600) files.
Recommended local permissions: `chmod 600 credentials.json .env`.
The backend adds CSP, frame denial, no-sniff, referrer and API no-cache
headers. Google Fonts remote imports were removed.

**Limit:** This is NOT authentication for LAN or Internet access. Keep ports
bound to `127.0.0.1`; do not publish through reverse proxies. Malicious
software running as the same OS user remains able to access local data.
If your Google credentials leak, revoke access from your Google Account.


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

## Install automatic December journal (human action required)

This is a **separate scheduled Sheets write**, not an automatic creation of Google Calendar events. The task is delivered in the repo but will **not run until installed locally**.

1. Export the private spreadsheet ID into a gitignored `.env` file in the repository root:

```bash
cp .env.example .env
# Edit .env to set TOOL_CALENDAR_SPREADSHEET_ID=<private value from your Google Sheets URL>
# Keep your private ID out of README and public commits.
```

2. To run the backend/CLI in the shell, load the variables from `.env` (POSIX):

```bash
set -a
source .env
set +a
```

3. The same OAuth token must have **Google Sheets** permission. Reconnect through the React UI (Google consent screen) after installing the feature so the expanded scope is granted. The credential file must be local and excluded from Git.

4. Preview an earlier completed day without modifying the spreadsheet:

```bash
python -m tool_calendar.sheets_sync --date 2026-12-04
```

5. To explicitly backfill a verified day, run:

```bash
python -m tool_calendar.sheets_sync --date 2026-12-04 --apply
```

6. Install the service/timer with the actual **absolute** path to the repository. `__PROJECT_DIR__` is a template placeholder, not a valid runtime path:

```bash
mkdir -p ~/.config/systemd/user
PROJECT_DIR="$(pwd)"
sed "s|__PROJECT_DIR__|${PROJECT_DIR}|g" deploy/tool-calendar-sheets-sync.service > ~/.config/systemd/user/tool-calendar-sheets-sync.service
cp deploy/tool-calendar-sheets-sync.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now tool-calendar-sheets-sync.timer
systemctl --user list-timers tool-calendar-sheets-sync.timer
```

The timer is set to **00:10 `Asia/Ho_Chi_Minh` daily** and invokes `python -m tool_calendar.sheets_sync --apply`. It logs yesterday and any missing days beginning **2026-12-04** until **2026-12-31**. If the timer was installed late, it will catch up; event rows already tagged `sync_key` are ignored. On headless machines, a user systemd manager may require linger; this must be verified by the human on the target machine.

7. If debugging on Fedora/Linux, obtain real system logs:

```bash
systemctl --user status tool-calendar-sheets-sync.timer
journalctl --user -u tool-calendar-sheets-sync.service -n 100 --no-pager
```

**Do not accidentally run `--apply` while merely testing configuration.** The Sheet contains pre-existing dated data and formulas; the sync is append-only under used A:H rows. No extra monthly tabs are created. If OAuth or sheet access fails, report sanitized logs; the human verifies and retries.
