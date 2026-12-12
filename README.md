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

### Daily workflow — no Remote Desktop Commander needed

1. Open Tool Calendar and choose the day; click **Chuẩn bị dữ liệu** (Google READ only).
2. Enter today’s specific priorities (automatically retained for that selected date on this browser). Click **Sao chép yêu cầu & mở ChatGPT**; the site copies the full prompt, shows a reviewable preview and opens a new ChatGPT tab. **Paste with Ctrl+V**. ChatGPT Web cannot be reliably prefilled by opening its home URL. Direct day priorities outrank monthly goals. The prompt is never included in the URL.
3. Copy the JSON response and paste into **Dán kết quả JSON từ ChatGPT**. Click **Nhập JSON & xem đề xuất**. This stages only local SQLite drafts and validates at most five tasks per day and four Todo steps per task.
4. Review/edit each draft and click **Duyệt & ghi Calendar**. This is the only approval action that can write Google.
5. Record actual results in **Vòng tự học**. ChatGPT receives evidence-based lessons next time.

The import path requires the local FastAPI application to be running (and the latest GitHub code deployed). It does **not** require Remote Desktop Commander after installation. The app has no automatic ChatGPT Web login or inference API.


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

### Six-month local history (optional, review before enabling)

After deploying an approved version, run
`python -m tool_calendar.bridge history-refresh` to read six months into
SQLite. `bridge tasks`, `bridge performance` and `bridge query` provide bounded
local read-only retrieval for authorized ChatGPT Web Remote Desktop Commander
sessions. Continue using the existing browser-based site; see
[deployment](docs/deployment.md) and
[ADR 0013](docs/decisions/0013-six-month-local-web-sql.md).
The existing app stays private on localhost and Google writes still require
human confirmation.

### FAQ — SQLite, chi phí và thêm người dùng

**SQLite có đủ dùng, và có mất phí không?** Có. Với Tool Calendar chỉ một
người dùng, lưu dữ liệu 6 tháng và truy vấn SQL trên cùng một máy, SQLite
phù hợp: không cần database server, hỗ trợ index/transaction/WAL và backup.
SQLite là phần mềm public-domain, **không thu phí bản quyền**:
https://www.sqlite.org/copyright.html. Chi phí có thể phát sinh từ máy chạy,
điện, sao lưu, mạng hoặc dịch vụ hosting; đó không phải phí SQLite. SQLite
không thay thế cơ chế sao lưu định kỳ. Nếu về sau có nhiều luồng ghi đồng thời,
cần đo tải trước khi cân nhắc PostgreSQL.

**Nếu có thêm một người dùng thì có cần deploy không? Có thể miễn phí không?**
Không nhất thiết. Nếu cả hai được phép xem **cùng một dữ liệu**, có thể tiếp
tục để FastAPI/SQLite trên Fedora, sau một PR khác bổ sung xác thực và cổng
truy cập riêng (ví dụ Tailscale Serve trong mạng riêng). Tailscale có gói
Personal miễn phí cho nhu cầu cá nhân đủ điều kiện; xem điều kiện/giới hạn
hiện hành tại https://tailscale.com/pricing. Nếu mỗi người có lịch và Sheets
riêng, **ứng dụng hiện tại chưa hỗ trợ hai tài khoản tách dữ liệu**: cần thiết
kế user/session, Google OAuth từng người, phân quyền, và cô lập dữ liệu trước
khi cho họ đăng nhập. Không chỉ cần mở port hoặc dùng URL public.

Có thể thử một số cloud host miễn phí, nhưng với SQLite **phải kiểm tra lưu
trữ bền vững**. Ví dụ Render Free có filesystem tạm: SQLite có thể bị mất sau
restart/redeploy, không phù hợp làm nơi lưu dữ liệu chính nếu thiếu dịch vụ
lưu trữ bền vững hoặc quy trình phục hồi: https://render.com/docs/free.
Trong phạm vi PR này vẫn **chỉ một người dùng, chỉ web localhost, không deploy
Internet và không có Desktop App**.
