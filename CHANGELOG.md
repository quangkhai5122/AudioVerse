# Changelog

## T010C chaptered audiobook, timestamped story knowledge & pause-and-diverge AI — 2026-12-01
- Authored an original 3-chapter Public Domain Vietnamese audiobook adaptation of *Ba Chàng Lính Ngự Lâm* (`content/audiobooks/ba_chang_linh_ngu_lam/book.json`), synthesized real offline spoken Vietnamese chapter WAVs (`media/audiobooks/ba-chang-linh-ngu-lam/ch1..ch3.wav`) via local Windows `Microsoft An vi-VN` (`scripts/win_vi_tts.ps1`, `scripts/generate_audiobook_audio.py`), and registered canonical SHA-256 verified rights manifest (`content/licenses/musketeers_license.json`).
- Implemented Migration `010_audiobook_divergences` and `backend/audioverse/audiobook.py`: strict anti-spoiler `extract_canon_up_to_timestamp`, Pause & Diverge alternate timelines, optional gated `GeminiDivergenceAdapter` (via `GEMINI_API_KEY` + `AUDIOVERSE_AI_ENABLED=true`, header-only auth, zero calls in CI), contextual local fallback `LocalContextualDivergenceAdapter`, prompt-injection/moderation/kill-switch guardrails, `ai_cost_ledger` debits, and playable Vietnamese branch WAV narration (`CAT-06`, `PLY-04`, `PLY-12`, `INT-10`).
- Integrated multi-work catalog + Audiobook + Pause & Diverge UI into Web (`web/index.html`, `web/app.js`, `web/style.css`) and Flutter (`mobile/lib/screens/audiobook_screen.dart`, `mobile/lib/screens/catalog_screen.dart`); expanded test suite to **52 passing backend tests** and **11 passing Flutter widget tests**.

## T010B R2 UI integration & end-to-end system QA — 2026-12-01
- Integrated R2 capabilities into Flutter (`CatalogScreen` attribution/AI voice badges, library follow toggle, Analytics Opt-Out privacy dialog; `StoryScreen` edition/version/fork banner, hands-free passive default, non-destructive What-If fork picker, content report dialog, separated player action row) and expanded widget suite to 9 passing tests (`0` analyze issues, Android debug APK & Flutter Web builds verified).
- Integrated R2 controls into localhost Web player (`/`) and interactive Content Studio (`/studio` with live graph validator & Vietnamese TTS benchmark in `web/studio.js`), added localhost-only CORS (`8765`/`8766`) and `/favicon.ico`, and upgraded `scripts/dev_windows.ps1` and `scripts/package_release.py` (`dist/` reproducible packages + SHA-256 manifest).
- Passed full-stack live E2E system QA across Web browser (14/14 steps), Flutter Web preview (6/6 checks, 0 CORS/console errors), and Android 15 Emulator (`audioverse_api35`) with verified SQLite state across runs, events, signed offline leases, media delivery logs, library follows, privacy opt-out, and content reports.

## T010 privacy-aware telemetry, atomic AI cost ledger, circuit breakers & kill switches — 2026-12-01
- Added Migration `009_telemetry_cost_ledger_and_kill_switches` (`user_privacy_preferences`, `telemetry_events`, append-only `ai_cost_ledger` with DB immutability triggers, `feature_kill_switches`, `provider_circuit_state`, `alert_incidents`).
- Implemented privacy-aware event taxonomy with explicit opt-out and raw-text/PII redaction, atomic idempotent AI cost ledger with per-user/global spend ceilings, provider circuit breakers, remote feature kill switch halting generation routes without app release, and operational alerts/dashboard in `backend/audioverse/telemetry.py` (`OPS-01`–`OPS-05`, `OPS-07`, `OPS-08`, `BIL-07`, `BIL-08`, `LIB-07`).
- Completed all unblocked R2 engineering tasks (`T006`–`T010`); expanded test suite to 46 passing backend tests + 7 passing Flutter widget tests.

## T009 story state versioning, branching graph validator & run forks — 2026-12-01
- Added Migration `008_edition_schema_versions_and_run_forks` (`graph_schema_version`, `edition_mode`, `ai_derivative_allowed` on `editions`; `parent_run_id`, `forked_from_version` on `runs`; `event_schema_version` on `events`; `run_edition_migrations`).
- Implemented state-space `validate_branching_graph` (rejecting dangling targets, unreachable nodes, terminal-less cycles/deadlocks, and unsatisfiable choices), fixed vs interactive edition metadata, hands-free passive authored default progression (`POST /api/v1/runs/{run_id}/passive-next`), non-destructive run rewind/what-if forks (`POST /api/v1/runs/{run_id}/fork`), and explicit compatible run edition migration (`POST /api/v1/runs/{run_id}/migrate-edition`) in `backend/audioverse/versioning.py` (`CAT-03`, `INT-09`, `INT-11`, `INT-13`, `INT-17`).
- Expanded backend tests to 45 passing tests.

