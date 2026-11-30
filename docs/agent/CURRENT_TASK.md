# CURRENT_TASK — one next engineering packet

**Next:** T009 — Story state versioning, branching editor & migrations
**Implementation:** READY, not started
**Previous:** T008 — Authoring CMS and content publishing gate DONE on `main`
**Authorization:** ordinary local development/commit/push on `main` is pre-authorized; deployment/store/content publication/paid inference is not.

## Exact next commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/check_repo.py
```

Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/BACKLOG.md`, latest `docs/agent/SESSION_LOG.md`, `docs/tasks/T009_CONTENT_VERSIONING.md`, `docs/engineering/DATA_MODEL.md`, and `docs/engineering/NARRATIVE_ENGINE.md` before editing.

## Objective & Scope for T009
- Introduce explicit immutable edition schema versioning (`graph_schema_version`, `event_schema_version`), deep branching graph validator (detecting dangling targets, unreachable nodes, terminal-less cycles/deadlocks, unsatisfied flag preconditions, and meaningful branch impact checks `INT-11`), passive authored default choice support (`INT-09`), explicit run migration between compatible editions, versioned non-destructive run rewind/fork (`INT-13`, `INT-17`), and separate fixed vs interactive edition metadata (`CAT-03`).

## Acceptance criteria
- [ ] Existing runs resolve their pinned old edition after a new edition is published, and deterministic replay hashes match.
- [ ] Graph validator rejects dangling targets, unreachable scenes, cycles with no escape to an ending, and unsatisfiable `requires` flags.
- [ ] Non-destructive run rewind/fork (`what-if`) produces a new run at target version without mutating prior event history (`INT-13`, `INT-17`), and passive default choices work (`INT-09`).
- [ ] Relevant `CAT-03`, `INT-09`, `INT-11`, `INT-13`, `INT-17` requirement statuses updated in `docs/product/requirements.psv` and regenerated in `docs/product/FUNCTIONAL_SPEC.md`.
- [ ] Backend tests, repository check, Ruff, and Flutter `analyze`/`test` remain green; commit and push directly to `origin/main`.
