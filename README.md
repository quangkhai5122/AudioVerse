# AudioVerse — Vietnamese Interactive Audio Fiction

**A working local reference repository + long-running AI Coding Agent handoff.**

> **Status (2026-12-01): R0–R2 developer prototype & QA build — NOT production/commercial cleared.** The repository includes an original 11-scene Vietnamese interactive mystery (`ben-kia-canh-cua`), a 3-chapter Public Domain Vietnamese audiobook adaptation (`ba-chang-linh-ngu-lam`) with real offline Vietnamese narration, synced timestamps, and **Pause & Diverge AI** (optional gated Gemini REST API + local contextual fallback), SQLite event ledger with versioned migrations (`001`–`010`), Bearer auth/RBAC/audit chains, signed media delivery & offline leases, narrative AI verifier/safety gateway, TTS adapter/QC/benchmark pipeline, Content Studio maker-checker CMS, edition versioning/graph validator/What-If forks, privacy-aware telemetry/atomic cost ledger/kill switches, localhost Web UI (`/` & `/studio`), and Flutter Android/iOS/Web client. **Live paid cloud AI/TTS (unless explicitly enabled locally with owner's own env key), real store billing/IAP, commercial audio licenses, Vietnam game/service regulatory clearance, iOS/Xcode device builds, and public cloud deployment remain BLOCKED until R3/R4 release gates pass.**

## Quick start — Live Local Experience (Windows PowerShell)

```powershell
# 1. Khởi chạy Backend FastAPI + Web Player (/) + Content Studio (/studio) + OpenAPI (/docs):
powershell -ExecutionPolicy Bypass -File scripts/dev_windows.ps1

# 1b. (Tùy chọn) Bật Gemini Live API cho tính năng "Dừng & Đổi kịch bản" trên Audiobook:
$env:AUDIOVERSE_AI_ENABLED = "true"
$env:GEMINI_API_KEY = "<your-gemini-api-key>"   # Tuyệt đối không commit key vào Git
powershell -ExecutionPolicy Bypass -File scripts/dev_windows.ps1 -SkipTests

# 2. (Tùy chọn) Mở bản xem trước ứng dụng Flutter ngay trên trình duyệt (cổng 8766):
python -m http.server 8766 --bind 127.0.0.1 --directory mobile/build/web
```

Open:
- **Web Player:** `http://127.0.0.1:8765/`
- **Content Studio (Graph Validator & TTS Benchmark):** `http://127.0.0.1:8765/studio`
- **Interactive API Docs:** `http://127.0.0.1:8765/docs`
- **Flutter Web Preview (optional, port 8766):** `http://127.0.0.1:8766/`

The launcher binds strictly to `127.0.0.1` and localhost-only CORS (`8765`/`8766`); never expose this demo server to LAN/Internet.

## Package reproducible demo artifacts (`dist/`)

```powershell
# Đóng gói mã nguồn demo, tài liệu, bản Android debug APK và bản Flutter Web vào dist/ kèm SHA256SUMS:
.\.venv\Scripts\python.exe scripts/package_release.py --include-apk --include-flutter-web
```

## Quick start — macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m audioverse.main
```

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp=".venv\pytest_tmp"; Remove-Item -Recurse -Force ".venv\pytest_tmp" -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe scripts/check_repo.py
.\.venv\Scripts\python.exe -m ruff check backend scripts
Push-Location mobile; D:\flutter\bin\flutter.bat analyze; D:\flutter\bin\flutter.bat test -r expanded; Pop-Location
```

Verified on Windows/Python 3.13.9 & Flutter 3.50.0 (2026-12-01): **52 backend tests passed** (1 Starlette/httpx warning), **11 Flutter widget tests passed** (0 analyze issues), Android debug APK & Flutter Web builds pass, plus live Web E2E (`/`, `/studio`, Audiobook + Pause & Diverge) and live Flutter Web E2E QA passed. See [PROJECT_STATE.md](docs/agent/PROJECT_STATE.md) and [SESSION_LOG.md](docs/agent/SESSION_LOG.md) for full evidence.

## Project navigation

| Goal | Read first |
|---|---|
| Owner / Coding Agent entry point | [`AGENTS.md`](AGENTS.md), [`docs/agent/PROJECT_STATE.md`](docs/agent/PROJECT_STATE.md) |
| Product & complete roadmap | [`docs/product/PRD.md`](docs/product/PRD.md), [`docs/product/FUNCTIONAL_SPEC.md`](docs/product/FUNCTIONAL_SPEC.md) |
| Build architecture & API | [`docs/engineering/ARCHITECTURE.md`](docs/engineering/ARCHITECTURE.md), [`docs/engineering/API.md`](docs/engineering/API.md) |
| Narrative AI and TTS | [`docs/engineering/NARRATIVE_ENGINE.md`](docs/engineering/NARRATIVE_ENGINE.md), [`docs/engineering/AUDIO_TTS.md`](docs/engineering/AUDIO_TTS.md) |
| Copyright, content and game compliance | [`docs/operations/LEGAL_RIGHTS_RELEASE_GATES.md`](docs/operations/LEGAL_RIGHTS_RELEASE_GATES.md) |
| Cloud cost model | [`docs/finance/COST_MODEL.md`](docs/finance/COST_MODEL.md) |
| Agent task queue | [`docs/agent/BACKLOG.md`](docs/agent/BACKLOG.md), [`docs/tasks/`](docs/tasks/) |
| Progress between sessions / accounts | [`docs/agent/SESSION_LOG.md`](docs/agent/SESSION_LOG.md), [`docs/agent/HANDOFF_PROTOCOL.md`](docs/agent/HANDOFF_PROTOCOL.md) |

## What's in the repository

```text
backend/audioverse/     Python FastAPI demo, pure branching engine, SQLite event ledger
backend/tests/          Tests for story graph, authorization gate, idempotency, API
content/demo_story/     Original Vietnamese sample story (11 scenes)
content/licenses/       Demo-only content rights manifest
media/demo/             11 original synthetic narration clips; no Internet audio
web/                    Working localhost interactive browser experience
mobile/                 Flutter Android, iOS & Web client + 9 widget tests
docs/product/           PRD, journeys, requirements, product research
docs/engineering/       API, architecture, story engine, AI, TTS, data, security
docs/operations/        Legal gates, content onboarding, testing, releases, incident response
docs/finance/           Assumption-based economics, hosting costs, pricing
scripts/                Demo audio producer, checks, project hygiene
docs/tasks/             Executable agent task packets with acceptance criteria
```

## Critical product decisions

1. **Two listening modes:** fixed/audio library and interactive original stories; do not treat every imported audio as derivative-licensed.
2. **Canonical state is deterministic:** the LLM may draft narration but may not invent canonical item possession, character death or episode progression.
3. **No unauthorized scraping, download or voice cloning.** Rights need provenance and review.
4. **Use API baseline before TTS/LLM fine-tuning.** Research only after QA + cost/latency benchmarks.
5. **No cloud production or payment launch until legal and security release gates pass.** Game classification for Vietnam is unresolved.
6. **Repository files are source of truth across agent sessions.** Update the tracked handoff documents at every completed task.

## Useful commands

```bash
python -m pytest
python scripts/check_repo.py
python scripts/generate_demo_audio.py  # optional, regenerates clips
```

Start a Coding Agent with [`scripts/agent_bootstrap_prompt.txt`](scripts/agent_bootstrap_prompt.txt). Do not tell it to begin with billing, AI self-training, Internet audio scraping, or production deployment.

## Licensing notes

`LICENSE` applies to starter source code. The demo story and locally synthesized audio are original sample materials created for this project; see `content/licenses/demo_license.json` and `CONTENT_LICENSE.md` for their separate status. Third-party software packages, model weights and acquired audio each have separate licenses. No claim of verified commercial licensing is made for future content.
