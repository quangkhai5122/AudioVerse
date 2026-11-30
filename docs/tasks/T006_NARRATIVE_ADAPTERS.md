# T006 — Narrative Adapters

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T002 plus benchmark fixtures  |  **As of:** 2026-12-01

## Objective and scope
Implement provider gateway, planner/writer strict JSON, validated draft, bounded retries and fallback; model cannot change canonical world state.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, this task and the linked architecture/spec. Check git status and run baseline unit tests. Stop if a rights/legal/payment action lacks explicit authorization.

## First exact action
```
read docs/engineering/NARRATIVE_ENGINE.md; python -m pytest
```

## Implementation rules
Preserve existing API contracts, event logs and content rights. Add both normal and negative tests, handle network failure/retry/idempotency, and do not silently activate paid external calls. For any infrastructure change record deployment architecture, secrets, monitoring and rollback impact. For model work, preserve prompt/model/dataset licensing and benchmarks.

## Definition of done / acceptance
Adversarial state test suite passes; no paid inference in CI; rights and budget checks block remote calls; manual quality evaluation logged.

## Evidence checklist
- [x] Code or research artifact checked into documented path (`backend/audioverse/narrative_ai.py`, `backend/audioverse/ai.py`, `backend/audioverse/migrations.py`, `backend/audioverse/settings.py`, `backend/audioverse/main.py`, `backend/tests/fixtures/narrative_eval_cases.json`, `backend/tests/test_narrative_ai.py`).
- [x] Relevant requirement IDs (`NAR-02`–`NAR-12`, `SEC-05`) in `FUNCTIONAL_SPEC.md` updated from source table (`docs/product/requirements.psv`).
- [x] Exact tests run and results copied into `SESSION_LOG.md` (`39 passed` in `pytest`, `0` Ruff issues).
- [x] Negative cases, edge conditions and security/rights checks covered (hallucinated key/Vy contradictions, supernatural rule break, meta-AI leak, English/Vietnamese prompt injection, unsafe content moderation block, budget exhaustion cap, stream-only rights denial, `ai_enabled=False` flag block, remote provider `503 REMOTE_AI_DISABLED`, bounded retry failover & authored fallback, canonical state immutability).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md` and owner decision/ADR updated.
- [x] Clear next task (`T007 — TTS API adapters + benchmark & audio pipeline`) and a reproducible first command recorded.

## Known risks and out-of-scope
Public production access is blocked until rights, privacy, financial and any game/service licensing obligations are reviewed. Current proof-of-concept must not be mistaken for a cleared commercial product.
