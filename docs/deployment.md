# Local deployment — ChatGPT Web + human approval

## Machine prerequisites
- Python 3.11+; Google OAuth Desktop JSON at a gitignored private location.
- Google Calendar API and Sheets API enabled; a local OAuth token with required
  scopes. No GPT/OpenAI API key required for the ChatGPT Web workflow.
- Linux/Fedora, local user-owned systemd unit optional.

```bash
cd /home/dungna/Documents/2.Code/tool_calendar
git switch feat/chatgpt-human-in-loop
.venv/bin/python -m pip install -e ".[dev]"
systemctl --user restart tool-calendar-web.service
curl -f http://127.0.0.1:8000/api/health
```

The backend serves HTML, CSS and JS from `src/tool_calendar/static/`:
**no Node, npm or frontend build needed**. Use
`http://127.0.0.1:8000/` on the same machine.

Private `.env` contains `GOOGLE_CREDENTIALS_PATH`,
`GOOGLE_REDIRECT_URI`, `FRONTEND_ORIGIN=http://127.0.0.1:8000`,
`TOOL_CALENDAR_SPREADSHEET_ID`, `TOOL_CALENDAR_SHEET_GID`,
`SESSION_SECRET`. Never commit them.

## SQLite migration
By default the DB is `data/tool_calendar.sqlite3` (0600) with directory
permissions 0700. Initial reads copy goals from `data/goals.json` and approved
Todo templates from `data/todo_examples.json`, if present. These JSON files
are preserved and become backups, not canonical sources. SQLite may be backed
up safely with `sqlite3.Connection.backup()` while WAL is active.

## Read-only context for ChatGPT
```bash
set -a; source .env; set +a
.venv/bin/python -m tool_calendar.bridge refresh --day 2026-12-05
.venv/bin/python -m tool_calendar.bridge context --day 2026-12-05
```
The refresh hits Calendar/Sheets READ-only APIs, caching current data.
ChatGPT Web can invoke these through Remote Desktop Commander when connected.
No ChatGPT login in the website. Staged proposals are saved via a chmod-600
JSON input and `python -m tool_calendar.bridge stage --file ...`.

## Approval and recovery
The `ChatGPT đề xuất` tab lists only staged drafts; nothing is written to
Google until an explicit click. Confirm writes recheck Google state and avoid
duplicates. Never automatically approve a stage in a script. The existing
`tool-calendar-sheets-sync.timer` continues independently at 00:10 and
never writes column E. If the Fedora user session is not active and linger
is disabled, systemd user timer may not run at the intended wall-clock time;
Persistent catches up at next activation.

## Daily Sheets journal: prior-day-only schedule

The enabled `tool-calendar-sheets-sync.timer` runs at **00:10 Asia/Ho_Chi_Minh**.
On 2026-12-04 it must import **2026-12-03**; on 2026-12-05 it must
import **2026-12-04**, and so on. The first eligible day is **2026-12-03**
(`INITIAL_DATE`); only dates that have ended can be imported. The timer is
separate from the browser's read-only `/api/data/refresh` action.

Each imported day now uses the established December template: a dark-blue
8-column header, blue date cells, a human-entered percentage column E, and
a yellow **Tổng kết** row with formulas in F/G. The summary stays blank until
at least one efficiency is supplied. The original two manually filled groups
and the month calendar in columns L:N are not modified. Notes in H are clipped
on screen, but keep their full private deduplication key in the cell value.

The timer's `Persistent=true` catches missed activations when the user service
becomes active. The private `data/sheets_sync_state.json` records the last
successful day. Each Sheet row uses a deterministic `sync_key` in column H so
reruns do not duplicate records. A human-entered efficiency in column E remains
untouched; Calendar schedule does not prove task completion.

To inspect the data that would be written, without a Google write:

```bash
cd /home/dungna/Documents/2.Code/tool_calendar
set -a; source .env; set +a
.venv/bin/python -m tool_calendar.sheets_sync --date 2026-12-03
```

To recover a missed day after explicit approval, add `--apply` to that command.
An explicit `--date` replay does **not** advance the automatic state marker;
the next scheduled run rechecks existing `sync_key` values before appending.
The MVP only supports the **Tháng 12 (2026)** tab and stops at December 31;
future months require an explicit scope/configuration change.

## Manual Calendar → Sheets sync from the website

In **Bộ xử lý dữ liệu**, select a December 2026 date and click
**Đồng bộ Calendar → Sheet (ghi dữ liệu)**, then confirm the Google write.
The `POST /api/sheets/sync` route imports existing timed Tasks events for
the chosen day (today or earlier), using the same `sync_key` dedupe and
navy/yellow journal layout as the nightly timer. The response shows how
many new rows were appended. Tasks are ordered by Calendar start time; recognized
existing daily task rows are sorted only within A:H, keeping human values in E
attached to each task and leaving the month calendar beyond H alone. No new OAuth scope or environment variable
is needed beyond the existing Sheets configuration. The button does not
change the nightly `last_synced_date` checkpoint, write column E, or
claim that calendar events were completed. To update the separate SQLite
context snapshot after writing, click **Đọc lại Calendar & Sheets**.
Only the configured **Tháng 12 (2026)** tab is supported.