## T008 authoring CMS, quarantined upload & maker-checker publishing gate — 2026-12-01
- Added Migration `007_cms_studio_and_publishing_gates` (`cms_invitations`, `cms_works`, `cms_editions`, append-only `cms_publish_audit` with DB immutability triggers, `content_reports`).
- Implemented Content Studio APIs and workflow in `backend/audioverse/cms.py` and `web/studio.html`: RBAC role invitations, draft work/edition/world-bible versioning, graph reachability/ending validation, quarantined audio+transcript upload with quota/malware/QC checks, maker-checker rights and age moderation reviews blocking self-approval, future-scheduled publishing, unpublish, immutable edition rollback, owner-scoped creator dashboard, and listener reporting (`CMS-01`–`CMS-10`, `CMS-12`, `CAT-09`, `SEC-15`).
- Expanded backend tests to 43 passing tests.

## T007 TTS provider adapters, Vietnamese pronunciation dictionary, QC pipeline & benchmark — 2026-12-01
- Added Migration `006_tts_jobs_cache_and_quarantine` (`tts_jobs`, `tts_cache`, `quarantined_audio_uploads`).
- Implemented swappable TTS provider adapter interface (`FptAiSimulatedAdapter`, `GoogleChirpSimulatedAdapter`, `DisabledCloudTTSAdapter`), Vietnamese pronunciation dictionary, audio QC/normalization metadata, sentence-aligned transcript timestamps, pre-rendered branch clip resolution, cost-based routing with bounded failover, idempotent job queue, rights- and actor-scoped synthesis cache, quarantined human narration upload, fail-closed voice cloning consent gate, and p50/p95 benchmark in `backend/audioverse/tts.py` and `scripts/benchmark_tts.py` (`TTS-02`–`TTS-12`, `TTS-14`, `LOC-02`).
- Added `/api/v1/tts/synthesize`, `/api/v1/tts/prerendered/{scene_id}`, `/api/v1/tts/benchmark`, and `/api/v1/tts/voice-clone/validate`; expanded backend tests to 42 passing tests.

## T006 narrative AI provider adapters, schema/world verifier & safety gates — 2026-12-01
- Added Migration `005_narrative_drafts_and_generation_audit` (`narrative_drafts` non-canonical audit table) and explicit `ai_enabled=False` gate in `Settings`.
- Implemented swappable `NarrativeLLMAdapter` gateway (`DeterministicMockAdapter`, `DisabledExternalLLMAdapter`), strict `ScenePlan`/`WriterDraftOutput` Pydantic schemas, canonical world-state contradiction checks, Vietnamese style guide validation, event-grounded episodic memory retrieval, English/Vietnamese prompt-injection defense, safety moderation gate, per-request/run budget caps, bounded retry failover, and safe authored fallback in `backend/audioverse/narrative_ai.py` (`NAR-02`–`NAR-12`, `SEC-05`).
- Added `POST /api/v1/runs/{run_id}/narrative-draft` and `GET /api/v1/runs/{run_id}/narrative-drafts`, offline adversarial eval fixtures (`backend/tests/fixtures/narrative_eval_cases.json`), and expanded backend tests to 39 passing tests.

## T005 player lifecycle, progress resume, speed/sleep/seek controls & offline leases — 2026-11-18
- Added Migration `004_playback_progress_library_and_offline_leases` (`position_ms` & `playback_speed` on `runs`, `user_library` follow table, `offline_leases` table).
- Implemented playback progress write-back (`POST /api/v1/runs/{run_id}/progress`), continue-listening resume (`GET /api/v1/me/continue-listening`), library follow toggles (`POST /api/v1/me/library/{work_id}`, `GET /api/v1/me/library`), and license-scoped offline lease creation/validation (`POST /api/v1/downloads/leases`, `GET /api/v1/downloads/leases/{lease_id}/validate`) enforcing `offline` rights, entitlement status, storage quota (`OFFLINE_STORAGE_QUOTA_EXCEEDED`), and lease expiry (`OFFLINE_LEASE_EXPIRED`) (`CAT-07`, `CAT-08`, `LIB-01`, `LIB-02`, `PLY-05`–`PLY-08`, `PLY-11`, `PLY-13`, `PLY-14`, `PLY-18`, `INT-12`).
- Updated Flutter `StoryScreen` and `SceneAudioController` with `WidgetsBindingObserver` background pause write-back, automatic run/position/speed resume, `-10s`/`+10s` seek clamped to duration, `0.8x`–`2.0x` playback speed selector, sleep timer, audio focus interruption handling, and offline lease expiry validation; fixed `web/app.js` `A08` error preservation and `409` refresh.
- Expanded test suite to 35 passing backend tests and 7 passing Flutter widget tests.

