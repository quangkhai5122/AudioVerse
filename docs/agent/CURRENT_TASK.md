# CURRENT_TASK — one next engineering packet

**Next:** T007 — TTS API adapters + benchmark & audio pipeline
**Implementation:** READY, not started
**Previous:** T006 — Narrative AI provider adapters & schema verifier DONE on `main`
**Authorization:** ordinary local development/commit/push on `main` is pre-authorized; deployment/store/content publication/paid inference is not.

## Exact next commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/check_repo.py
```

Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/BACKLOG.md`, latest `docs/agent/SESSION_LOG.md`, `docs/tasks/T007_TTS_ADAPTERS.md`, and `docs/engineering/AUDIO_TTS.md` before editing.

## Objective & Scope for T007
- Implement swappable TTS provider adapter interface (`TTS-02`), provider routing by voice/language/cost with fallback (`TTS-03`), Vietnamese proper-name/Sino-Vietnamese pronunciation dictionary (`TTS-04`, `LOC-02`), quarantined human narration ingestion QC (`TTS-05`), loudness/codec normalization & transcript alignment (`TTS-06`, `TTS-07`), pre-rendered branch clip resolution (`TTS-08`), idempotent synthesis job queue (`TTS-09`), rights-scoped synthesis cache (`TTS-10`), first-audio latency benchmark (`TTS-11`), provenance metadata (`TTS-12`), and consent-gated voice cloning block (`TTS-14`, `RGT-07`) with zero paid external calls.

## Acceptance criteria
- [ ] At least 2 legally eligible local/mock TTS provider candidates benchmarked with p50/p95 first-audio latency, char counts, and estimated USD cost.
- [ ] Synthesis artifacts record SHA-256 checksum, rights grant version, char count, transcript timing, provenance metadata, and rights-scoped cache keys.
- [ ] Voice cloning without explicit consent and `voice_clone` right fails closed; idempotent job queue prevents duplicate billing.
- [ ] Relevant `TTS-*` and `LOC-02` requirement statuses updated in `docs/product/requirements.psv` and regenerated in `docs/product/FUNCTIONAL_SPEC.md`.
- [ ] Backend tests, repository check, Ruff, and Flutter `analyze`/`test` remain green; commit and push directly to `origin/main`.
