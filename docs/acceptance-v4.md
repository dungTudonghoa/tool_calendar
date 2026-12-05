# Tool Calendar V4 — Learning Loop acceptance record (04/12/2026)

Branch: `feat/learning-loop-v1` (to be reviewed; no automatic merge into main).

## What was delivered

| Criterion | Status | Verification |
| --- | --- | --- |
| Vanilla HTML/CSS/JS remains the frontend | PASS | Chrome headless renders new Learning Loop tab, no npm/frontend build |
| Evaluation form after a completed Calendar event | PASS | Result, Todo usefulness, reason, optional actual minutes; API checks event via Google READ |
| One evaluation per event/day | PASS | SQLite unique key; updates replace old value |
| No credit for an un-rated approval | PASS | Tests ensure approved Todo only is not promoted |
| Evidence threshold for reusable TODO | PASS | >=3 rated observations; >=75% done+good; high confidence >=5 with >=80% |
| Learn time-estimation signals from actual measurements | PASS | Only with >=3 explicit measured executions per category |
| Learn acceptance/rejection trends without asserting importance | PASS | Separate draft decisions with >=3 samples |
| Clear feedback/pattern controls | PASS | Delete human feedback, disable/enable pattern and remove decision signals |
| Compact ChatGPT context with validated lessons | PASS | Only top patterns, summarized problems and hints; normal context byte cap retained |
| No new ChatGPT login or OpenAI API costs | PASS | Existing ChatGPT Web + Remote Desktop bridge; no model call inside local frontend |
| Google writes only on human confirmation | PASS in simulated tests | Read/preview/learn/stage never writes Calendar/Sheets; no real Google mutation made in this rollout |
| Google Sheets E stays human-controlled | PASS | V4 does not modify the nightly Sheets writer or Sheet column E |
| Live 10-minute habit | NOT YET MEASURED | A real morning time trial is required |
| Date values in existing December Google Sheet fully clean | NOT RESOLVED | Previous en_US locale versus displayed day/month mismatch remains at source |
| Use from any device through a public Internet URL | NOT INCLUDED | Web binds strictly to Fedora 127.0.0.1 for privacy; requires local access or a separately secured tunnel |
| Fully autonomous ChatGPT Web without initiating chat | NOT INCLUDED | ChatGPT Web is not a localhost model API; on-demand Remote Desktop path retained |

## Automated & UI verification
- `python -m pytest -q tests` — 86 PASS (plus one library warning).
- `node --check src/tool_calendar/static/app.js` — syntax PASS.
- Headless Chrome on temporary local port 8002 rendered `/#learning`.
- HTTP 200 for `/`, `/app.js`, `/style.css`, `/api/health`,
  `/api/learning/summary`, `/api/learning/feedback`,
  `/api/data/context`.
- POST mutation without CSRF-protection header rejected with HTTP 403.
- Learning tables were initialized on Fedora with no fabricated ratings.
- Follow-up after deployment: recheck port 8000, OAuth connected, Sheets timer
  active, new PR and GitHub Actions checks.

## Basic human acceptance procedure
1. From the Fedora browser, open `http://127.0.0.1:8000/#learning`.
2. Select a past day (or click "Hôm qua"), choose an event and record a result.
3. Return to "Vòng tự học" to see the feedback and delete it if it was only
   a test. No Calendar modification occurs.
4. After rating at least three genuine, similar jobs, see confidence evidence.
5. Ask ChatGPT Web to read the new `bridge context --day ...` output and
   stage up to three tailored tasks. Review drafts before any Calendar write.

This is feedback-based learning, NOT fine-tuning of ChatGPT weights.


## Post-deployment verification — Fedora production URL

- Date: 2026-12-04 (Asia/Ho_Chi_Minh).
- Git branch deployed: `feat/learning-loop-v1`.
- `http://127.0.0.1:8000/`: HTTP 200, `LOCAL WORKSPACE / V4`.
- `/api/health`: version `0.4.0`, ok=true.
- `/api/auth/status`: Google OAuth connected=true.
- `/api/learning/summary`: HTTP 200; 0 actual feedback, 0 validated
  patterns; no synthetic user ratings stored on the production database.
- `/api/data/context`: HTTP 200; includes the new bounded learning summary.
- Existing AI draft from the previous version: still present.
- Google Sheets nightly timer: active. Existing Sheet writer unmodified.
- CSRF: direct POST without custom header returns HTTP 403.
- Local SQLite: file mode 0600, gitignored; no personal database committed.
- `tool-calendar-web.service`: enabled + active under Fedora user systemd.
- Desktop menu shortcut: `~/.local/share/applications/tool-calendar.desktop`.
- GitHub PR #3: draft, targeting `feat/daily-smart-planner`; CI checks
  passed for initial feature commit.
- New **Bắt đầu ngày** UI action only READS Google and refreshes the local
  context; **Sao chép yêu cầu cho ChatGPT** prepares the on-demand Remote
  Desktop request, without an AI API or a second GPT login.

The app is **one click to open and use locally on the Fedora workstation**,
not a public Internet-hosted website. A separate secure remote-access product
would be needed to open this localhost URL from another computer. Systemd
user services start when the user logs in; `loginctl` reported
`Linger=no`, so background uptime without a login session is not guaranteed.

## V4.1 acceptance — bridge-only website

- Removed both unwanted screens and their JavaScript handlers; only
  proposals/approval, data/context and learning remain.
- Added a cached-task-only read endpoint for selecting a completed job to
  evaluate. No duplicate Calendar browsing UI.
- Maintained one-to-four Todo formatting and human confirmation prior to
  any Google Calendar change; the successful response can link directly
  to the event in Google Calendar.
- No user Calendar or Sheet records modified in automated validation.
- A human-approved Google write and a real 10-minute morning time trial
  are deliberately outside automated tests and remain to be assessed.
