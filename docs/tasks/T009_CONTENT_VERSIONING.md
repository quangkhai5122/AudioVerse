# T009 — Content Versioning

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T003,T006  |  **As of:** 2026-12-01

## Objective and scope
Introduce immutable edition and canonical event schema versions, migrate old demo runs explicitly; graph editor validators for unreachable/cyclic terminal nodes.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, this task and the linked architecture/spec. Check git status and run baseline unit tests. Stop if a rights/legal/payment action lacks explicit authorization.

## First exact action
```
read docs/engineering/DATA_MODEL.md; read docs/engineering/NARRATIVE_ENGINE.md
```

## Implementation rules
Preserve existing API contracts, event logs and content rights. Add both normal and negative tests, handle network failure/retry/idempotency, and do not silently activate paid external calls. For any infrastructure change record deployment architecture, secrets, monitoring and rollback impact. For model work, preserve prompt/model/dataset licensing and benchmarks.

## Definition of done / acceptance
Existing runs resolve old edition after new publish, deterministic replay hashes match, graph editor rejects dangling routes.

## Evidence checklist
- [x] Code or research artifact checked into documented path (`backend/audioverse/versioning.py`, `backend/audioverse/engine.py`, `backend/audioverse/migrations.py`, `backend/audioverse/main.py`, `backend/tests/test_versioning.py`).
- [x] Relevant requirement IDs (`CAT-03`, `INT-09`, `INT-11`, `INT-13`, `INT-17`) in `FUNCTIONAL_SPEC.md` updated from source table (`docs/product/requirements.psv`).
- [x] Exact tests run and results copied into `SESSION_LOG.md` (`45 passed` in `pytest`, `0` Ruff issues).
- [x] Negative cases, edge conditions and security/rights checks covered (dangling target rejected, terminal-less infinite cycle detected, unsatisfiable preconditions & unreachable scenes detected, fixed edition forbidding AI derivatives, incompatible edition migration rejected `409 EDITION_MIGRATION_INCOMPATIBLE`, non-destructive run fork leaving original run and event hashes untouched).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md` and owner decision/ADR updated.
- [x] Clear next task (`T010 — Analytics, cost ledger, provider circuit breaker`) and a reproducible first command recorded.

## Known risks and out-of-scope
Public production access is blocked until rights, privacy, financial and any game/service licensing obligations are reviewed. Current proof-of-concept must not be mistaken for a cleared commercial product.
