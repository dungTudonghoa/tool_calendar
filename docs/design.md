# Design — task planning experience

## UX intent

Modern, calm, readable productivity dashboard implemented in vanilla HTML/CSS/JavaScript. This is **design inspiration only**; do not reproduce another product's graphics or branding.

## User-visible regions

1. **Single-screen assistant:** an existing Calendar event or new-goal workflow, without a four-page dashboard.
2. **Daily overview:** date switcher, summary metrics and proposed focus duration.
3. **Planning controls:** work window, goal count, template/opt-in AI and busy calendars.
4. **Proposal review:** one card per major task, four short editable bullet actions in description.
5. **Calendar commit:** explicit per-event confirmation and a link to the created event.
6. **Existing-event editor:** select a timed event, preview/edit four TODOs, copy to the clipboard for manual paste or explicitly patch the description.

## Interaction and feedback rules

- Never save while editing form fields.
- Disable Calendar write when not connected.
- Explain when slots are not available, rather than inventing availability.
- Keep progress/spinner visible during network requests.
- Treat deleted goals and stale proposals as an error on commit.
- Use mobile-responsive single-column cards and accessible labels.
- Preserve keyboard focus indications and form contrast.
- Format dates in Vietnamese and `Asia/Ho_Chi_Minh`.

## SMART checklist structure

| Step | Intent | Evidence |
| --- | --- | --- |
| 1 | Define acceptance criteria | Checkable criteria list |
| 2 | Prepare resources | Named and counted inputs |
| 3 | Execute and produce | Verifiable draft/artifact |
| 4 | Verify against criteria | Recorded pass/fail observations |

Each step receives a deadline and allocated duration. AI is an optional variation, never a requirement.

## Design rationale

A predictable, deterministic template remains useful offline and without per-token costs. The AI mode is user-initiated to prevent surprise billing and unnecessary disclosure. A one-card-per-goal layout keeps four TODOs visibly grouped under their parent outcome.

## December Google Sheets journal policy

Google Calendar event duration is not the same as completed effort. The importer logs scheduled event name/date/minutes at the start of the following day; it **does not estimate Hiệu suất**. User-entered E drives F/G calculations only afterward. Preserve existing rows and notes. The importer is intentionally separate from the visual dashboard so it can run through a human-installed local systemd timer.

## Minimal Calendar description

Use `Kq: <kết quả>` followed by `Todo:` and four short `- ` lines.
The internal planner may still track durations/deliverables, but do not
dump those into Calendar descriptions. Users may freely refine the four
actions before copying or confirming a direct write.


## V3 flow design

The app uses a sidebar with four tabs (existing event, new goal, ChatGPT
staged drafts, data/context). A compact four-stage swimlane shows:
**You → Automatic → ChatGPT → You approve**.
All UI text from Google and ChatGPT is inserted with DOM `textContent`,
not HTML injection. No inline scripts, no external fonts, no frontend bundles.

A ChatGPT proposal does not edit Calendar. The user can edit the short
`Kq:`/`Todo:` text and must click an explicit confirm button before
Google Calendar API writes. A rejected stale update leaves source data
unchanged.