## T004 authenticated media streaming & signed delivery — 2026-11-18
- Implemented private audio object registry (`media_objects`), `user_entitlements` (`stream` vs `offline`), redacted `media_delivery_logs`, short-lived HMAC-SHA256 signed media authorization (`POST /api/v1/playback/authorize`), and signed Range-capable delivery (`GET /api/v1/media/{asset_id}?token=...`) in `backend/audioverse/media.py` (`PLY-10`, `PLY-15`, `SEC-09`).
- Revalidated token TTL, signature, actor binding, active device session (honoring logout immediately), entitlement status, `cache_epoch` (`POST /api/v1/admin/media/{asset_id}/invalidate`), rights version, and live rights/quarantine/takedown status at delivery time.
- Expanded backend test suite to 33 passing tests.

## T003 user authentication, RBAC, migrations, edition pinning & replay recovery — 2026-11-18
- Implemented scrypt password hashing, HMAC-SHA256 Bearer tokens, revocable `device_sessions`, token refresh rotation, idempotent guest-to-account migration, personal data export, account deletion/anonymization, and RBAC with hash-chained `security_audit_log` in `backend/audioverse/auth.py` (`ACC-01`–`ACC-07`, `ACC-10`, `SEC-01`, `SEC-02`, `SEC-07`, `SEC-12`, `SEC-14`).
- Added versioned schema migrations (`schema_migrations`), DB-level `BEFORE UPDATE/DELETE` immutability triggers on `events` and `security_audit_log`, immutable `edition_id` pinning (`editions`, `INT-08`), `story_snapshots`, deterministic event replay recovery (`POST /api/v1/runs/{run_id}/restore`, `INT-18`), and PostgreSQL target DDL with Row-Level Security (`RLS`).
- Expanded backend test suite to 30 passing tests.

## T002 content rights provenance & maker-checker policy engine — 2026-11-18
- Implemented canonical `RightsGrant`, `ContractEvidence`, `ChainOfTitle`, `ReviewAuditEntry`, `AssetLicense`, and `RightsManifest` models and fail-closed policy evaluator in `backend/audioverse/rights.py` (`RGT-01`–`RGT-14`).
- Enforced maker-checker workflow (`submit_evidence -> begin_review -> approve_grant`) blocking creator self-approval, prohibited public scrape URLs (YouTube/TikTok/SoundCloud/Spotify/RSS), territory/language/edition/time windows, 60/30/7-day renewal warnings, asset quarantine, SHA-256 verification across all 11 demo MP3s, dispute holds, and takedown freezes.
- Added `GET /api/v1/works/{story_id}/rights` and enriched catalog metadata with `edition_id`, `attribution`, and `voice_label`; expanded backend test suite to 25 passing tests.

## T001 Flutter bootstrap & Android emulator validation — 2026-11-18
- Installed Flutter 3.50.0 (Dart 3.14.0) and Android SDK/NDK/CMake/Emulator on workstation; generated native `mobile/android` and `mobile/ios` project scaffolding and `pubspec.lock`.
- Configured debug-only loopback cleartext HTTP (`10.0.2.2`, `127.0.0.1`, `localhost`) via Android debug `network_security_config.xml` without weakening release manifests.
- Added `SceneAudioController` abstraction, `ApiException`, and `AudioVerseApi.getRun`; fixed `CatalogScreen` `setState` returning `Future` bug; updated `StoryScreen` to commit server run state before audio load, retain pending idempotency key on transport errors, and auto-refresh on HTTP 409.
- Verified `flutter analyze` (0 issues), 6 deterministic widget tests, `flutter build apk --debug`, and live headless Android 15 (API 35) emulator end-to-end flow (`s0 -> s1 -> s3 -> s4 -> s8`) against local FastAPI backend.

## T000 onboarding audit — 2026-11-17
- Verified Windows/Python backend, repository, lint and loopback HTTP/media baseline; retained unrun Flutter/browser/device checks explicitly.
- Persisted owner-authorized long-term commit/push and handoff protocol; audited roadmap and T001 toolchain prerequisites.
- Corrected eight existing one-line-statement lint issues and seven import-order issues; ignored generated egg-info. No product/API/story/rights change.

## 0.1.0 — 2026-11-17
- Original 11-scene mystery with three authored endings and local synthetic narration.
- FastAPI catalog/run/choice/scene streaming and browser UI.
- Deterministic canonical state engine, SQLite run/event storage and idempotent API.
- Flutter Android/iOS client source starter (native wrappers/toolchain verification pending).
- Long-term agent operating manual, 182 functional requirements, 16 task packets, eight ADRs.
- Legal/rights/voice/AI and commercial-release gates intentionally NOT passed.
