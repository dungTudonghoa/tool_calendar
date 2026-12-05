# ADR 0001 — React + FastAPI instead of Streamlit

**Status:** Accepted (2026-12-04).

## Context

The user explicitly rejected Streamlit's interface aesthetics and gave a polished React/TypeScript video as visual inspiration. The Python SMART planner already existed.

## Decision

Use React + TypeScript + Vite for UI, FastAPI as a JSON API, and keep Python SMART/calendar libraries separate from rendering. All executable code lives under `src/`.

## WHY

- React allows fine control over card layouts, responsiveness, navigation and interactions.
- A standalone backend preserves tested planning logic, OAuth and Google Calendar adapters.
- TypeScript type definitions document transport payloads without coupling browser code to Python internals.

## Consequences

- Requires Node.js and Python locally.
- Development runs two processes (Vite and Uvicorn).
- Streamlit app and dependency must be removed.
- We must check Python tests and TypeScript builds separately.
