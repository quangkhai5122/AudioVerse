# CURRENT_TASK — one next engineering packet

**Next:** T010 — Analytics, cost ledger, provider circuit breaker
**Implementation:** READY, not started
**Previous:** T009 — Story state versioning, branching editor & migrations DONE on `main`
**Authorization:** ordinary local development/commit/push on `main` is pre-authorized; deployment/store/content publication/paid inference is not.

## Exact next commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/cost_model.py
```

Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/BACKLOG.md`, latest `docs/agent/SESSION_LOG.md`, `docs/tasks/T010_TELEMETRY_COSTS.md`, and `docs/engineering/OBSERVABILITY.md` before editing.

## Objective & Scope for T010
- Implement privacy-aware event taxonomy with explicit opt-out & PII/story-text redaction (`OPS-01`, `OPS-05`, `LIB-07`, `OBSERVABILITY.md`), atomic AI token/character cost ledger with idempotent debits and per-user/global spend caps (`OPS-04`, `BIL-07`, `BIL-08`), provider latency/error dashboard & contradiction-rate telemetry (`OPS-02`, `OPS-03`), provider circuit breaker & remote generation kill switch (`OPS-07`), and overspend / error-rate alert detection (`OPS-08`).

## Acceptance criteria
- [ ] Run and actor AI costs are calculated from captured billable units (tokens + TTS characters) with atomic idempotent ledger debits (`BIL-07`, `OPS-04`).
- [ ] Per-user and global cost ceilings deny excess jobs atomically (`BIL-08`), and remote generation kill switch (`OPS-07`) / circuit breaker immediately halt failing providers.
- [ ] Analytics opt-out (`analytics_opt_out=True`) suppresses telemetry recording cleanly, and raw story text/PII is never stored in telemetry events.
- [ ] Relevant `OPS-*` and `BIL-07`/`BIL-08` requirement statuses updated in `docs/product/requirements.psv` and regenerated in `docs/product/FUNCTIONAL_SPEC.md`.
- [ ] Backend tests, repository check, Ruff, and Flutter `analyze`/`test` remain green; commit and push directly to `origin/main`.
