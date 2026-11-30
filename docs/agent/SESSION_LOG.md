# SESSION_LOG — append-only human/agent work journal

## 2026-11-17 — Starter repository assembly
- **Scope:** Architecture, local proof-of-concept, demo content, rights gate, agent docs, Flutter source starter.
- **Changes:** FastAPI engine/storage/API; original Vietnamese story with 11 scenes and MP3s; browser demo, Flutter lib source; long-term PRD/specs/tasks.
- **Verification:** 17 Python tests passed with `PYTHONPATH=backend python -m pytest -q`; compile and HTTP smoke planned as final packaging gates. Flutter not installed, so cannot claim app compiled.
- **Key decisions:** hybrid authored branching, no remote AI by default, no unauthorized audio, no live billing/auth, legal launch gates.
- **Blockers:** Vietnam interactive-story game classification; rights contracts for external narrators; production authentication/security; native mobile build.
- **Next:** T001, see `CURRENT_TASK.md`.

---

## Template: YYYY-MM-DD HH:MM +07 — Task Txxx
- Branch/commit:
- Starting git status & baseline:
- Objective and exact files changed:
- Decisions / ADR reference:
- Tests RUN (commands + counts):
- Tests NOT RUN and why:
- Risks / unresolved questions:
- Task state and next exact action:

## 2026-11-17 (+07) — T000 Repository Onboarding & Audit
- **Baseline:** unborn main, no commits or tracked files; 117 original starter files (116 SHA256 entries plus manifest), all checksums matched before edits. Origin verified as public https://github.com/quangkhai5122/AudioVerse.git, empty refs, authenticated owner quangkhai5122 with push/admin access. Work isolated on codex/t000-onboarding-audit; no history reset, merge or force-push.
- **Objective:** take over and audit only; synchronize durable project memory and owner-authorized routine commit/push workflow. T001 explicitly not implemented.
- **Files:** AGENTS, CONTRIBUTING, bootstrap prompt, state/current/backlog/decisions/handoff/log, new ONBOARDING_AUDIT_20261117 and T000 packet, T001 packet, README/start/index/test strategy/release audit/changelog; .gitignore for egg-info; .gitattributes for LF text/binary MP3; three script E701 fixes and seven import-order fixes; refreshed checksum manifest. Story/audio/rights/API/product behavior unchanged.
- **Decisions:** owner standing routine commit/push authorization dated 2026-11-17 replaces per-action permission; no deployment/content/payment/paid-AI/legal approval follows from it. Existing ADRs retained; no architecture migration. DONE is scoped demo evidence, not production acceptance.
- **Initial failures:** python -m pytest and python scripts/check_repo.py could not launch Store alias; py -3.14 points at missing C:\Python314\python.exe; D:\miniconda3\python.exe -m pytest lacked fastapi. Local pip without network failed; approved network install into ignored .venv succeeded. Ruff CI gate initially 8 E701, then full config 7 I001; fixed formatting/imports only.
- **Tests RUN:** .\.venv\Scripts\python.exe -m pytest => 17 passed, 1 Starlette/httpx warning (before/after edits); .\.venv\Scripts\python.exe scripts/check_repo.py => Integrity PASS: 11 scenes, 182 requirements, assets/docs; .\.venv\Scripts\python.exe -m compileall -q backend scripts => exit 0; .\.venv\Scripts\python.exe -m ruff check backend scripts (and CI --select E4,E7,E9,F) => All checks passed; node --check web/app.js => exit 0; .\.venv\Scripts\python.exe -m pip check => no broken requirements.
- **Extra verification:** build_requirements.py regenerated identical functional spec after CRLF/LF normalization (strict byte check first failed on Windows newline conversion; original LF restored). Temporary Python stdin HTTP smoke launched Uvicorn only on 127.0.0.1 with a temp SQLite DB: health, six pages/API routes, all 11 MP3s, Range 206/16 bytes, POST run 201, four choices -> s8 and four events all passed; server stopped/temp data removed. Secret-signature/file inventory review found no common private-key/token pattern; this is not a complete security audit.
- **NOT RUN:** Flutter doctor/pub get/analyze/test/build/device, Android/iOS emulator, real browser/audio listening, production security/load/backup/payment/legal/provider checks. Flutter/Dart/adb unavailable in PATH; no SDK found in checked common locations. Local Python is 3.13.9; CI targets 3.11, which is separate evidence.
- **Findings:** spoofable shared demo actor, public media, host override, incomplete rights review, app-convention-only append events, unversioned story editions, mobile committed-choice/audio-failure recovery and web error overwriting; exact static-vs-runtime boundaries/owners recorded in audit/backlog.
- **State/next:** T000 audit DONE. R0 local prototype, R1 not accepted; T001 PLANNED with toolchain execution BLOCKED. Next root command: .\.venv\Scripts\python.exe -m pytest, then Get-Command flutter,dart,adb -ErrorAction SilentlyContinue; resolve SDKs and follow T001 acceptance. Do not infer any native validation or commercial gate approval.
- **Git delivery:** initial commit/push follows final review/checks under standing authorization; a subsequent dated entry will record observed hashes/outcome. No success is claimed in advance.
- **Final local checks:** 17 passed/1 warning again; repo, compile, full Ruff, JS syntax and pip check pass. Imported create_zip into temporary Python stdin check: starter 119 files/docs 71 files, both ZIP integrity checks pass; archives created under ignored .venv and removed. Candidate initial tree: 120 files; .venv/egg-info/cache/DB absent. Initial diff check found only whitespace in the untouched log template; removed trailing template blanks.

## 2026-11-17 (+07) — T000 Git delivery and handoff
- **Observed:** root commit `94fda967aedb61d7c5e624b58242b9eaf32f651c` (`chore(repo): T000 initialize audited AudioVerse baseline`), 120 files. `git push --set-upstream origin codex/t000-onboarding-audit` succeeded, exit 0; `git ls-remote origin refs/heads/codex/t000-onboarding-audit` returned the exact same hash. Working tree was clean and tracking origin after the push.
- **Repository:** GitHub automatically selected the first pushed branch as default (`codex/t000-onboarding-audit`) because the repository was empty; no main ref, force-push, merge, branch deletion or default-branch API mutation was performed. Keep this verified baseline when planning future branches.
- **Remote CI:** GitHub Actions runs query after initial push returned total_count=0. This is not a remote pass. Local Windows/Python checks remain the verified evidence; do not claim Ubuntu/Python 3.11 verification without a completed run.
- **Handoff change:** this entry plus PROJECT_STATE/audit delivery notes and refreshed SHA256 manifest are a documentation-only follow-up commit. Recheck repository integrity/diff/checksums before committing and push normally; no new product work or T001 implementation.
- **Next:** T001 as recorded in CURRENT_TASK; toolchain prerequisite remains unresolved. All production gates remain closed.

