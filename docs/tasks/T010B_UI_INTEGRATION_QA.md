# T010B — R2 UI Integration & End-to-End System QA

**Stage:** R2  |  **Status:** DONE  |  **Dependencies:** T005, T006, T007, T008, T009, T010  |  **As of:** 2026-12-01

## Objective and scope
Integrate R2 capabilities into both Flutter mobile client and localhost Web experience (`/` and `/studio`) and run end-to-end system QA across backend, live browser, and Android 15 Emulator:
- Catalog work attribution & AI voice label badges (`CAT-07`, `CAT-08`), Follow/Library toggle (`LIB-01`), and Analytics Opt-Out privacy dialog (`LIB-07`).
- Story player passive authored default progression (`INT-09`), non-destructive What-If run forks (`INT-13`, `INT-17`), edition/version lineage banner, and content safety/audio reporting (`SEC-15`).
- Interactive localhost Content Studio (`/studio`) live branching graph validator (`POST /api/v1/studio/validate-graph`) and Vietnamese TTS candidate benchmark (`GET /api/v1/tts/benchmark`).
- Full system verification: Python pytest + Ruff + repo integrity, JS syntax checks, Flutter analyze + 9 widget tests + Android debug APK build, live browser E2E against local FastAPI, and live Android 15 (API 35) Emulator E2E with SQLite persistence verification.

## Before work
Read `AGENTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, and `docs/agent/OWNER_DECISIONS.md`. Keep R3/R4 (`T011`–`T014`) strictly blocked pending legal/payment signoff.

## First exact action
```powershell
Push-Location mobile; D:\flutter\bin\flutter.bat analyze; D:\flutter\bin\flutter.bat test -r expanded; Pop-Location
```

## Definition of done / acceptance
- Flutter `analyze` (0 issues), `flutter test` (9/9 widget tests pass), and `flutter build apk --debug` succeed.
- Web `/` and `/studio` pass live browser E2E verification against running FastAPI backend (`127.0.0.1:8765`).
- Android 15 Emulator (`audioverse_api35`) passes live end-to-end QA against `http://10.0.2.2:8765` with verified SQLite state across `runs`, `events`, `user_library`, `user_privacy_preferences`, and `content_reports`.
- Temporary QA server/emulator/DB cleaned up; handoff docs and `SHA256SUMS.txt` refreshed; committed and pushed to `origin/main`.

## Evidence checklist
- [x] Flutter & Web R2 UI code checked in (`mobile/lib/models/story_models.dart`, `mobile/lib/services/api_client.dart`, `mobile/lib/screens/catalog_screen.dart`, `mobile/lib/screens/story_screen.dart`, `mobile/test/app_smoke_test.dart`, `web/index.html`, `web/app.js`, `web/style.css`, `web/studio.html`, `web/studio.js`, `backend/audioverse/main.py`).
- [x] Backend tests (`46 passed`), Ruff (`All checks passed!`), repo check (`11 scenes, 182 requirements`), JS checks (`node --check web/app.js web/studio.js`), Flutter analyze (`0 issues`), Flutter test (`9/9 passed`), and Android debug APK build (`app-debug.apk`) green.
- [x] Live Web E2E browser verification completed on `http://127.0.0.1:8765/` and `/studio` (14/14 steps pass, 0 console errors).
- [x] Live Android 15 Emulator (`audioverse_api35`) E2E verification completed against `http://10.0.2.2:8765` (cross-platform library follow sync, continue-listening resume, signed offline lease creation + validation + delivery `200 OK`, passive-next `s3 -> s5`, non-destructive What-If fork, content report submission, and analytics opt-out suppression verified in SQLite).
- [x] `PROJECT_STATE.md`, `CURRENT_TASK.md`, `BACKLOG.md`, `OWNER_DECISIONS.md`, `SESSION_LOG.md`, `TEST_STRATEGY.md`, `CHANGELOG.md`, and `SHA256SUMS.txt` updated.
