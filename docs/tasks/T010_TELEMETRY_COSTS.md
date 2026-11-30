# T010 — Telemetry Costs

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T006,T007  |  **As of:** 2026-12-01

## Objective and scope
Add privacy-aware event taxonomy, AI token/character ledger, provider cost limits and kill switch.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, this task and the linked architecture/spec. Check git status and run baseline unit tests. Stop if a rights/legal/payment action lacks explicit authorization.

## First exact action
```
read docs/engineering/OBSERVABILITY.md; python scripts/cost_model.py
```

## Implementation rules
Preserve existing API contracts, event logs and content rights. Add both normal and negative tests, handle network failure/retry/idempotency, and do not silently activate paid external calls. For any infrastructure change record deployment architecture, secrets, monitoring and rollback impact. For model work, preserve prompt/model/dataset licensing and benchmarks.

## Definition of done / acceptance
Run cost estimated from actual billed units; quota denies jobs atomically; analytics opt-out respected; overspend alerts tested.

## Evidence checklist
- [x] Code or research artifact checked into documented path (`backend/audioverse/telemetry.py`, `backend/audioverse/migrations.py`, `backend/audioverse/main.py`, `backend/tests/test_telemetry_costs.py`).
- [x] Relevant requirement IDs (`OPS-01`–`OPS-05`, `OPS-07`, `OPS-08`, `BIL-07`, `BIL-08`, `LIB-07`) in `FUNCTIONAL_SPEC.md` updated from source table (`docs/product/requirements.psv`).
- [x] Exact tests run and results copied into `SESSION_LOG.md` (`46 passed` in `pytest`, `7 passed` in `flutter test`, `0` Ruff & Flutter analyze issues).
- [x] Negative cases, edge conditions and security/rights checks covered (analytics opt-out suppresses recording, raw story text & PII redacted from telemetry, duplicate idempotent debit never double-charges, atomic per-user cap denial `429 USER_COST_CAP_EXCEEDED`, append-only `ai_cost_ledger` DB trigger, provider circuit breaker opens on 3 failures & blocks debits `503 PROVIDER_CIRCUIT_OPEN`, remote kill switch immediately halts narrative AI, TTS, and cost debits `503 FEATURE_KILL_SWITCH_ACTIVE`, overspend 2x baseline alert emitted).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md` and owner decision/ADR updated.
- [x] Next milestone (`T011`–`T014`) explicitly recorded as `BLOCKED` pending owner decisions (`D001`–`D008`) and external legal/payment/compliance gates.

## Known risks and out-of-scope
Public production access is blocked until rights, privacy, financial and any game/service licensing obligations are reviewed. Current proof-of-concept must not be mistaken for a cleared commercial product.
