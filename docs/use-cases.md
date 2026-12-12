# Use cases — current V4.1 behavior

**Executable contracts:** `src/tool_calendar/`, regression tests under `tests/`. Google Calendar is the place to browse actual scheduled work. The website does not offer a separate existing-event browser or manual new-goal planner.

## UC-01 — Prepare today's context for ChatGPT

**Actor:** human. **Prerequisites:** local backend running, Google OAuth connected.

1. Open `http://127.0.0.1:8000/` and choose the target date.
2. Click **Chuẩn bị dữ liệu**.
3. The server uses Google Calendar and Sheets READ requests to refresh the local SQLite snapshot.
4. The Context Builder returns a short, bounded day plan input and validated learning observations.
5. The web UI shows the refresh result; it does not create a Google event.

**Exceptions:** OAuth unavailable => show an error; Sheet date mismatch => show a warning; missing human-entered efficiency => keep unknown rather than zero.

## UC-02 — Ask ChatGPT Web to propose tasks

**Actor:** human and ChatGPT Web; Remote Desktop Commander is optional.

1. The website shows Calendar task count, pending new drafts and remaining new-task capacity, with draft time windows excluded from free slots.
2. Add current-day priorities (one per line). Browser localStorage retains them **by selected date** on that browser; they have precedence over generic monthly goals, and are not inferred from aggregated efficiency.
3. Click **Sao chép yêu cầu & mở ChatGPT**: the site assembles a full prompt, displays it for review, copies it to the clipboard, and opens ChatGPT in a new tab. The human pastes with Ctrl+V; ChatGPT Web is not automatically prefilled and the prompt is never embedded in a URL. **Chỉ sao chép yêu cầu** is the manual alternative.
4. ChatGPT must consider direct same-day priorities in their entered order **before** unfinished existing events and monthly goals, returning **at most 5 daily tasks**, with **exactly 4 short Todo actions per task**. Never fabricate tasks merely to reach 5. Tasks rated **100% Hiệu suất** on previous dates are excluded.
5. Copy ChatGPT's JSON and use **Dán clipboard & nhập bản nháp**, or manually paste it and click **Nhập JSON đã dán**. Common ChatGPT rendering artifacts are normalized before JSON parsing.
6. The import endpoint stages valid drafts in private SQLite only; the website scrolls to the review cards. Every Calendar write still requires an explicit user confirmation.

**Exceptions:** cached calendar source not available => reject staging; invalid title, calendar, time or Todo count => reject with a validation error. Clipboard permission denied => fall back to Ctrl+V. **Staging is local-only**, never a Google write. The browser does not call ChatGPT autonomously.

## UC-03 — Approve or decline a staged task

**Actor:** human.

1. Select a pending ChatGPT proposal in the website.
2. Optionally edit its short `Kq:`/`Todo:` description.
3. Click **Duyệt & ghi Calendar** and confirm explicitly; alternatively choose **Không chọn gợi ý**.
4. FastAPI validates the current Google event's title, description and time or checks writable calendar/busy windows for a new event.
5. Only after passing validations is Calendar created or edited; show the returned event link if available.
6. Store the approval/rejection signal separately as learning preference evidence.

**Exceptions:** stale original event, conflicting time, expired start or unavailable OAuth => no success claim; replaying an already applied draft is rejected. Declining a draft never changes Google.

## UC-04 — Evaluate a completed task

**Actor:** human.

1. Open **Vòng tự học**, pick a date with cached Tasks events (use **Chuẩn bị dữ liệu** if cache is missing).
2. Select the compact event entry and record outcome, Todo usefulness, possible issue and optional actually spent minutes.
3. The server fetches the real Google event read-only to validate the entry.
4. Store evidence in SQLite and rebuild local learned patterns.
5. View summary and disable an unhelpful pattern, delete a feedback record or remove an approval/rejection signal to reverse its influence.

**Exceptions:** missing event or disconnected Google => reject feedback without asserting completion. No feedback operation writes Calendar or Sheets.

## UC-05 — Append previous day's work journal to Sheets

**Actor:** local, explicitly installed systemd timer (independent of the web).

1. At the configured daily schedule, the sync process identifies dates not yet logged.
2. It reads timed Tasks Calendar events and deduplicates by `sync_key`.
3. It appends A–D and F–H to the configured December 2026 tab.
4. Column E (`Hiệu suất`) remains exclusively human-entered.
5. On successful Google acknowledgment, advance the local checkpoint.

**Exceptions:** OAuth missing or Google errors => fail without inventing success; the persistent timer can catch up after the computer resumes. Next month requires separate Sheet mapping and approval.

## UC-06 — Manually sync Calendar events into Google Sheets from the website

**Actor:** user on the local Data screen.

1. Choose a date in December 2026 (today or earlier).
2. Click **Đồng bộ Calendar → Sheet (ghi dữ liệu)** and explicitly confirm the Google write.
3. The API reads timed events from the Tasks calendar and looks for existing `sync_key` markers.
4. New tasks are ordered by Calendar start time (Asia/Ho_Chi_Minh), not title. Existing recognized tasks in the same contiguous daily block are reordered using `sortRange` limited to A:H, preserving human-entered efficiency in E and the independent calendar grid beyond H.
5. It adds only missing tasks using the existing navy header, yellow summary and protected E-column rules.
6. The UI displays source event count and number of newly appended rows; replaying a date creates no duplicates.
7. The scheduled next-day checkpoint remains independent of this manual action.

**Exceptions:** unsupported month, future date, disconnected Google, missing Tasks calendar/Sheet config or failed Google request => no success message. This is a schedule journal, not task completion evidence.

## Historical compatibility (not current user-facing UI)

The backend still exposes legacy goal, planner, copy/enrich endpoints. They are intentionally retained for compatibility and tested behavior, **not available as manual website screens**. Removing them would be a separate change requiring approval and its own ADR.

## Non-goals

- No automatic model invocation solely from opening the local website.
- No OpenAI API requirement and no second login to ChatGPT in the browser.
- No Google Tasks item synchronization or completion inference from scheduling.
- No public Internet exposure of the local single-user FastAPI instance.

## Daily proposals from monthly goals
In Đề xuất & duyệt, select a date, enter one monthly goal per line, and save.
When ChatGPT's prompt is copied, those month-specific goals complement
same-day priorities, existing events and free slots. ChatGPT may derive
measurable short tasks but must not infer progress or fill ungrounded slots.
Every staged suggestion remains subject to explicit Google write approval.
