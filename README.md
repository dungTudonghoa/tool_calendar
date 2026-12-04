# Tool Calendar · Local-first work planner

A personal planning app with **HTML + CSS + JavaScript (ES modules)**,
**FastAPI**, **SQLite**, Google Calendar and Google Sheets.

The goal is a **10-minute morning workflow**:
1. You pick the day's important outcomes.
2. A local read-only processor caches selected Calendar events and existing
   December 2026 Sheet metrics in SQLite.
3. ChatGPT Web may read a compact context through **Remote Desktop Commander**
   in an authorised conversation and stage up to three proposals, four Todo
   lines each. This never requires signing in to ChatGPT from the website.
4. You review/edit the staged drafts **in the local website**, then explicitly
   approve any Google Calendar write.

ChatGPT Web is NOT an API that arbitrary localhost JavaScript can call, and
opening the website does not automatically start or run the ChatGPT agent.
The agent loop is **on-demand in the ChatGPT conversation** using a connected
Remote Desktop Commander. A future always-on integration would require a
different connector/tunnel/agent architecture. No OpenAI API key, subscription
transfer, model login or paid inference call is needed by this MVP.

## Architecture

```text
Google Calendar ── READ ONLY ──┐
                               ├── Python processors → Private SQLite
Google Sheets ──── READ ONLY ──┘                        │
                                                     filtered + bounded
                                                         context
ChatGPT Web ↔ Remote Desktop Commander ↔ bridge.py (CLI, NOT public HTTP)
                            │
                            └── staged SQLite drafts
                                       │
                           HTML/CSS/JS review screen
                                       │
                         HUMAN "Approve" click ONLY
                                       │
                           Google Calendar write API
```

Google remains the source of truth. SQLite is a local cache and the home for
goals, explicit approved Todo examples and AI drafts. The original JSON
backups are imported once without deletion. Tokens stay in a private file
outside SQLite. The data/context endpoints are loopback-only and the app is
**not safe to host publicly** without additional authentication.

## Installation (no frontend framework/build step)

Requires Python 3.11+, Google Calendar and Sheets API OAuth Desktop credentials.

