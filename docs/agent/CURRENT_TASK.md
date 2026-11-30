# CURRENT_TASK — one next engineering packet

**Next:** T011 — In-app purchase, entitlement and creator royalties (**BLOCKED — owner & legal review required**)
**Implementation:** BLOCKED — do not start live payments, store integration, or commercial billing without explicit owner signoff on `D001`, `D004`, `D008` and legal review (`docs/operations/LEGAL_RIGHTS_RELEASE_GATES.md`).
**Previous:** R2 + UI Integration + Chaptered Audiobook Pause-and-Diverge AI complete (`T006`–`T010C` all DONE on `main`; latest: `T010C` Chaptered Audiobook *Ba Chàng Lính Ngự Lâm*, Anti-Spoiler Canon-Up-To-Timestamp, Pause & Diverge AI & optional Gemini API adapter)
**Authorization:** ordinary local development/commit/push on `main` is pre-authorized; deployment, payments/billing, store publication, paid external APIs, and legal terms are NOT.

## Exact next verification commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/check_repo.py
Push-Location mobile; D:\flutter\bin\flutter.bat analyze; D:\flutter\bin\flutter.bat test; Pop-Location
```

Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/OWNER_DECISIONS.md`, `docs/agent/BACKLOG.md`, `docs/operations/LEGAL_RIGHTS_RELEASE_GATES.md`, and `docs/tasks/T011_BILLING.md` before taking any R3 action.

## Required Owner / Expert Decisions to Unblock R3 (`T011`–`T013`)
- **D001 (Legal — Vietnam):** Specialist review of interactive audio fiction classification under Vietnamese online-game/service regulations.
- **D002 & D003 (Rights & Policy):** Signed partner/creator contracts and target age classification policy.
- **D004 & D008 (Billing & Entity):** Confirmed publishing entity, tax/royalty structure, and Google Play / Apple IAP subscription/entitlement model (`docs/engineering/PAYMENTS.md`).
- **Optional Safe Local Engineering Scope (if owner approves before legal signoff):** Offline sandboxed billing-adapter & receipt-verification scaffolding (mocked store verifier, zero live billing) OR deeper Flutter mobile UI integration for T006–T010 APIs (e.g., passive mode toggle, what-if fork UI, privacy opt-out toggle) + live Android Emulator regression run.
