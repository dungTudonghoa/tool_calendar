# ADR 0003 — Local-first HTTP REST for MVP; no gRPC yet

**Status:** Accepted (2026-12-04).

## Context

The app is a single-user local project, while API documentation may eventually cover gRPC/protobuf/interfaces. A browser interface and Python backend already communicate using JSON over HTTP.

## Decision

Keep existing FastAPI REST JSON endpoints as the implemented transport. Document actual interfaces in `docs/api.md`. Do **not** add imaginary RPC or protobuf support without a separate requirement.

## WHY

- Browsers use JSON APIs natively; no gRPC Web proxy is necessary for this MVP.
- OAuth secrets can remain in the Python process.
- Adding gRPC/protobuf now creates new build and deployment complexity without a use case.
- Single-user localhost operation matches the requested human-run workflow.

## Consequences

- Backend binds to loopback; public hosting needs proper authentication and a new ADR.
- If a gRPC consumer arises, define service methods, protobuf messages, error mapping and auth before implementation.
- TypeScript contract is represented as types in `src/frontend/src/api.ts`.