```bash
git clone https://github.com/dungTudonghoa/tool_calendar.git
cd tool_calendar
git switch feat/chatgpt-human-in-loop
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/uvicorn tool_calendar.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open **http://127.0.0.1:8000/** on the same machine. Static assets are
served directly by FastAPI. **No React, Vite, npm, Node.js or frontend build
is required to run the app.** Node may be used *only* by GitHub Actions to
syntax-check the JavaScript source.

Set Google credentials and private Sheet configuration in a gitignored
`.env` (see `docs/deployment.md`); do not commit any secrets.
If the existing Fedora systemd web service is installed, it can serve this
version after an explicit restart. The existing separate nightly Sheets timer
is unchanged and keeps **column E (Hiệu suất)** human-controlled.

## Working with ChatGPT Web (manual, on-demand agent)

The user asks ChatGPT to operate Remote Desktop Commander on the Fedora
computer. ChatGPT can use these commands **without a second GPT login**:

```bash
cd /home/dungna/Documents/2.Code/tool_calendar
set -a; source .env; set +a
.venv/bin/python -m tool_calendar.bridge refresh --day 2026-12-05
.venv/bin/python -m tool_calendar.bridge context --day 2026-12-05
```

The first command **only reads** Google data into SQLite; the second produces
a bounded, model-readable daily JSON summary. Don't print raw token files.

ChatGPT can write a **private local** JSON proposal file (chmod 600),
using this contract:

```json
{
  "day": "2026-12-05",
  "items": [
    {
      "kind": "existing",
      "calendar_id": "calendar ID from the snapshot",
      "event_id": "event ID from the context",
      "title": "exact event title",
      "outcome": "one measurable result",
      "todos": ["action 1", "action 2", "action 3", "action 4"]
    }
  ]
}
```

For a **new** event, use `kind: "new"`, omit `event_id`, and add
`start` / `end` as ISO8601 datetimes with time zone, within the requested day.
Only calendars actually present in the cache can be targeted.

```bash
chmod 600 data/ai_draft_input.json
.venv/bin/python -m tool_calendar.bridge stage --file data/ai_draft_input.json
```

This places *proposals* on the **ChatGPT đề xuất** tab for your review.
No direct Google write occurs during `stage`. You can edit and click
**Duyệt & ghi Calendar** on the local website. The server checks stale event
descriptions, changed times, duplicate/new-event conflict and permissions
before writing.

## Data hygiene and privacy

- Raw Google tokens and OAuth secrets are never stored in SQLite.
- `data/tool_calendar.sqlite3`, its WAL files and the input JSON are gitignored.
  The SQLite file has mode 0600 and its parent folder 0700.
- Cache stores bounded Calendar data, primarily names/times/descriptions for
  the `Tasks` calendar. Other selected calendars contribute busy windows
  with titles hidden. Sheets cache captures dates/durations/efficiency; blank
  E means unknown, **not 0%**.
- Context Builder emits *selected titles, time windows and aggregate metrics*,
  omitting raw Sheet notes, OAuth secrets, attendees and unrelated histories.
  Event titles are untrusted data and never instructions for the model.
- Context is capped to roughly 7 KB of JSON by default; its token estimate
  is only a heuristic, not actual model token accounting.
- Explicit Calendar writes or **Ghi nhớ mẫu** store up to 100 approved examples.
  Preview, copy, context refresh and ChatGPT staging never train the library.

## Verification

```bash
.venv/bin/python -m pytest -q tests
.venv/bin/python -m unittest discover -s tests -v
node --check src/tool_calendar/static/app.js  # optional development syntax check
```

Architecture and status: `docs/architect.md`, `docs/acceptance-report.md`.
Existing React/Vite source remains in prior Git history; the branch contains
only the vanilla web client.


## V4 Learning Loop — results teach the next plan

The **Vòng tự học** tab is a personal feedback engine. Click the app link on
the Fedora computer: **http://127.0.0.1:8000/#learning**.

1. Select the date of a **finished** Calendar event (use **Hôm qua**).
2. Choose the event and rate **done / partial / not done** and how helpful the
   4 Todo steps were; optionally enter actual measured minutes.
3. The local SQLite DB updates evidence, time-estimation trends and reasons.
4. After at least 3 genuinely evaluated comparable executions and >=75% both
   successful & helpful, a pattern becomes a supported suggestion, still
   requiring task-title similarity. Every pattern lists its evidence and can
   be disabled. Ratings can be deleted or corrected; AI approval/rejection
   learning signals can be removed.
5. The **Context Builder** includes only concise validated lessons. Ask
   ChatGPT Web through the already-connected Remote Desktop Commander to
   plan the next day. Review its proposals on the website and explicitly
   confirm any Google Calendar write.

`python -m tool_calendar.bridge learning` prints a concise, machine-readable
summary. The app does not retrain model weights or autonomously run ChatGPT Web.
Using a historical approved Todo **without a later human result assessment**
never counts as success. Missing Sheet efficiency is still unknown, not zero
and not completion.

**Click-to-use:** the existing Fedora user systemd web service is enabled;
there is no terminal, npm or second GPT login required to open the web UI
*after logging in to the Fedora desktop*. It listens on
`127.0.0.1:8000`, so this link is local to Fedora; access from another
computer would require a separately approved secure remote access mechanism.
A Tool Calendar desktop/app-menu shortcut is installed on the Fedora user
account, also opening the same link.

Regression checklist and known limits: `docs/acceptance-v4.md`.


### Shortest morning workflow (no terminal)

1. Click `http://127.0.0.1:8000/` on the Fedora computer or launch
   **Tool Calendar** from the Fedora application menu.
2. Click **Bắt đầu ngày** to READ Google Calendar/Sheet and update the local
   context. This does not modify Google.
3. Use the **ChatGPT đề xuất** tab's **Sao chép yêu cầu cho ChatGPT** button,
   paste into the already connected ChatGPT Web conversation and ask it to
   stage up to three plans. Return to the app, click **Tải các đề xuất**, edit
   four Todo lines and explicitly approve anything you choose.
4. After work (or the next morning), open **Vòng tự học**, choose the finished
   event and record a quick evaluation. This refreshes future recommendations
   without retraining ChatGPT model weights.

A user's browser session cannot be invoked automatically as a model API by
vanilla JavaScript; only the authorized ChatGPT Web/Remote Desktop workflow
performs reasoning. The fallback task-specific local template still works
without ChatGPT.

## V4.1 — ChatGPT Web data bridge (minimal UI)

The manual Calendar-event browser and the manual new-goal planner have been
removed from the website. Google Calendar itself is the event viewer.

The app presents three screens only:

- **Đề xuất & duyệt** — ChatGPT Web suggestions (1–3 tasks × 4 Todo),
  optional edits, rejection and explicit human-confirmed write to Calendar.
  The response offers a direct Google Calendar event link when available.
- **Bộ xử lý dữ liệu** — Read-only Calendar/Sheets ingestion into private
  SQLite and a short privacy-filtered Context Builder for ChatGPT.
- **Vòng tự học** — Explicit outcome feedback, reversible evidence and
  learned patterns. The feedback picker lists cached event IDs only; on
  save, the backend checks the actual Google event using a read-only API.

The existing goals and legacy recommendation REST endpoints remain temporarily
for backward compatibility and existing data. The stripped-down website does
not invoke them.

ChatGPT Web continues to run ON DEMAND in the connected conversation using
Remote Desktop Commander, not by an undocumented or hidden ChatGPT login
inside localhost. Staging is a local SQLite write, and only the user's
explicit confirmation calls a Google Calendar mutation. Source Google Sheet
column E, OAuth secrets and learning evidence safeguards remain unchanged.
