# ADR 0012 — ChatGPT Web clipboard import without Remote Desktop

Status: implemented (2026-12-05).

## Context
The remote shell connector has a monthly quota. The user wants to continue the existing ChatGPT Web → review → Calendar → learning workflow without Remote Desktop Commander for routine planning. Tool Calendar is a loopback-only FastAPI application; exposing the local API publicly or storing ChatGPT credentials would violate the local-first design.

## Decision
- The local **Copy context + prompt** button packages the current bounded SQLite context, learning evidence, and a writable Calendar identifier into a user-controlled clipboard prompt.
- The user pastes the prompt into ChatGPT Web, then pastes the assistant's structured JSON response into Tool Calendar.
- The new `POST /api/ai/drafts/import` accepts a day and up to five items and invokes the **same** deterministic `stage_proposals` validation as Remote Desktop stage.
- Duplicate pending new tasks with the same target, title and start time are refused. Existing-event edits still require original event ID/title and a valid source snapshot.
- Import persists proposals only in the private SQLite database. It never calls Google Calendar/Sheets write APIs.
- A separate user confirmation still gates each Google Calendar create/update, including read-only preflight, permission, freshness and overlap checks.

## Consequences
- Daily planning needs only copy prompt → paste ChatGPT → copy JSON → paste Tool Calendar → review/approve; no remote terminal.
- No ChatGPT API key, browser scraping, external webhook, tunnel, or publicly accessible SQLite endpoint.
- Fresh data still requires the local Google OAuth-connected app; user must use **Chuẩn bị dữ liệu**.
- Deploying new code to the running Fedora service is a separate action from merging GitHub PRs. The app must be running locally for clipboard import to work.

## Rejected alternatives
- Opening FastAPI to the Internet: unauthenticated endpoints would expose personal schedule and allow unsafe mutations.
- Using GitHub issues or commits to carry private daily JSON: would disclose personal planning data to repository history and couple transient state to code review.
- A separately paid AI API/automated ChatGPT login: unnecessary cost/credential handling and not equivalent to the user's ChatGPT Web conversation.
