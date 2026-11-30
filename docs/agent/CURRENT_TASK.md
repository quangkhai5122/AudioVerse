# CURRENT_TASK — one next engineering packet

**Next:** T008 — Authoring CMS and content publishing gate
**Implementation:** READY, not started
**Previous:** T007 — TTS API adapters + benchmark & audio pipeline DONE on `main`
**Authorization:** ordinary local development/commit/push on `main` is pre-authorized; deployment/store/content publication/paid inference is not.

## Exact next commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/check_repo.py
```

Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/BACKLOG.md`, latest `docs/agent/SESSION_LOG.md`, `docs/tasks/T008_CREATOR_CMS.md`, and `docs/operations/CONTENT_PIPELINE.md` before editing.

## Objective & Scope for T008
- Build Content Studio / Authoring CMS backend & studio APIs covering role invitation (`CMS-01`), work/edition draft metadata (`CMS-02`), scene graph editor validation (`CMS-03`), versioned world/character bible editor (`CMS-04`), secure quarantined audio/transcript upload with quota/checksum/QC (`CMS-05`, `CMS-06`), maker-checker rights & age moderation review gate blocking creator self-approval (`CMS-07`, `CMS-12`, `SEC-15`), scheduled episode publish/unpublish (`CMS-08`, `CAT-09`), published edition rollback preserving listener runs (`CMS-09`), and authorized creator performance stats (`CMS-10`).

## Acceptance criteria
- [ ] Creator cannot approve own rights or publish without distinct staff reviewer approval and moderation clearance.
- [ ] Unpublished or scheduled-future works/editions never appear in public catalog or stream publicly.
- [ ] Publish audit trail and rollback to prior immutable edition are verified by integration tests.
- [ ] Relevant `CMS-*`, `CAT-09`, and `SEC-15` requirement statuses updated in `docs/product/requirements.psv` and regenerated in `docs/product/FUNCTIONAL_SPEC.md`.
- [ ] Backend tests, repository check, Ruff, and Flutter `analyze`/`test` remain green; commit and push directly to `origin/main`.
