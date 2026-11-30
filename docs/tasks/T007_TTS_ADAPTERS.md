# T007 — Tts Adapters

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T002  |  **As of:** 2026-12-01

## Objective and scope
Implement providers behind TTS interface and protected synthesis jobs. Benchmark Vietnamese pronunciation, first audio latency and cost.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, this task and the linked architecture/spec. Check git status and run baseline unit tests. Stop if a rights/legal/payment action lacks explicit authorization.

## First exact action
```
read docs/engineering/AUDIO_TTS.md
```

## Implementation rules
Preserve existing API contracts, event logs and content rights. Add both normal and negative tests, handle network failure/retry/idempotency, and do not silently activate paid external calls. For any infrastructure change record deployment architecture, secrets, monitoring and rollback impact. For model work, preserve prompt/model/dataset licensing and benchmarks.

## Definition of done / acceptance
At least 2 legally eligible TTS candidates measured; output artifact has checksum, rights ref, char count and normalized audio; provider outage bounded.

## Evidence checklist
- [x] Code or research artifact checked into documented path (`backend/audioverse/tts.py`, `backend/audioverse/migrations.py`, `backend/audioverse/main.py`, `scripts/benchmark_tts.py`, `backend/tests/test_tts_pipeline.py`).
- [x] Relevant requirement IDs (`TTS-02`–`TTS-12`, `TTS-14`, `LOC-02`) in `FUNCTIONAL_SPEC.md` updated from source table (`docs/product/requirements.psv`).
- [x] Exact tests run and results copied into `SESSION_LOG.md` (`42 passed` in `pytest`, `0` Ruff issues, `scripts/benchmark_tts.py` ran cleanly across 2 Vietnamese candidates).
- [x] Negative cases, edge conditions and security/rights checks covered (cross-user private cache isolation, cache revocation on rights change, primary outage bounded retry + failover, QC rejection of non-audio/silence/clipped files, quarantined human narration upload never auto-published, voice clone denied without explicit signed consent + `voice_clone` + `training` rights, live remote cloud TTS returns `503 REMOTE_TTS_DISABLED`).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md` and owner decision/ADR updated.
- [x] Clear next task (`T008 — Authoring CMS and content publishing gate`) and a reproducible first command recorded.

## Known risks and out-of-scope
Public production access is blocked until rights, privacy, financial and any game/service licensing obligations are reviewed. Current proof-of-concept must not be mistaken for a cleared commercial product.
