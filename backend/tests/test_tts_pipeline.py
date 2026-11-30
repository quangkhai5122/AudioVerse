"""Unit and integration tests for T007 TTS adapters, pronunciation dictionary, QC, cache, and benchmark."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from audioverse.content import read_json, validate_rights_manifest
from audioverse.main import create_app
from audioverse.rights import RightsViolationError
from audioverse.settings import ROOT, Settings
from audioverse.storage import init_db
from audioverse.tts import (
    DisabledCloudTTSAdapter,
    FptAiSimulatedAdapter,
    GoogleChirpSimulatedAdapter,
    TTSPipeline,
    TTSPipelineError,
    TTSProviderTransientError,
    TTSRequest,
    TTSSynthesisResult,
    align_transcript_segments,
    apply_pronunciation_dictionary,
    benchmark_tts_candidates,
    ingest_human_narration_quarantine,
    normalize_and_qc_audio,
    resolve_prerendered_clip,
    revoke_tts_cache_for_grant,
    validate_voice_clone_sample,
)
from fastapi.testclient import TestClient


class _OutageTTSAdapter:
    name = "outage-tts"
    model_version = "outage-1"
    supported_locales = ("vi-VN",)
    usd_per_million_chars = 5.0
    pricing_retrieved_date = "2026-11-17"
    pricing_reference_url = "https://example.invalid"
    commercial_license_status = "test_only"

    def __init__(self) -> None:
        self.calls = 0

    def synthesize(
        self, normalized_text: str, *, locale: str, voice_id: str, speed: float
    ) -> TTSSynthesisResult:
        self.calls += 1
        raise TTSProviderTransientError("503 upstream synthesis timeout")


@pytest.fixture
def demo_bundle():
    story = read_json(ROOT / "content/demo_story/story.json")
    raw_lic = read_json(ROOT / "content/licenses/demo_license.json")
    manifest = validate_rights_manifest(raw_lic, story=story, media_dir=ROOT / "media/demo")
    story["edition_id"] = manifest.grant.edition_id
    return story, manifest


def test_pronunciation_dictionary_qc_and_transcript_alignment():
    raw = "An cầm chìa khóa B nghe đài FM VOV tại TP.HCM trong 12s."
    normalized, applied = apply_pronunciation_dictionary(raw)
    assert "chìa khóa Bê" in normalized
    assert "ép-em" in normalized
    assert "vê-ô-vê" in normalized
    assert "Thành phố Hồ Chí Minh" in normalized
    assert "mười hai giây" in normalized
    assert len(applied) >= 5

    # Transcript alignment covers total duration cleanly
    segments = align_transcript_segments("Mưa rơi nặng hạt. An mở cánh cửa sắt!", 6000)
    assert len(segments) == 2
    assert segments[0]["start_ms"] == 0
    assert segments[-1]["end_ms"] == 6000

    # Audio QC rejects non-audio bytes, silence-only, and clipping; passes valid MP3
    bad_qc = normalize_and_qc_audio(b"not an audio file payload at all 1234567890" * 2)
    assert bad_qc.passed is False
    assert "QC_UNSUPPORTED_AUDIO_HEADER" in bad_qc.notes

    silence_qc = normalize_and_qc_audio(b"ID3\x03\x00\x00\x00\x00\x00\x00\xff\xfb\x90\x00" + b"\x00" * 64)
    assert silence_qc.passed is False
    assert silence_qc.silence_only is True

    clipped_qc = normalize_and_qc_audio(
        b"ID3\x03\x00\x00\x00\x00\x00\x00\xff\xfb\x90\x00" + b"\x12\x34" * 4 + b"\xff" * 64
    )
    assert clipped_qc.passed is False
    assert clipped_qc.clipping_detected is True

    good_mp3 = (ROOT / "media/demo/s0.mp3").read_bytes()
    good_qc = normalize_and_qc_audio(good_mp3)
    assert good_qc.passed is True
    assert good_qc.loudness_lufs == -16.0


def test_tts_pipeline_routing_failover_idempotency_cache_isolation_and_revocation(
    tmp_path: Path, demo_bundle
):
    story, manifest = demo_bundle
    db = tmp_path / "t007.db"
    init_db(db, initial_story=story)

    # 1. Pre-rendered authored clip resolves with zero LLM/TTS calls (`TTS-08`)
    pre = resolve_prerendered_clip(manifest, ROOT / "media/demo", "s0")
    assert pre is not None
    assert pre["prerendered"] is True
    assert pre["llm_called"] is False and pre["tts_called"] is False

    # 2. Cost-based routing selects cheapest candidate (`fpt-ai-pro-sim` $16.50 < `google-chirp-hd-sim` $30.00)
    pipeline = TTSPipeline()
    req_a = TTSRequest(
        text="An bước chậm vào kho thiết bị với chìa khóa B.",
        work_id=story["id"],
        edition_id=manifest.grant.edition_id,
        scene_id="s1",
        idempotency_key="tts-idem-actor-a-1",
        cache_scope="private_actor",
        owner_actor_id="actor-alpha",
    )
    job1 = pipeline.synthesize(db, manifest=manifest, req=req_a)
    assert job1["provider"] == "fpt-ai-pro-sim"
    assert job1["cache_hit"] is False
    assert job1["replayed"] is False
    assert job1["characters_billed"] > 0
    assert job1["provenance"]["rights_grant_id"] == manifest.grant.grant_id
    assert len(job1["transcript_segments"]) >= 1

    # 3. Idempotent replay avoids duplicate billing (`TTS-09`)
    replay = pipeline.synthesize(db, manifest=manifest, req=req_a)
    assert replay["replayed"] is True
    assert replay["job_id"] == job1["job_id"]

    # 4. Same actor, new idempotency key -> private cache hit (0 chars billed) (`TTS-10`)
    req_a2 = TTSRequest(
        text="An bước chậm vào kho thiết bị với chìa khóa B.",
        work_id=story["id"],
        edition_id=manifest.grant.edition_id,
        scene_id="s1",
        idempotency_key="tts-idem-actor-a-2",
        cache_scope="private_actor",
        owner_actor_id="actor-alpha",
    )
    hit = pipeline.synthesize(db, manifest=manifest, req=req_a2)
    assert hit["cache_hit"] is True
    assert hit["characters_billed"] == 0
    assert hit["sha256"] == job1["sha256"]

    # 5. Different actor requesting same private text MUST NOT hit actor-alpha's private cache (`TTS-10`)
    req_b = TTSRequest(
        text="An bước chậm vào kho thiết bị với chìa khóa B.",
        work_id=story["id"],
        edition_id=manifest.grant.edition_id,
        scene_id="s1",
        idempotency_key="tts-idem-actor-b-1",
        cache_scope="private_actor",
        owner_actor_id="actor-beta",
    )
    miss_b = pipeline.synthesize(db, manifest=manifest, req=req_b)
    assert miss_b["cache_hit"] is False
    assert miss_b["cache_key"] != job1["cache_key"]

    # 6. Revoking cache for rights grant forces re-synthesis (never serves revoked cache)
    revoked_count = revoke_tts_cache_for_grant(db, manifest.grant.grant_id)
    assert revoked_count >= 2
    req_a3 = TTSRequest(
        text="An bước chậm vào kho thiết bị với chìa khóa B.",
        work_id=story["id"],
        edition_id=manifest.grant.edition_id,
        scene_id="s1",
        idempotency_key="tts-idem-actor-a-3",
        cache_scope="private_actor",
        owner_actor_id="actor-alpha",
    )
    after_revoke = pipeline.synthesize(db, manifest=manifest, req=req_a3)
    assert after_revoke["cache_hit"] is False

    # 7. Primary outage triggers bounded retry + automatic failover to secondary candidate (`TTS-03`)
    outage = _OutageTTSAdapter()
    failover_pipe = TTSPipeline(
        candidates=[outage, GoogleChirpSimulatedAdapter()],
        max_retries=1,
    )
    fo = failover_pipe.synthesize(
        db,
        manifest=manifest,
        req=TTSRequest(
            text="Tiếng đếm ngược phát ra từ tầng hai.",
            work_id=story["id"],
            edition_id=manifest.grant.edition_id,
            scene_id="s2",
            idempotency_key="tts-idem-failover-1",
            owner_actor_id="actor-alpha",
        ),
    )
    assert outage.calls == 2  # 1 initial + 1 bounded retry before failover
    assert fo["provider"] == "google-chirp-hd-sim"
    assert fo["retry_count"] >= 2

    # 8. Quarantined human narration upload never auto-publishes (`TTS-05`)
    qup = ingest_human_narration_quarantine(
        db,
        work_id=story["id"],
        edition_id=manifest.grant.edition_id,
        scene_id="s0",
        uploader_id="narrator-creator-1",
        filename="s0_human_take1.mp3",
        raw_bytes=(ROOT / "media/demo/s0.mp3").read_bytes(),
    )
    assert qup["qc_passed"] is True
    assert qup["qc_status"] == "quarantine"
    assert qup["public_stream_allowed"] is False


def test_voice_clone_consent_gate_and_tts_api_endpoints(tmp_path: Path, demo_bundle):
    story, manifest = demo_bundle
    # Voice cloning fails closed on demo manifest (denied `voice_clone` & `training`) (`TTS-14`, `RGT-07`)
    with pytest.raises(RightsViolationError) as exc_missing:
        validate_voice_clone_sample(
            manifest,
            voice_owner_id="voice-actor-1",
            consent_record_sha256=None,
            explicit_signed_consent=False,
        )
    assert exc_missing.value.code == "VOICE_CLONE_CONSENT_MISSING"

    with pytest.raises(RightsViolationError):
        validate_voice_clone_sample(
            manifest,
            voice_owner_id="voice-actor-1",
            consent_record_sha256="a" * 64,
            explicit_signed_consent=True,
        )

    # Cleared research grant with BOTH voice_clone + training + matching voice_consent_holder passes
    grant_copy = copy.deepcopy(manifest.grant)
    grant_copy = grant_copy.model_copy(
        update={
            "granted_actions": ["stream", "tts", "voice_clone", "training"],
            "denied_actions": [],
            "chain_of_title": grant_copy.chain_of_title.model_copy(
                update={"voice_consent_holder": "voice-actor-1"}
            ),
        }
    )
    ok_vc = validate_voice_clone_sample(
        grant_copy,
        voice_owner_id="voice-actor-1",
        consent_record_sha256="b" * 64,
        explicit_signed_consent=True,
    )
    assert ok_vc["accepted"] is True

    # Benchmark compares >=2 candidates with p50/p95 latencies (`TTS-11`)
    report = benchmark_tts_candidates(
        [scene["text"] for scene in story["scenes"].values()],
        [FptAiSimulatedAdapter(), GoogleChirpSimulatedAdapter()],
    )
    assert len(report["candidates"]) == 2
    for c in report["candidates"]:
        assert c["p50_first_audio_ms"] > 0
        assert c["p95_first_audio_ms"] >= c["p50_first_audio_ms"]
        assert c["estimated_usd_per_audio_hour"] > 0

    # Disabled cloud TTS raises 503
    with pytest.raises(TTSPipelineError) as exc_remote:
        DisabledCloudTTSAdapter().synthesize("Xin chào", locale="vi-VN", voice_id="v1", speed=1.0)
    assert exc_remote.value.code == "REMOTE_TTS_DISABLED"

    # API route integration tests
    app = create_app(Settings(db_path=tmp_path / "tts_api.db"))
    with TestClient(app) as client:
        bench = client.get("/api/v1/tts/benchmark")
        assert bench.status_code == 200
        assert len(bench.json()["candidates"]) == 2

        pre = client.get("/api/v1/tts/prerendered/s0")
        assert pre.status_code == 200
        assert pre.json()["prerendered"] is True

        syn = client.post(
            "/api/v1/tts/synthesize",
            json={
                "work_id": "ben-kia-canh-cua",
                "scene_id": "s0",
                "text": "An cầm chìa khóa B nghe đài FM.",
                "idempotency_key": "api-tts-idem-001",
            },
        )
        assert syn.status_code == 201, syn.text
        assert syn.json()["provider"] == "fpt-ai-pro-sim"

        remote_syn = client.post(
            "/api/v1/tts/synthesize",
            json={
                "work_id": "ben-kia-canh-cua",
                "scene_id": "s0",
                "text": "Thử nhà cung cấp remote.",
                "idempotency_key": "api-tts-remote-001",
                "preferred_provider": "remote",
            },
        )
        assert remote_syn.status_code == 503
        assert remote_syn.json()["detail"]["code"] == "REMOTE_TTS_DISABLED"

        vc_deny = client.post(
            "/api/v1/tts/voice-clone/validate",
            json={
                "voice_owner_id": "unknown",
                "consent_record_sha256": "c" * 64,
                "explicit_signed_consent": True,
            },
        )
        assert vc_deny.status_code == 403