## Diagnostics
```bash
systemctl --user status tool-calendar-web.service --no-pager
systemctl --user list-timers tool-calendar-sheets-sync.timer
.venv/bin/python -m pytest -q tests
```

Security: single-user localhost application only; no public hosting.


## V4 one-click use & feedback learning

Once Fedora user session starts, `systemctl --user enable tool-calendar-web.service`
keeps the app available at **http://127.0.0.1:8000/**. The browser is the
entire frontend (HTML/CSS/JS). No terminal is needed in daily use. If the
machine is powered off or the Fedora user systemd session is stopped, that
localhost address is unavailable; user lingering is not enabled by default.

Open `/#learning` to review a finished event. Feedback lives only in
`data/tool_calendar.sqlite3`, protected by Unix file permissions. A submitted
rating updates statistics but **never writes back to Google Calendar/Sheets**.
Patterns are evidence-ranked and can be disabled or re-enabled; feedback and
ChatGPT decision signals may be removed. The audit trail documents these
actions. `python -m tool_calendar.bridge learning` prints bounded aggregate
lessons for authorized ChatGPT Web Remote Desktop sessions.

For data source interpretation, the December Google Sheet still has a known
date-locale mismatch warning; do not infer performance from unknown values.

## Optional six-month local history for the existing website (review before rollout)

This feature is **opt-in**; neither merging the PR nor opening ChatGPT enables
it. On Fedora, Tool Calendar remains a browser-only website bound to
`127.0.0.1:8000`, served by the existing user systemd web service.
The Remote Desktop Commander bridge continues to work; no desktop launcher
or standalone application is installed.

With the deployed venv and the private `.env` already configured:

```bash
cd /home/dungna/Documents/2.Code/tool_calendar
# Before the first run, make a private SQLite backup using Python's backup API.
.venv/bin/python -m tool_calendar.bridge history-refresh
.venv/bin/python -m tool_calendar.bridge tasks --from-day 2026-11-06 --to-day 2026-12-06
.venv/bin/python -m tool_calendar.bridge performance --from-day 2026-11-06 --to-day 2026-12-06
.venv/bin/python -m tool_calendar.bridge query --sql 'SELECT COUNT(*) AS total FROM calendar_events'
```

`history-refresh` reads connected Google Calendar and the configured Google
spreadsheet, expands recurring/cross-midnight events, then atomically replaces
the local six-calendar-month window and expires older rows. This command
**never writes Google**. It requires at least one matching monthly sheet tab;
if older tabs are missing, `sheet_coverage_partial=true` reports that Sheet
history is incomplete (Calendar history can still be complete). The currently
supported tab naming convention is `Tháng M (YYYY)`; a different template
requires a separate mapping, not inventing historical data. The old daily
Sheets *writer* remains December-2026-only; this PR does not change it.

Once verified, a human may install the optional timer (do not enable it in the
review worktree):

```bash
PROJECT_DIR=/home/dungna/Documents/2.Code/tool_calendar
mkdir -p ~/.config/systemd/user
sed "s|__PROJECT_DIR__|$PROJECT_DIR|g" deploy/tool-calendar-history-sync.service \
  > ~/.config/systemd/user/tool-calendar-history-sync.service
cp deploy/tool-calendar-history-sync.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now tool-calendar-history-sync.timer
systemctl --user list-timers tool-calendar-history-sync.timer
```

The `tool-calendar-history-sync.service` file is a **systemd user oneshot
job definition**, not a website, server or GUI. It sets the project working
directory, loads the private `.env`, and runs
`python -m tool_calendar.bridge history-refresh`. The matching `.timer`
triggers that job daily. Neither file takes effect just by being committed to
GitHub; the user must install the unit, enable the timer and keep the Fedora
user service environment available. The existing `tool-calendar-web.service`
is independent and continues to serve localhost web pages.

The new timer runs at 00:30 Vietnam time, separately from the existing
00:10 Sheets journal. This is a full six-month read each run (not a Calendar
syncToken implementation); failed Google reads leave the local snapshot
unchanged. Do not enable the timer before checking quota and the actual tabs.
The local index remains a *cache*, not a replacement for the originals.

The CLI `query` uses SQLite `mode=ro`, `query_only`, an authorizer allowlist
and bounded resources; it deliberately does not expose a raw public API.
`tasks` and `performance` are preferred over free SQL. All SQL responses may
contain personal data and should only be requested in an authorized chat.
The old `context` command remains bounded to about 7 KB. The new CLI does not
silently upload all six months to ChatGPT or invoke a GPT API. For staged work,
keep using the existing human-approved `stage --file` flow.

Rollback: disable `tool-calendar-history-sync.timer`, restore the private
SQLite backup if necessary, and redeploy the previously approved code.
Neither Google Calendar nor Sheets is modified by these steps.
