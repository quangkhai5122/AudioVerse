# T010C — Chaptered Audiobook, Timestamped Story Knowledge & Pause-and-Diverge AI

**Stage:** R2 (Interactive Audiobook Extension)
**Status:** DONE (Local Web + Flutter Android/Web verified; live paid Gemini API optional & gated; iOS build requires macOS)
**Owner approval:** Approved on 2026-12-01.

## Objective
Add a complete **Chaptered Audiobook** mode with real spoken Vietnamese narration, millisecond-accurate synchronized transcripts, strict anti-spoiler **Canon-Up-To-Timestamp** story knowledge, free-text **"Pause & Diverge" (What-If)** AI branching into persisted Alternate Timelines, playable branch narration, and an optional, strictly gated **Gemini REST API** adapter (with zero-cost contextual Vietnamese fallback in CI/demo).

## Delivered Scope

### 1. Original Public Domain Audiobook Adaptation & Rights Provenance (`CAT-06`, `PLY-04`, `PLY-12`)
- Authored an original 3-chapter Vietnamese adaptation of Alexandre Dumas's 1844 Public Domain classic *Les Trois Mousquetaires* in `content/audiobooks/ba_chang_linh_ngu_lam/book.json`:
  - `ch1`: *Chương 1: Lời cầu cứu của Hoàng hậu* (~41.3s)
  - `ch2`: *Chương 2: Cuộc đua sinh tử về Paris* (~40.4s)
  - `ch3`: *Chương 3: Đêm vũ hội tại điện Louvre* (~41.8s)
- Generated real spoken Vietnamese WAV chapters (`media/audiobooks/ba-chang-linh-ngu-lam/ch1.wav`..`ch3.wav`) 100% locally offline via built-in Windows `Microsoft An (vi-VN)` (`scripts/win_vi_tts.ps1`, `scripts/generate_audiobook_audio.py`), computing millisecond-accurate `transcript_segments` and chapter `duration_ms`.
- Registered canonical `RightsManifest` in `content/licenses/musketeers_license.json` (`permissions: ["stream", "offline", "derivative", "tts"]`, `denied: ["voice_clone", "training"]`, `verified_for_demo: true`, `production_approval: false`, SHA-256 verified for `book.json` and all 3 WAV chapters) and validated in `scripts/check_repo.py`.

### 2. Anti-Spoiler Canon Extraction, Pause & Diverge Backend & Optional Gemini Adapter (`INT-10`, `NAR-02`–`NAR-12`)
- Added Migration `010_audiobook_divergences` in `backend/audioverse/migrations.py`.
- Implemented `backend/audioverse/audiobook.py`:
  - `extract_canon_up_to_timestamp`: strictly limits story knowledge to prior chapter summaries, characters introduced up to the active chapter, facts unlocked `<= position_ms`, and transcript segments with `start_ms <= position_ms` (**zero future-chapter or later-sentence spoiler leakage**).
  - `GeminiDivergenceAdapter`: optional live Google Gemini REST API client (`httpx`, key passed strictly via `x-goog-api-key` header from `GEMINI_API_KEY`, enabled ONLY when `AUDIOVERSE_AI_ENABLED=true` AND `GEMINI_API_KEY` is set), validating JSON strictly against Pydantic `DivergenceSceneOutput` and falling back gracefully on timeout/HTTP errors.
  - `LocalContextualDivergenceAdapter`: deterministic zero-cost Vietnamese contextual storyteller used by default and in CI.
  - Guardrails: `derivative` + `tts` rights enforcement, `remote_generation_kill` kill switch (`503`), English/Vietnamese prompt-injection block (`422`), content moderation (`422`), idempotent replay per `(actor_id, idempotency_key)`, atomic `ai_cost_ledger` debit, and playable WAV branch narration (offline Windows `Microsoft An vi-VN` when enabled, with deterministic PCM WAV QC fallback).
- Added FastAPI routes in `backend/audioverse/main.py`:
  - `GET /api/v1/audiobooks/{work_id}`
  - `GET /api/v1/audiobooks/{work_id}/chapters/{chapter_id}/audio` (`200`/`206` byte-range WAV)
  - `POST /api/v1/audiobooks/{work_id}/diverge`
  - `GET /api/v1/audiobooks/{work_id}/divergences`
  - `GET /api/v1/audiobooks/{work_id}/divergences/{divergence_id}/audio` (`200`/`206` byte-range WAV)
- Expanded `/api/v1/catalog` to serve both `ben-kia-canh-cua` (`mode: "interactive"`) and `ba-chang-linh-ngu-lam` (`mode: "audiobook"`, `supports_pause_diverge: true`, `chapters_count: 3`).

### 3. Web UI & Flutter Mobile/Web Integration
- **Web (`web/index.html`, `web/app.js`, `web/style.css`):** Added top mode tabs (`Truyện tương tác` vs `Audiobook + AI Đổi Kịch Bản`), chapter switcher, auto-next toggle (`PLY-04`), clickable live-highlighted transcript (`PLY-12`), World Bible inspector, Pause & Diverge form with quick prompt chips, anti-spoiler badge, playable branch audio + follow-up chaining, saved alternate timeline list, and one-click return to canon.
- **Flutter (`mobile/lib/models/story_models.dart`, `mobile/lib/services/api_client.dart`, `mobile/lib/screens/catalog_screen.dart`, `mobile/lib/screens/audiobook_screen.dart`):** Multi-work catalog cards with mode badges and dedicated `AudiobookScreen` supporting chapter switching, auto-next, synced transcript seek, Pause & Diverge submission, anti-spoiler summary, branch playback, and return to canon.

## Enabling Optional Live Gemini API Locally (PowerShell)
```powershell
$env:AUDIOVERSE_AI_ENABLED = "true"
$env:GEMINI_API_KEY = "<your-own-gemini-api-key>"
# Optional: $env:AUDIOVERSE_GEMINI_MODEL = "gemini-2.5-flash"
powershell -ExecutionPolicy Bypass -File scripts/dev_windows.ps1 -SkipTests -Port 8765
```
Never commit `.env` files or API keys to Git. Without `GEMINI_API_KEY`, AudioVerse safely uses `local-contextual-vi-v1` at zero API cost.
