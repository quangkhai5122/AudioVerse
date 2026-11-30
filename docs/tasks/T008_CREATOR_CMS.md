# T008 — Creator Cms

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T002,T003  |  **As of:** 2026-12-01

## Objective and scope
Create web content studio for work, edition, script, graph, audio upload quarantine, rights reviewer, publish/unpublish with moderation.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, this task and the linked architecture/spec. Check git status and run baseline unit tests. Stop if a rights/legal/payment action lacks explicit authorization.

## First exact action
```
read docs/operations/CONTENT_PIPELINE.md
```

## Implementation rules
Preserve existing API contracts, event logs and content rights. Add both normal and negative tests, handle network failure/retry/idempotency, and do not silently activate paid external calls. For any infrastructure change record deployment architecture, secrets, monitoring and rollback impact. For model work, preserve prompt/model/dataset licensing and benchmarks.

## Definition of done / acceptance
Creator cannot approve own rights; unpublished content never streams publicly; publish audit and rollback are tested.

## Evidence checklist
- [x] Code or research artifact checked into documented path (`backend/audioverse/cms.py`, `backend/audioverse/migrations.py`, `backend/audioverse/main.py`, `web/studio.html`, `backend/tests/test_cms.py`).
- [x] Relevant requirement IDs (`CMS-01`–`CMS-10`, `CMS-12`, `CAT-09`, `SEC-15`) in `FUNCTIONAL_SPEC.md` updated from source table (`docs/product/requirements.psv`).
- [x] Exact tests run and results copied into `SESSION_LOG.md` (`43 passed` in `pytest`, `0` Ruff issues).
- [x] Negative cases, edge conditions and security/rights checks covered (creator & staff self-approval blocked `CMS_SELF_APPROVAL_FORBIDDEN`, malware PE header blocked, unreachable scene graph rejected, YouTube scrape URL rejected, unpublished & future-scheduled editions excluded from public catalog, cross-creator dashboard denied, append-only `cms_publish_audit` DB immutability trigger verified).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md` and owner decision/ADR updated.
- [x] Clear next task (`T009 — Story state versioning, branching editor & migrations`) and a reproducible first command recorded.

## Known risks and out-of-scope
Public production access is blocked until rights, privacy, financial and any game/service licensing obligations are reviewed. Current proof-of-concept must not be mistaken for a cleared commercial product.