## 2026-11-17 (+07) — T000 remote CI verification
- **Git observed:** documentation handoff `23aac925aceb418aedb7e9e5b9834b20940fd6b1` pushed normally; remote branch hash matched and working tree was clean. Final 119 SHA256 entries matched.
- **New evidence:** GitHub Actions runs [44065446574](https://github.com/quangkhai5122/AudioVerse/actions/runs/44065446574) at initial `94fda96` and [44065663346](https://github.com/quangkhai5122/AudioVerse/actions/runs/44065663346) at handoff `23aac92` both completed/success. Inspected backend job 133978570819: setup Python 3.11, install deps, compile, repository integrity, tests and critical Ruff all success. Earlier total_count=0 was an initial snapshot; remote CI is now verified.
- **Final change:** record CI links/evidence in state/audit/log and refresh manifest; documentation only. Appropriate check: repository integrity, diff and checksum verification. No repeat backend/Flutter work is implied by these documentation updates.
- **Next:** T001 toolchain/bootstrap/device validation, unchanged. Audit DONE, R1/mobile PARTIAL with tooling prerequisite, commercial release BLOCKED.

## 2026-11-18 03:20 +07 — T000 Takeover Re-Audit & Cross-Session Verification
- **Branch/commit baseline:** `codex/t000-onboarding-audit` at `5b535f81af6a1e17b3d76d48c044fc58dab744a1`, tracking `origin/codex/t000-onboarding-audit` (`https://github.com/quangkhai5122/AudioVerse.git`); clean working tree (`git status --porcelain -uall` empty), all 119 `SHA256SUMS.txt` entries matched before edits.
- **Objective and exact files changed:** Execute full first-hand takeover audit across all required product/engineering/operations/agent docs, 8 ADRs, 17 task packets (T000–T016) and all Python/Dart/JS/content/media/CI files. Synchronize minor metadata drift between `docs/agent/BACKLOG.md` and task packets (`docs/tasks/T003_AUTH_POSTGRES.md`, `docs/tasks/T015_VOICE_FINETUNE.md`, `docs/tasks/T016_CREATOR_MARKETPLACE.md`); document cross-session sandboxed Windows pytest `%TEMP%`/`.pytest_cache` ACL boundary (`WinError 5`) and the exact reliable command in `README.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/ONBOARDING_AUDIT_20261117.md`, and `docs/agent/SESSION_LOG.md`; refresh `SHA256SUMS.txt`. No T001 implementation or runtime code change.
- **Decisions / ADR reference:** Retain ADR-001 through ADR-008 and owner standing routine commit/push protocol (`docs/agent/OWNER_DECISIONS.md`). Keep `pyproject.toml` pytest options unchanged so Ubuntu CI (which runs without `.venv`) stays intact; pass `-p no:cacheprovider --basetemp=".venv\pytest_tmp"` on local sandboxed Windows sessions.
- **Tests RUN:**
  - `python -m pytest` (global `D:\miniconda3\python.exe` 3.13.9) => exit 4 (`ModuleNotFoundError: No module named 'fastapi'`).
  - `python scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs` (exit 0).
  - `.\.venv\Scripts\python.exe -m pytest -v` (without `--basetemp`) => 10 passed, 3 warnings, 7 errors (`PermissionError: [WinError 5] Access is denied` on `C:\Users\Quang Khai Le\AppData\Local\Temp\pytest-of-Quang Khai Le` and `.pytest_cache\v\cache` across sandboxed sessions).
  - `.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **17 passed, 1 warning in 0.57s** (exit 0).
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => **Integrity PASS: 11 scenes, 182 requirements, assets and agent docs** (exit 0).
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!` (exit 0).
  - `node --check web/app.js` => exit 0.
  - `.\.venv\Scripts\python.exe -m pip check` => `No broken requirements found.` (exit 0).
  - Live `TestClient` smoke with isolated DB in `.venv\smoke_tmp`: `/healthz`, `/`, `/web/app.js`, `/web/style.css`, `/robots.txt`, `/api/v1/catalog` all 200; all 11 MP3s (`s0.mp3`–`s10.mp3`) 200; `Range: bytes=0-15` on `s0.mp3` returned 206 (16 bytes).
- **Tests NOT RUN and why:** Flutter (`flutter doctor`, `pub get`, `analyze`, `test`, `build apk`), Android emulator/adb, iOS/Xcode, and interactive browser audio listening. Verified that `flutter`, `dart`, `adb`, `ffmpeg`, `espeak` remain absent from PATH and common Windows install paths (`C:\src\flutter`, `C:\flutter`, `D:\flutter`, `%LOCALAPPDATA%\Android\Sdk`, etc.).
- **Risks / unresolved questions:** Same technical/security/legal boundaries as A01–A11 in `ONBOARDING_AUDIT_20261117.md`; T001 execution remains blocked on local Flutter + Android SDK installation.
- **Task state and next exact action:** T000 DONE; T001 PLANNED / local execution BLOCKED on toolchain. Next first command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue` followed by `Get-Command flutter,dart,adb -ErrorAction SilentlyContinue`.

## 2026-11-18 05:15 +07 — T001 Flutter Bootstrap & Android Emulator E2E Validation
- **Branch/commit baseline:** Branched `codex/t001-flutter-bootstrap` from `codex/t000-onboarding-audit` (`7de3e6791623db5c3deca7a13925b2dbdef80773`).
- **Toolchain installed & recorded:**
  - Flutter `3.50.0` (channel `stable`, framework `ab2912035e`, engine `371f77202a`, Dart `3.14.0`, DevTools `2.61.0`) installed at `D:\flutter`.
  - Android SDK installed at `D:\Android\Sdk`: Android CLI / `sdkmanager` `1.1.16919734`, `platform-tools` (`adb` `1.0.41` / `37.0.1-15733141`), `platforms;android-36` & `platforms;android-35`, `build-tools;36.0.0` & `35.0.0`, `ndk;28.2.13676358`, `cmake;3.22.1`, `emulator` `37.2.13.0`, and `system-images;android-35;default;x86_64` (Android 15, API 35). Created AVD `audioverse_api35` (`pixel_6`, `disk.dataPartition.size = 2048M`, `WHPX 10.0.19045` usable). Persisted `ANDROID_HOME`, `ANDROID_SDK_ROOT`, `ANDROID_AVD_HOME` and SDK/Flutter paths in User environment.
- **Objective and exact files changed:**
  - Generated native `mobile/android/`, `mobile/ios/`, `mobile/.gitignore`, `mobile/.metadata`, `mobile/pubspec.lock` via `flutter create --platforms=android,ios --project-name audioverse .` while preserving existing `mobile/lib` and `mobile/pubspec.yaml`.
  - Added debug-only loopback cleartext config `mobile/android/app/src/debug/res/xml/network_security_config.xml` (`10.0.2.2`, `127.0.0.1`, `localhost`, with `base-config cleartextTrafficPermitted="false"`) referenced only in `mobile/android/app/src/debug/AndroidManifest.xml`; release manifests (`mobile/android/app/src/main/AndroidManifest.xml`, `mobile/ios/Runner/Info.plist`) remain clean.
  - Set `kotlin.incremental=false` in `mobile/android/gradle.properties` to resolve Kotlin `.tab` incremental cache close failure on Windows / Java `22.0.2+9-70` when compiling `audio_session`.
  - Created `mobile/lib/services/scene_audio_controller.dart` (`SceneAudioController`, `JustAudioSceneController`) and updated `mobile/lib/services/api_client.dart` (`ApiException`, `getRun`, 10s request timeout), `mobile/lib/main.dart` (optional `api`/`audioControllerBuilder` injection + `SemanticsBinding.instance.ensureSemantics()`), `mobile/lib/screens/catalog_screen.dart` (fixed `setState` callback returning `Future` bug on `"Thử lại"`), `mobile/lib/screens/story_screen.dart` (commit `_run` before audio load so audio errors never leave stale version, `"Thử tải lại âm thanh"` recovery button, retain pending `idempotency_key` on transport/timeout errors, and auto-refresh via `getRun` on HTTP `409`), and `mobile/test/app_smoke_test.dart` (6 deterministic widget tests).
  - Updated `PLY-02` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md` (`SOURCE -> DEMO`). Updated `scripts/package_release.py` and `.gitattributes` to exclude untracked Gradle/Kotlin/IDE artifacts and mark `.png` binary. Updated `mobile/README.md`, `CHANGELOG.md`, `docs/tasks/T001_FLUTTER_BOOTSTRAP.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Follows ADR-003 (Flutter Android-first testing) and ADR-006 (no public demo exposure; debug-only loopback HTTP). Deferred background playback (`audio_service`), lockscreen controls, persistent cross-restart state/position storage, and offline downloads to `T005`.
- **Tests RUN:**
  - `D:\flutter\bin\flutter.bat doctor -v` => Flutter `3.50.0`, Windows 10 22H2, Android toolchain `36.0.0` (`all licenses accepted`), Chrome, Network resources all `[√]`.
  - `D:\flutter\bin\flutter.bat analyze` (in `mobile/`) => `No issues found!`.
  - `D:\flutter\bin\flutter.bat test -r expanded` (in `mobile/`) => **6 passed** (`All tests passed!`).
  - `D:\flutter\bin\flutter.bat build apk --debug` (in `mobile/`) => `√ Built build\app\outputs\flutter-apk\app-debug.apk`.
  - Headless Android 15 (API 35) Emulator (`emulator-5554`, `audioverse_api35`) E2E run against local FastAPI (`127.0.0.1:8765` / `http://10.0.2.2:8765`):
    - Verified foreground offline error state (`Không kết nối được backend local.`) before backend start.
    - Started backend, tapped `"Thử lại"`, verified catalog load (`Bên Kia Cánh Cửa`).
    - Tapped `"Bắt đầu trải nghiệm"`, verified `s0` (`Tín hiệu lúc nửa đêm`) and `GET /api/v1/audio/s0.mp3` (`200 OK`).
    - Traversed `s0 -> s1 (follow-tracks) -> s3 (take-key, verified memory note "◆ An cảm thấy chiếc chìa khóa B trong túi áo.") -> s4 (open-cellar) -> s8 (archive-evidence, verified ending "Kết thúc: Hồ sơ còn lại" & "Bạn đã đến một kết cục.")`, with `s1.mp3`, `s3.mp3`, `s4.mp3`, `s8.mp3` all returning `200 OK` and SQLite recording `scene_id='s8'`, `version=4`, and 4 ordered events.
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **17 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
- **Tests NOT RUN and why:** Native iOS build (`flutter build ios`) and iOS Simulator validation require macOS + Xcode hardware environment and remain explicitly unrun on Windows.
- **Risks / unresolved questions:** Persistent cross-restart run/key/position storage and background audio interruptions remain deferred to `T005`; demo API still uses spoofable `X-Demo-Actor` (`T003`) and demo-only rights JSON (`T002`).
- **Task state and next exact action:** `T001` DONE (Android-first; iOS requires macOS). Next task: **T002 — Content rights schema, contract and evidence review design** (`READY`). First command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue` followed by `.\.venv\Scripts\python.exe scripts/check_repo.py`.

## 2026-11-18 07:49 +07 — T001 Owner Approval, Merge to `main`, and Direct-`main` Git Policy
- **Branch/commit baseline:** Created `main` at `codex/t001-flutter-bootstrap` (`a580005566fe45fc7534b08049bee58a8422941f`, fast-forward descendant of `codex/t000-onboarding-audit` `7de3e67`).
- **Objective and exact files changed:** Record owner acceptance of `T001` (including live Web preview on `http://127.0.0.1:8766/` and `http://127.0.0.1:8765/`), merge/advance `main` to `T001` HEAD, and persist owner's updated Git workflow policy (work directly on `main` and commit/push to `origin/main` when tests pass, instead of creating a new branch per milestone `T001`, `T002`, etc.) across `AGENTS.md`, `CONTRIBUTING.md`, `scripts/agent_bootstrap_prompt.txt`, `docs/agent/OWNER_DECISIONS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/SESSION_LOG.md`, and `SHA256SUMS.txt`.
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **17 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test` (in `mobile/`) => `No issues found!`, **6 passed**.
  - `SHA256SUMS.txt` verification => 189 entries, 0 mismatches.
- **Task state and next exact action:** Active branch is now `main` tracking `origin/main`. Next task: **T002 — Content rights schema, contract and evidence review design** (`READY`, directly on `main`).

## 2026-11-18 08:03 +07 — T002 Content Rights Schema, Maker-Checker Workflow & Fail-Closed Evaluator
- **Branch/commit baseline:** `main` at `54bd11eb7ad896a765fec0c2b6232d63a9481602` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Created `backend/audioverse/rights.py` implementing canonical `RightsGrant`, `ContractEvidence`, `ChainOfTitle`, `ReviewAuditEntry`, `AssetLicense`, `RightsManifest`, `RightsDecision`, `RightsViolationError`, 60/30/7-day `renewal_warning_level`, maker-checker workflow transitions (`submit_evidence`, `begin_review`, `approve_grant`, `trigger_takedown`, `trigger_dispute_hold`), prohibited scrape URL guard (`check_prohibited_source_url`), and SHA-256 asset digest verifier (`verify_asset_digest`).
  - Updated `backend/audioverse/content.py` (`validate_rights_manifest`, `assert_permission`) to delegate to `audioverse.rights` while keeping full backward compatibility with dict-based test fixtures.
  - Enriched `content/licenses/demo_license.json` with canonical `grant` (`RightsGrant`) and `assets` (`s0`..`s10` `AssetLicense` entries with verified SHA-256 hashes of `media/demo/s0.mp3`..`s10.mp3`).
  - Updated `backend/audioverse/main.py` to validate manifest + asset SHA-256s at startup, expose `edition_id`, `attribution`, `voice_label`, and `rights_grant_id`/`version` on `/api/v1/catalog` and `/api/v1/works/{story_id}`, add `GET /api/v1/works/{story_id}/rights`, and enforce fail-closed `derivative` / per-scene `stream` rights returning HTTP `403` with machine error codes.
  - Added 8 comprehensive unit & API integration tests in `backend/tests/test_rights.py` and updated `scripts/check_repo.py`.
  - Updated `RGT-02`..`RGT-14` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T002_RIGHTS_PROVENANCE.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-001 and ADR-007. Creator self-approval and public streaming/RSS URLs fail closed (`RIGHTS_SELF_APPROVAL_FORBIDDEN`, `RIGHTS_UNAUTHORIZED_SOURCE_URL`). `verified_for_demo=True` remains strictly separated from `production_approval=True`.
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **25 passed, 1 warning in 0.73s**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test` (in `mobile/`) => `No issues found!`, **6 passed**.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Risks / unresolved questions:** Relational DB storage of rights grants and authenticated reviewer identity tokens depend on `T003` (Auth & Postgres) and `T008` (Creator CMS).
- **Task state and next exact action:** `T002` DONE on `main`. Next task: **T003 — Postgres, migrations, user auth and tenant isolation design** (`READY`). First command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue` followed by `.\.venv\Scripts\python.exe scripts/check_repo.py`.

## 2026-11-18 08:16 +07 — T003 Auth, RBAC, Migrations, Edition Pinning & Replay Recovery
- **Branch/commit baseline:** `main` at `bd4146fadf11f0ea4941858ff0c2e0e639c6f0f1` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Created `backend/audioverse/migrations.py` with versioned migration runner (`schema_migrations`), `editions`, `story_snapshots`, `users`, `device_sessions`, `guest_migrations`, `security_audit_log`, SQLite `BEFORE UPDATE/DELETE` immutability triggers on `events` and `security_audit_log`, and PostgreSQL target DDL with Row-Level Security (`RLS`) policies (`postgres_target_ddl`).
  - Created `backend/audioverse/auth.py` with scrypt password hashing, HMAC-SHA256 Bearer token signing/verification, device session rotation/revocation, idempotent guest-to-account migration, personal data export, account deletion/anonymization, RBAC enforcement, and hash-chained `security_audit_log`.
  - Updated `backend/audioverse/storage.py` to apply migrations on `init_db`, pin `edition_id` (`editions`) and `state_checksum` on `runs`, chain `events` with `event_hash`, record `story_snapshots`, and implement `restore_run_from_events` (`INT-08`, `INT-18`).
  - Updated `backend/audioverse/settings.py` and `backend/audioverse/main.py` with `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, `/api/v1/me/devices`, `/api/v1/me/migrate-guest`, `/api/v1/me/export`, `DELETE /api/v1/me`, `/api/v1/admin/security-audit`, and `POST /api/v1/runs/{run_id}/restore`.
  - Added 5 comprehensive integration tests in `backend/tests/test_auth_postgres.py`.
  - Updated `ACC-01`..`ACC-07`, `ACC-10`, `INT-08`, `INT-18`, `SEC-01`, `SEC-02`, `SEC-07`, `SEC-12`, `SEC-14` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T003_AUTH_POSTGRES.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-002 (event sourcing + deterministic replay), ADR-004 (modular FastAPI + relational migration path), and ADR-006 (explicit separation of demo header mode vs. authenticated mode).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **30 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test` (in `mobile/`) => `No issues found!`, **6 passed**.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Risks / unresolved questions:** Media streaming (`/api/v1/audio/{scene_id}.mp3`) still uses unauthenticated sample routes until `T004` adds short-lived signed playback URLs.
- **Task state and next exact action:** `T003` DONE on `main`. Next task: **T004 — Authenticated media streaming and signed delivery** (`READY`). First command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue` followed by `.\.venv\Scripts\python.exe scripts/check_repo.py`.

## 2026-11-18 08:25 +07 — T004 Authenticated Media Streaming & Signed Delivery
- **Branch/commit baseline:** `main` at `2bed004658fb1aaa697b45a7069c65aaf4b1c110` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `backend/audioverse/migrations.py` with Migration `003_private_media_registry_entitlements_and_delivery_logs` (`media_objects`, `user_entitlements`, `media_delivery_logs`).
  - Created `backend/audioverse/media.py` implementing private audio registry sync (`sync_media_registry`), entitlement management (`grant_entitlement`, `revoke_entitlement`), short-lived HMAC-SHA256 signed media token minting (`mint_media_token`, `authorize_playback`), delivery revalidation & byte-range slicing (`deliver_signed_media`), cache epoch invalidation (`invalidate_media_cache`), and redacted delivery logging (`log_media_delivery`).
  - Updated `backend/audioverse/settings.py` (`allow_public_sample_audio`, `require_entitlement`) and `backend/audioverse/main.py` (`POST /api/v1/playback/authorize`, `GET /api/v1/media/{asset_id}`, `POST /api/v1/admin/media/{asset_id}/invalidate`).
  - Added 3 comprehensive integration tests in `backend/tests/test_secure_media.py`.
  - Updated `PLY-10`, `PLY-15`, and `SEC-09` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T004_SECURE_MEDIA.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements `ARCHITECTURE.md` invariants #1 and #7 (opaque asset IDs, rights revalidated at publish/authorize/delivery) and `SECURITY_PRIVACY.md` Gate #5 (URL expiry, rights revocation, entitlement revocation, and session logout honored at delivery/renewal).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **33 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test` (in `mobile/`) => `No issues found!`, **6 passed**.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Risks / unresolved questions:** Mobile player lifecycle, persistent progress resume, speed/sleep controls, and license-scoped offline download manager are next in `T005`.
- **Task state and next exact action:** `T004` DONE on `main`. Next task: **T005 — Player lifecycle, offline/resume/background plan** (`READY`). First command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue`.

## 2026-11-18 08:45 +07 — T005 Player Lifecycle, Progress Resume, Speed/Sleep/Seek Controls & Offline Leases
- **Branch/commit baseline:** `main` at `cfd6af5728486a04234b150b7dd5845a6bd273fe` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `backend/audioverse/migrations.py` with Migration `004_playback_progress_library_and_offline_leases` (`position_ms` and `playback_speed` columns on `runs`, `user_library` follow table, and `offline_leases` table).
  - Updated `backend/audioverse/storage.py` (`update_playback_progress`, `list_continue_listening`, `set_library_follow`, `get_library_items`, and reset of `position_ms=0` on scene transition while preserving `playback_speed`).
  - Updated `backend/audioverse/media.py` (`create_offline_lease` enforcing `offline` rights, entitlement, and storage quota `OFFLINE_STORAGE_QUOTA_EXCEEDED`, returning signed download URL + transcript + attribution + `lease_expires_at`; `validate_offline_lease` verifying lease expiry, revocation, `cache_epoch`, `rights_grant_version`, and live `offline` rights).
  - Updated `backend/audioverse/main.py` with `POST /api/v1/runs/{run_id}/progress`, `POST /api/v1/me/library/{work_id}`, `GET /api/v1/me/library`, `GET /api/v1/me/continue-listening`, `POST /api/v1/downloads/leases`, and `GET /api/v1/downloads/leases/{lease_id}/validate`.
  - Created `backend/tests/test_player_lifecycle.py` (2 integration tests covering library follow toggles, playback progress write-back, continue-listening resume, offline lease quota enforcement, and lease expiry/entitlement revocation).
  - Fixed `web/app.js` audit finding `A08` (`render(current, true)` preserves status messages on transport failure, retains pending `idempotency_key`, and auto-refreshes run state on HTTP `409`).
  - Updated `mobile/lib/models/story_models.dart`, `mobile/lib/services/scene_audio_controller.dart`, `mobile/lib/services/api_client.dart`, `mobile/lib/screens/story_screen.dart` (`WidgetsBindingObserver` background pause write-back, automatic run/position/speed resume via `continueListening()`, `-10s`/`+10s` seek clamped to duration, `0.8x`–`2.0x` playback speed selector, sleep timer, audio focus interruption pause/resume, offline lease download & expiry validation), and `mobile/test/app_smoke_test.dart` (7 deterministic widget tests).
  - Updated `CAT-07`, `CAT-08`, `LIB-01`, `LIB-02`, `PLY-05`, `PLY-06`, `PLY-07`, `PLY-08`, `PLY-11`, `PLY-13`, `PLY-14`, `PLY-18`, and `INT-12` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T005_PLAYER_LIFECYCLE.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-002 (server-canonical progress & run state), ADR-003 (Flutter Android-first testing), and `MEDIA_DELIVERY.md` (offline leases revalidated against expiry, `cache_epoch`, entitlement, and live `offline` rights).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **35 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `node --check web/app.js` => exit 0.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test -r expanded` (in `mobile/`) => `No issues found!`, **7 passed** (`All tests passed!`).
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Risks / unresolved questions:** R1 foundation (`T001`–`T005`) is now complete on Android/backend/web; R2 narrative AI adapters and strict schema verification are next in `T006`.
- **Task state and next exact action:** `T005` DONE on `main`. Next task: **T006 — Narrative AI provider adapters & schema verifier** (`READY`). First command: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue`.

## 2026-12-01 00:56 +07 — T006 Narrative AI Provider Adapters, Schema/World Verifier & Safety Gates
- **Branch/commit baseline:** `main` at `181b5e6dd6f672d38e7eb3887a0adff56942a4d5` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Created `backend/audioverse/narrative_ai.py` implementing swappable `NarrativeLLMAdapter` protocol (`DeterministicMockAdapter`, `DisabledExternalLLMAdapter`), strict Pydantic `ScenePlan` and `WriterDraftOutput` schemas (`extra="forbid"`), `WorldValidator` rules for canonical character/flag/world consistency and Vietnamese style guide (`NAR-02`–`NAR-06`), event-grounded episodic memory retrieval (`NAR-07`), prompt digest & usage logging (`NAR-08`), per-request and cumulative run token/USD budget caps (`NAR-09`), English/Vietnamese prompt-injection detection & `<untrusted_data>` wrapping (`NAR-10`, `SEC-05`), safety moderation & age-tag screening (`NAR-11`), and bounded retry failover with safe authored fallback (`NAR-12`).
  - Updated `backend/audioverse/migrations.py` with Migration `005_narrative_drafts_and_generation_audit` (`narrative_drafts`), `backend/audioverse/ai.py` (re-exporting T006 symbols while keeping legacy `DemoNarrativeProvider`/`DisabledRemoteProvider` intact), `backend/audioverse/settings.py` (`ai_enabled=False` default, `ai_max_cost_usd_per_run`, `ai_max_retries`), and `backend/audioverse/main.py` (`POST /api/v1/runs/{run_id}/narrative-draft`, `GET /api/v1/runs/{run_id}/narrative-drafts`).
  - Added offline adversarial eval fixture `backend/tests/fixtures/narrative_eval_cases.json` and 4 test suites in `backend/tests/test_narrative_ai.py`.
  - Updated `NAR-02`–`NAR-12` and `SEC-05` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T006_NARRATIVE_ADAPTERS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-002 (AI drafts strictly non-canonical), ADR-005 (API-first adapter boundary, external calls disabled by default), and ADR-008 (bounded tokens, retries, and run cost caps).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **39 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
- **Tests NOT RUN and why:** External paid LLM API calls intentionally disabled (zero paid inference in CI/demo); iOS native build requires macOS/Xcode.
- **Task state and next exact action:** `T006` DONE on `main`. Next task: **T007 — TTS API adapters + benchmark & audio pipeline** (`READY`).

## 2026-12-01 01:02 +07 — T007 TTS Provider Adapters, Vietnamese Pronunciation Dictionary, QC Pipeline & Benchmark
- **Branch/commit baseline:** `main` at `d868d5d5617e189498e52e782232acdd5b919048` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Created `backend/audioverse/tts.py` implementing swappable `TTSProviderCandidate` adapters (`FptAiSimulatedAdapter`, `GoogleChirpSimulatedAdapter`, `DisabledCloudTTSAdapter`), Vietnamese proper-name/acronym/unit pronunciation dictionary (`apply_pronunciation_dictionary`, `TTS-04`, `LOC-02`), audio header/silence/clipping QC & normalization metadata (`normalize_and_qc_audio`, `TTS-05`, `TTS-06`), sentence-aligned transcript timestamps (`align_transcript_segments`, `TTS-07`), pre-rendered branch clip resolution (`resolve_prerendered_clip`, `TTS-08`), cost-based provider routing with bounded retries & failover (`TTS-02`, `TTS-03`), idempotent synthesis jobs (`TTS-09`), rights- & actor-scoped synthesis cache with revocation (`TTS-10`), quarantined human narration ingestion (`ingest_human_narration_quarantine`), fail-closed voice cloning consent gate (`validate_voice_clone_sample`, `TTS-14`, `RGT-07`), and multi-candidate benchmark (`benchmark_tts_candidates`, `TTS-11`).
  - Updated `backend/audioverse/migrations.py` with Migration `006_tts_jobs_cache_and_quarantine` (`tts_jobs`, `tts_cache`, `quarantined_audio_uploads`), `backend/audioverse/main.py` (`POST /api/v1/tts/synthesize`, `GET /api/v1/tts/prerendered/{scene_id}`, `GET /api/v1/tts/benchmark`, `POST /api/v1/tts/voice-clone/validate`), and added `scripts/benchmark_tts.py` and `backend/tests/test_tts_pipeline.py`.
  - Updated `TTS-02`–`TTS-12`, `TTS-14`, and `LOC-02` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T007_TTS_ADAPTERS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-005 (API-first adapter benchmarking before training), ADR-007 (strict voice-cloning consent + training separation), and ADR-008 (pre-render > rights-scoped cache > bounded synthesis).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **42 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/benchmark_tts.py` => evaluated 11 Vietnamese demo scenes across `fpt-ai-pro-sim` and `google-chirp-hd-sim` with pronunciation replacements, p50/p95 latencies, and estimated USD/hour.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` & `.\.venv\Scripts\python.exe -m ruff check backend scripts` => exit 0 / `All checks passed!`.
- **Tests NOT RUN and why:** Live paid vendor cloud TTS APIs (disabled pending commercial contract & budget signoff); native iOS build requires macOS/Xcode.
- **Task state and next exact action:** `T007` DONE on `main`. Next task: **T008 — Authoring CMS and content publishing gate** (`READY`).

## 2026-12-01 01:08 +07 — T008 Authoring CMS, Quarantined Upload & Maker-Checker Publishing Gate
- **Branch/commit baseline:** `main` at `839dd1fd8e46ab1928b46f3d8d891e703f45407b` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `backend/audioverse/migrations.py` with Migration `007_cms_studio_and_publishing_gates` (`cms_invitations`, `cms_works`, `cms_editions`, append-only `cms_publish_audit` with DB `BEFORE UPDATE/DELETE` immutability triggers, and `content_reports`).
  - Created `backend/audioverse/cms.py` implementing RBAC role invitations (`CMS-01`, `CMS-12`), draft work/edition/world-bible versioning & graph reachability/ending validation (`CMS-02`–`CMS-04`), quarantined audio+transcript upload with size quota, malware signature filter & Audio QC (`CMS-05`, `CMS-06`), maker-checker rights & age moderation reviews strictly blocking creator and staff self-approval (`CMS-07`, `SEC-15`), scheduled release & unpublish (`CMS-08`, `CAT-09`), immutable edition rollback (`CMS-09`), owner-scoped creator dashboard (`CMS-10`), and listener content reporting (`SEC-15`).
  - Added localhost Studio overview `web/studio.html` (`GET /studio`), wired all `/api/v1/studio/*` and `/api/v1/reports` routes in `backend/audioverse/main.py`, and added full lifecycle & negative tests in `backend/tests/test_cms.py`.
  - Updated `CMS-01`–`CMS-10`, `CMS-12`, `CAT-09`, and `SEC-15` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T008_CREATOR_CMS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements `CONTENT_PIPELINE.md` and `CONTENT_SAFETY.md` separation-of-duties and quarantine-first gates.
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **43 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` & `.\.venv\Scripts\python.exe -m ruff check backend scripts` => exit 0 / `All checks passed!`.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Task state and next exact action:** `T008` DONE on `main`. Next task: **T009 — Story state versioning, branching editor & migrations** (`READY`).

## 2026-12-01 01:12 +07 — T009 Story State Versioning, Branching Graph Validator & Run Forks
- **Branch/commit baseline:** `main` at `a77912e82ca16f2c141485eec2f180a2801f5c31` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `backend/audioverse/migrations.py` with Migration `008_edition_schema_versions_and_run_forks` (`graph_schema_version`, `edition_mode`, `ai_derivative_allowed` on `editions`; `parent_run_id`, `forked_from_version` on `runs`; `event_schema_version` on `events`; `run_edition_migrations`).
  - Updated `backend/audioverse/engine.py` (`default_choice_id`, exposing `default_choice_id` in `visible_scene` for `INT-09`).
  - Created `backend/audioverse/versioning.py` implementing state-space `validate_branching_graph` (detecting dangling targets, unreachable nodes, terminal-less cycles/deadlocks, unsatisfiable preconditions, meaningful consequence edges, and passive default route verification), fixed vs interactive edition registration (`CAT-03`), passive default progression (`INT-09`), non-destructive versioned run rewind/what-if forks (`INT-13`, `INT-17`), and explicit compatible run edition migration.
  - Wired `/api/v1/works/{story_id}/editions`, `/api/v1/studio/validate-graph`, `/api/v1/runs/{run_id}/passive-next`, `/api/v1/runs/{run_id}/fork`, and `/api/v1/runs/{run_id}/migrate-edition` in `backend/audioverse/main.py`; added tests in `backend/tests/test_versioning.py`.
  - Updated `CAT-03`, `INT-09`, `INT-11`, `INT-13`, and `INT-17` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T009_CONTENT_VERSIONING.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-001 (separate fixed vs interactive editions) and ADR-002 (immutable edition pinning + deterministic event replay + non-destructive what-if forks).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **45 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` & `.\.venv\Scripts\python.exe -m ruff check backend scripts` => exit 0 / `All checks passed!`.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode).
- **Task state and next exact action:** `T009` DONE on `main`. Next task: **T010 — Analytics, cost ledger, provider circuit breaker** (`READY`).

## 2026-12-01 01:17 +07 — T010 Telemetry, Atomic AI Cost Ledger, Circuit Breakers & Kill Switches (R2 Complete)
- **Branch/commit baseline:** `main` at `dd891078e7716dd35dbea5b1d9e3e79dd74120f9` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `backend/audioverse/migrations.py` with Migration `009_telemetry_cost_ledger_and_kill_switches` (`user_privacy_preferences`, `telemetry_events`, append-only `ai_cost_ledger` with DB `BEFORE UPDATE/DELETE` immutability triggers, `feature_kill_switches`, `provider_circuit_state`, `alert_incidents`).
  - Created `backend/audioverse/telemetry.py` implementing privacy-aware event taxonomy with explicit opt-out & PII/raw-text redaction (`OPS-01`, `OPS-05`, `LIB-07`), atomic idempotent AI spend ledger calculating USD/VND from actual billable units (`BIL-07`, `OPS-04`), per-user & global spend ceilings with overspend alerting (`BIL-08`, `OPS-08`), provider circuit breaker (`OPS-03`), remote feature kill switch (`OPS-07`), and staff operational dashboard (`OPS-01`–`OPS-08`).
  - Wired `/api/v1/me/privacy/analytics`, `/api/v1/telemetry/events`, `/api/v1/ops/cost-ledger/debit`, `/api/v1/admin/kill-switches/{switch_key}`, `/api/v1/admin/circuit-breakers/{provider}/reset`, `/api/v1/admin/ops/dashboard`, and remote kill-switch enforcement on `/api/v1/runs/{run_id}/narrative-draft` and `/api/v1/tts/synthesize` in `backend/audioverse/main.py`; added integration/negative tests in `backend/tests/test_telemetry_costs.py`.
  - Updated `OPS-01`–`OPS-05`, `OPS-07`, `OPS-08`, `BIL-07`, `BIL-08`, and `LIB-07` from `PLANNED` to `DEMO` in `docs/product/requirements.psv` and regenerated `docs/product/FUNCTIONAL_SPEC.md`. Updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/tasks/T010_TELEMETRY_COSTS.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Decisions / ADR reference:** Implements ADR-008 (no rollout without atomic cost ledger & budget guardrails) and `OBSERVABILITY.md` privacy/opt-out/alert specifications. Stopped strictly at the R2/R3 boundary because `T011`–`T014` are `BLOCKED` pending owner decisions (`D001`–`D008`) and legal/payment signoff.
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **46 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/cost_model.py` => exit 0.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` & `.\.venv\Scripts\python.exe -m ruff check backend scripts` => exit 0 / `All checks passed!`.
  - `node --check web/app.js` => exit 0.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test -r expanded` (in `mobile/`) => `No issues found!`, **7 passed**.
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode); live paid cloud AI/TTS and live store billing (explicitly disabled/blocked).
- **Task state and next exact action:** `T010` DONE on `main` (entire R0/R1/R2 engineering scope `T000`–`T010` DONE). Next roadmap task `T011` is `BLOCKED` awaiting owner decisions `D001`–`D008` and legal/payment review.

## 2026-12-01 01:53 +07 — T010B R2 UI Integration & Full-Stack System QA (Web + Android 15 Emulator)
- **Branch/commit baseline:** `main` at `f8f303c224cb9ddb28f74e256ca1c9d1a2173e61` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Updated `mobile/lib/models/story_models.dart`, `mobile/lib/services/api_client.dart`, `mobile/lib/screens/catalog_screen.dart`, and `mobile/lib/screens/story_screen.dart` to integrate R2 capabilities: attribution/AI voice badges (`CAT-07`, `CAT-08`), library follow toggle (`LIB-01`), Analytics Opt-Out privacy dialog (`LIB-07`), edition/version/fork lineage banner, hands-free passive default (`INT-09`), non-destructive What-If fork version picker (`INT-13`, `INT-17`), and content safety/audio report dialog (`SEC-15`). Expanded `mobile/test/app_smoke_test.dart` to 9 deterministic widget tests.
  - Updated `web/index.html`, `web/app.js`, `web/style.css`, `web/studio.html`, added `web/studio.js`, and allowlisted `studio.js` in `backend/audioverse/main.py` to expose all R2 player/privacy/report controls on `/` and interactive Graph Validator + Vietnamese TTS Benchmark widgets on `/studio`.
  - Created `docs/tasks/T010B_UI_INTEGRATION_QA.md` and updated `docs/agent/OWNER_DECISIONS.md`, `docs/operations/TEST_STRATEGY.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, and `SHA256SUMS.txt`.
- **Tests RUN:**
  - `node --check web/app.js` & `node --check web/studio.js` => exit 0.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **46 passed, 1 warning**.
  - `D:\flutter\bin\flutter.bat analyze` (in `mobile/`) => `No issues found!`.
  - `D:\flutter\bin\flutter.bat test -r expanded` (in `mobile/`) => **9 passed** (`All tests passed!`).
  - `D:\flutter\bin\flutter.bat build apk --debug` (in `mobile/`) => `√ Built build\app\outputs\flutter-apk\app-debug.apk`.
  - **Live Web E2E Browser QA (`http://127.0.0.1:8765/` & `/studio`):** 14/14 steps passed with 0 console errors (follow toggle, start story, passive-next, speed `1.5x`, choice `take-key` -> `s3`, What-If fork -> `s1`, Analytics Opt-Out, content report submission, `/studio` valid + cyclic graph validation, `/studio` 2-candidate TTS benchmark).
  - **Live Android 15 Emulator E2E QA (`emulator-5554` against `http://10.0.2.2:8765`):** Verified cross-platform library follow sync (`Đang theo dõi`), continue-listening resume to `s3` at saved seek position, signed offline lease creation (`POST /api/v1/downloads/leases 201`), content report submission (`POST /api/v1/reports 201`), passive-next progression (`s3 -> s5`, `GET /api/v1/audio/s5.mp3 200`), non-destructive What-If fork back to `s3` triggering offline lease server revalidation (`GET /api/v1/downloads/leases/.../validate 200`) and signed private media delivery (`GET /api/v1/media/demo-audio-s3?token=... 200`, `108,921` bytes), plus analytics opt-out suppression verified directly in SQLite (`3` runs, `7` events, `1` offline lease, `2` media delivery logs, `1` library follow, `1` privacy opt-out, `2` content reports, `3` telemetry events).
- **Tests NOT RUN and why:** Native iOS build/Simulator (requires macOS/Xcode); live paid cloud AI/TTS & live IAP billing (disabled/blocked).
- **Task state and next exact action:** `T010B` DONE on `main`. Next roadmap milestone `T011` (`In-app purchase, entitlement and creator royalties`) remains `BLOCKED` pending owner decisions (`D001`–`D008`) and external legal/payment review.

## 2026-12-01 02:15 +07 — T010B Live Experience Launch, Flutter Web Preview & Reproducible Packaging
- **Branch/commit baseline:** `main` at `3b59ba7851835308e22a5545f49f2fa4de1bfe8d` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Added strict localhost-only `CORSMiddleware` (`127.0.0.1`/`localhost` ports `8765` & `8766`) and `/favicon.ico` SVG route in `backend/audioverse/main.py` (with regression assertions in `backend/tests/test_api.py`), plus favicon links in `web/index.html` and `web/studio.html`.
  - Polished `mobile/lib/screens/story_screen.dart` player card layout by placing `Hẹn giờ ngủ` and `Tải offline` on their own centered row below the 5 speed chips to prevent layout reflow on toggle.
  - Added Flutter Web target scaffolding (`mobile/web/`), removed auto-generated counter boilerplate `mobile/test/widget_test.dart`, and built `mobile/build/web` pointing to `http://127.0.0.1:8765`.
  - Upgraded `scripts/dev_windows.ps1` (`.venv` auto-detect, `-SkipTests`, `-InstallDeps`, reliable `--basetemp` pytest, URL printout), `scripts/package_release.py` (CLI `--out-dir`, `--suffix`, `--include-apk`, `--include-flutter-web`, `SHA256SUMS_<date>.txt` into gitignored `dist/`), `.gitignore` (`dist/`, `*.zip`), and `README.md`.
- **Live servers & packaged artifacts verified:**
  - Live FastAPI server running on `http://127.0.0.1:8765/` (`/`, `/studio`, `/docs`) and live Flutter Web preview server running on `http://127.0.0.1:8766/` — verified end-to-end in real browser (6/6 checks pass, 0 console/CORS errors, `passive-next` & `206 Partial Content` audio streaming confirmed).
  - Packaged reproducible `dist/` bundle (`AudioVerse_Demo_2026-12-01.zip`, `AudioVerse_Documentation_2026-12-01.zip`, `AudioVerse_Android_Debug_2026-12-01.apk`, `AudioVerse_FlutterWeb_2026-12-01.zip`, and `SHA256SUMS_2026-12-01.txt`).
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **46 passed, 1 warning**.
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m ruff check backend scripts` => `All checks passed!`.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test -r expanded` => `No issues found!`, **9 passed**.
  - `D:\flutter\bin\flutter.bat build web --dart-define=API_BASE=http://127.0.0.1:8765` => `√ Built build\web`.
- **Task state and next exact action:** Live demo & `dist/` packages ready for owner interaction. R3/R4 (`T011`–`T014`) remain `BLOCKED` awaiting owner decisions `D001`–`D008`.

## 2026-12-01 02:53 +07 — T010C Chaptered Audiobook, Anti-Spoiler Story Knowledge & Pause-and-Diverge AI
- **Branch/commit baseline:** `main` at `2139f59b25c5e1f10cad3b9f33702c6328df730e` (`origin/main`), clean working tree.
- **Objective and exact files changed:**
  - Authored original 3-chapter Vietnamese Public Domain adaptation of *Ba Chàng Lính Ngự Lâm* (`content/audiobooks/ba_chang_linh_ngu_lam/book.json`) with `world_bible`, chapter- and timestamp-indexed `canon_facts`, and millisecond-synced `transcript_segments`.
  - Synthesized 3 real spoken Vietnamese WAV chapters (`media/audiobooks/ba-chang-linh-ngu-lam/ch1.wav`..`ch3.wav`) offline via Windows built-in `Microsoft An (vi-VN)` (`scripts/win_vi_tts.ps1`, `scripts/generate_audiobook_audio.py`) and generated SHA-256 verified canonical `RightsManifest` (`content/licenses/musketeers_license.json`). Updated `scripts/check_repo.py` to validate both works.
  - Added Migration `010_audiobook_divergences` (`backend/audioverse/migrations.py`), Gemini/local TTS settings (`backend/audioverse/settings.py`), pricing/event entries (`backend/audioverse/telemetry.py`), core engine (`backend/audioverse/audiobook.py`), and 5 FastAPI endpoints + multi-work catalog (`backend/audioverse/main.py`): strict anti-spoiler `extract_canon_up_to_timestamp`, Pause & Diverge alternate timelines, optional strictly gated `GeminiDivergenceAdapter` (via `GEMINI_API_KEY` header + `AUDIOVERSE_AI_ENABLED=true`, zero external calls in CI), contextual fallback `LocalContextualDivergenceAdapter`, prompt-injection/moderation/kill-switch guardrails, `ai_cost_ledger` debit, and playable WAV branch synthesis.
  - Integrated multi-work Audiobook + Pause & Diverge UI into Web (`web/index.html`, `web/app.js`, `web/style.css`) and Flutter (`mobile/lib/models/story_models.dart`, `mobile/lib/services/api_client.dart`, `mobile/lib/screens/catalog_screen.dart`, `mobile/lib/screens/audiobook_screen.dart`).
  - Added 6 backend tests (`backend/tests/test_audiobook_diverge.py`) and 2 Flutter widget tests (`mobile/test/app_smoke_test.dart`). Updated `CAT-06`, `PLY-04`, `PLY-12`, `INT-10` to `DEMO` in `docs/product/requirements.psv`, regenerated `docs/product/FUNCTIONAL_SPEC.md`, created `docs/tasks/T010C_AUDIOBOOK_PAUSE_DIVERGE.md`, and updated `docs/engineering/API.md`, `docs/operations/TEST_STRATEGY.md`, `docs/agent/PROJECT_STATE.md`, `docs/agent/CURRENT_TASK.md`, `docs/agent/BACKLOG.md`, `CHANGELOG.md`, `README.md`, and `SHA256SUMS.txt`.
- **Tests RUN:**
  - `.\.venv\Scripts\python.exe scripts/check_repo.py` => `Integrity PASS: 11 scenes, 3 audiobook chapters, 182 requirements, assets and agent docs`.
  - `.\.venv\Scripts\python.exe -m compileall -q backend scripts` & `.\.venv\Scripts\python.exe -m ruff check backend scripts` => exit 0 / `All checks passed!`.
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"` => **52 passed, 1 warning**.
  - `node --check web/app.js` & `node --check web/studio.js` => exit 0.
  - `D:\flutter\bin\flutter.bat analyze` & `D:\flutter\bin\flutter.bat test` (in `mobile/`) => `No issues found!`, **11 passed** (`All tests passed!`).
  - `D:\flutter\bin\flutter.bat build web --dart-define=API_BASE=http://127.0.0.1:8765` & `D:\flutter\bin\flutter.bat build apk --debug` => both succeeded (`√ Built build\web`, `√ Built build\app\outputs\flutter-apk\app-debug.apk`).
  - **Live Web Browser E2E (`http://127.0.0.1:8765/`):** Verified `#tab-audiobook`, 3 chapters (`00:41`/`00:40`/`00:41`), Chapter 2 WAV playback + synced transcript seek to `00:28`, Pause & Diverge (`"D'Artagnan không về kịp đêm vũ hội ở điện Louvre"`) generating `"Tiếng chuông nửa đêm và chiếc hộp đến muộn"` with anti-spoiler badge (`đã nạp 4 đoạn đã nghe + 7 sự kiện quá khứ · đã ẩn 4 đoạn tương lai`), live synthesized 39-second spoken Vietnamese WAV (`1,276,846` bytes, HTTP `206`), persistence, and return-to-canon (0 console errors).
  - **Live Flutter Web E2E (`http://127.0.0.1:8766/`):** Verified 6/6 checks (both catalog works, `AudiobookScreen`, Chapter 1->2 switching, synced transcript, Pause & Diverge form, cross-client saved branch sync, 0 console/CORS errors).
  - **Reproducible Packaging (`dist/`):** `scripts/package_release.py --include-apk --include-flutter-web` refreshed all 4 release artifacts + `SHA256SUMS_2026-12-01.txt`.
- **Tests NOT RUN and why:** Live paid Gemini API against external Google servers (intentionally mocked with `httpx.MockTransport` in CI and disabled until owner sets `GEMINI_API_KEY` + `AUDIOVERSE_AI_ENABLED=true`); native iOS build/Simulator (requires macOS/Xcode); live store billing/IAP (`BLOCKED` in R3).
- **Task state and next exact action:** `T010C` DONE on `main`. Live demo servers running on `http://127.0.0.1:8765/` and `http://127.0.0.1:8766/`. Next roadmap milestone `T011` remains `BLOCKED` pending owner decisions `D001`–`D008` and legal/payment review.

