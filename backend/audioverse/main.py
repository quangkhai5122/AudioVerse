"""AudioVerse FastAPI application with T002 rights, T003 auth/RBAC/migrations, and T004 secure media.

Supports Bearer token authentication, device sessions, guest-to-account migration,
personal data export/deletion, RBAC audit logs, deterministic event replay recovery,
and short-lived HMAC-signed media authorization & Range delivery (`T004`).
"""
import re
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from audioverse.audiobook import (
    AudiobookError,
    create_audiobook_divergence,
    get_chapter,
    get_divergence_audio_path,
    list_audiobook_divergences,
    serve_wav_range,
    validate_audiobook_bundle,
)
from audioverse.auth import (
    STAFF_REVIEWER_ROLES,
    AuthError,
    ForbiddenError,
    Principal,
    delete_user_account,
    export_user_data,
    list_device_sessions,
    login_user,
    migrate_guest_runs,
    refresh_device_session,
    register_user,
    require_role,
    revoke_device_session,
    verify_access_token,
    verify_security_audit_chain,
)
from audioverse.cms import (
    CMSError,
    accept_role_invitation,
    create_cms_work,
    create_role_invitation,
    creator_dashboard_stats,
    list_cms_publish_audit,
    list_public_cms_works,
    publish_edition,
    report_content,
    review_edition_moderation,
    review_edition_rights,
    rollback_work_edition,
    save_draft_edition,
    submit_edition_for_review,
    unpublish_work,
    upload_studio_audio,
)
from audioverse.content import (
    assert_permission,
    read_json,
    validate_rights_manifest,
    validate_story,
)
from audioverse.engine import InvalidChoice
from audioverse.media import (
    MediaAccessError,
    authorize_playback,
    create_offline_lease,
    deliver_signed_media,
    invalidate_media_cache,
    sync_media_registry,
    validate_offline_lease,
)
from audioverse.narrative_ai import (
    DeterministicMockAdapter,
    DisabledExternalLLMAdapter,
    GenerationBudget,
    NarrativeGateway,
    NarrativeGatewayError,
    list_run_drafts,
    outcome_to_dict,
)
from audioverse.rights import RightsViolationError, renewal_warning_level
from audioverse.settings import Settings
from audioverse.storage import (
    ReplayConflict,
    RunNotFound,
    TamperDetectedError,
    VersionConflict,
    choose,
    create_run,
    event_history,
    get_library_items,
    get_run,
    init_db,
    list_continue_listening,
    restore_run_from_events,
    set_library_follow,
    update_playback_progress,
)
from audioverse.telemetry import (
    TelemetryGuardrailError,
    compute_ops_dashboard,
    debit_ai_cost_ledger,
    is_kill_switch_active,
    record_telemetry_event,
    reset_provider_circuit,
    set_analytics_opt_out,
    set_kill_switch,
)
from audioverse.tts import (
    DisabledCloudTTSAdapter,
    FptAiSimulatedAdapter,
    GoogleChirpSimulatedAdapter,
    TTSPipeline,
    TTSPipelineError,
    TTSRequest,
    benchmark_tts_candidates,
    resolve_prerendered_clip,
    validate_voice_clone_sample,
)
from audioverse.versioning import (
    VersioningError,
    apply_passive_next,
    fork_run_at_version,
    list_work_editions,
    migrate_run_edition,
    validate_branching_graph,
)


class NewRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    story_id: str


class ChoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choice_id: str = Field(min_length=1, max_length=128)
    expected_version: int = Field(ge=0)
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


class RegisterBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="default-device", min_length=1, max_length=128)


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    device_name: str = Field(default="default-device", min_length=1, max_length=128)


class RefreshBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(min_length=1, max_length=128)
    refresh_token: str = Field(min_length=16, max_length=256)


class MigrateGuestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    guest_actor: str = Field(min_length=4, max_length=64, pattern=r"^[a-zA-Z0-9_-]{4,64}$")


class PlaybackAuthorizeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=1, max_length=128)
    scene_id: str = Field(min_length=1, max_length=128)
    edition_id: str | None = Field(default=None, min_length=1, max_length=128)
    action: Literal["stream", "offline"] = "stream"
    territory: str = Field(default="VN", min_length=2, max_length=32)
    ttl_seconds: int = Field(default=300, ge=1, le=900)


class ProgressBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_id: str = Field(min_length=1, max_length=128)
    position_ms: int = Field(ge=0, le=86_400_000)
    playback_speed: float = Field(default=1.0, ge=0.8, le=2.0)


class LibraryFollowBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    followed: bool = True


class OfflineLeaseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=1, max_length=128)
    scene_id: str = Field(min_length=1, max_length=128)
    edition_id: str | None = Field(default=None, min_length=1, max_length=128)
    territory: str = Field(default="VN", min_length=2, max_length=32)
    lease_hours: int = Field(default=48, ge=1, le=720)
    max_quota_bytes: int = Field(default=50 * 1024 * 1024, ge=1024, le=500 * 1024 * 1024)


class NarrativeDraftBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    user_intent: str | None = Field(default=None, max_length=500)
    provider: Literal["mock", "remote"] = "mock"
    territory: str = Field(default="VN", min_length=2, max_length=32)
    allowed_age_rating: Literal["all", "12+", "16+", "18+"] = "16+"


class TTSSynthesizeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=1, max_length=128)
    scene_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=5, max_length=4000)
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    locale: str = Field(default="vi-VN", min_length=2, max_length=16)
    voice_id: str = Field(default="vi-narrator-neutral-1", min_length=2, max_length=64)
    speed: float = Field(default=1.0, ge=0.8, le=2.0)
    cache_scope: Literal["shared_prerender", "private_actor"] = "private_actor"
    preferred_provider: Literal["fpt-ai-pro-sim", "google-chirp-hd-sim", "remote"] | None = None
    max_cost_usd: float = Field(default=0.02, gt=0.0, le=1.0)
    territory: str = Field(default="VN", min_length=2, max_length=32)


class VoiceCloneValidateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    voice_owner_id: str = Field(min_length=2, max_length=128)
    consent_record_sha256: str | None = Field(default=None, max_length=64)
    explicit_signed_consent: bool = False
    territory: str = Field(default="VN", min_length=2, max_length=32)


class CMSInviteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254)
    target_role: Literal["creator", "legal_reviewer", "rights_officer", "compliance_admin"]


class CMSAcceptInviteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invite_token: str = Field(min_length=12, max_length=256)


class CMSCreateWorkBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    genre: str = Field(min_length=2, max_length=100)
    locale: str = Field(default="vi-VN", min_length=2, max_length=16)
    mode: Literal["fixed", "interactive"] = "interactive"
    age_rating: Literal["all", "12+", "16+", "18+"] = "16+"


class CMSSaveEditionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    story: dict


class CMSUploadAudioBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=3, max_length=64)
    edition_id: str = Field(min_length=3, max_length=128)
    scene_id: str = Field(min_length=1, max_length=64)
    filename: str = Field(min_length=3, max_length=128)
    audio_base64: str = Field(min_length=16)
    transcript: str = Field(min_length=1, max_length=8000)
    mime_type: str = Field(default="audio/mpeg", min_length=5, max_length=64)


class CMSSubmitReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rights_grant_id: str = Field(min_length=3, max_length=128)
    rights_evidence_sha256: str = Field(min_length=64, max_length=64)
    source_url: str | None = Field(default=None, max_length=500)


class CMSRightsReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approved: bool
    note: str = Field(default="", max_length=500)


class CMSModerationReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approved: bool
    age_rating: Literal["all", "12+", "16+", "18+"] = "16+"
    note: str = Field(default="", max_length=500)


class CMSPublishBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scheduled_publish_at: str | None = Field(default=None, max_length=64)


class CMSRollbackBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_edition_id: str = Field(min_length=3, max_length=128)
    reason: str = Field(default="rollback", max_length=300)


class ContentReportBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_id: str = Field(min_length=1, max_length=128)
    edition_id: str | None = Field(default=None, max_length=128)
    category: Literal["audio_broken", "rights_claim", "unsafe_content", "other"]
    reason: str = Field(min_length=5, max_length=1000)


class ValidateGraphBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    story: dict


class PassiveNextBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0)
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


class ForkRunBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=0)


class MigrateEditionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_edition_id: str = Field(min_length=3, max_length=128)
    scene_mapping: dict[str, str] = Field(default_factory=dict)


class AnalyticsPrivacyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analytics_opt_out: bool


class TelemetryEventBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: str = Field(min_length=2, max_length=64)
    platform: Literal["android", "ios", "web", "backend"] = "android"
    app_version: str = Field(default="0.1.0", min_length=1, max_length=32)
    work_id: str | None = Field(default=None, max_length=128)
    edition_id: str | None = Field(default=None, max_length=128)
    scene_id: str | None = Field(default=None, max_length=128)
    network_class: Literal["wifi", "4g", "3g", "offline"] | None = None
    properties: dict = Field(default_factory=dict)


class CostDebitBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    provider: str = Field(min_length=2, max_length=64)
    model_version: str = Field(min_length=1, max_length=64)
    operation: Literal["narrative_llm", "tts_synthesis"]
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    tts_characters: int = Field(default=0, ge=0)
    gpu_seconds: float = Field(default=0.0, ge=0.0)
    latency_ms: int = Field(default=0, ge=0)
    status: Literal["completed", "failed", "fallback"] = "completed"
    user_segment: Literal["free", "trial", "premium", "staff"] = "free"
    run_id: str | None = Field(default=None, max_length=128)
    actor_cap_usd: float = Field(default=0.50, gt=0.0, le=100.0)
    global_cap_usd: float = Field(default=50.0, gt=0.0, le=10000.0)


class KillSwitchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    reason: str = Field(default="", max_length=300)


class AudiobookDivergeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chapter_id: str = Field(min_length=1, max_length=64)
    position_ms: int = Field(ge=0, le=86_400_000)
    user_prompt: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    parent_divergence_id: str | None = Field(default=None, max_length=64)
    use_live_llm: bool = True
    territory: str = Field(default="VN", min_length=2, max_length=32)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()
    if cfg.env != "demo":
        raise RuntimeError("This starter must not run outside demo mode")
    story = read_json(cfg.content_path)
    license_info = read_json(cfg.license_path)
    validate_story(story)
    if story["license_id"] != license_info["id"]:
        raise RuntimeError("Story license mismatch")
    manifest = validate_rights_manifest(license_info, story=story, media_dir=cfg.media_path)
    story["edition_id"] = manifest.grant.edition_id
    assert_permission(manifest, "stream")
    assert_permission(manifest, "derivative")

    audiobook_bundle = validate_audiobook_bundle(
        cfg.audiobook_path,
        cfg.audiobook_license_path,
        cfg.audiobook_media_path,
    )
    audiobook = audiobook_bundle.book
    audiobook_manifest = audiobook_bundle.manifest

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(cfg.db_path, initial_story=story)
        sync_media_registry(cfg.db_path, manifest, cfg.media_path)
        yield

    app = FastAPI(title="AudioVerse — Local Demo API", version="0.1.0", lifespan=lifespan)
    # Localhost-only CORS so Flutter Web preview (port 8766) can call local FastAPI (port 8765).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:8765",
            "http://localhost:8765",
            "http://127.0.0.1:8766",
            "http://localhost:8766",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Demo-Actor", "Range"],
    )

    def resolve_principal(
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
        *,
        require_token: bool = False,
    ) -> Principal:
        if authorization is not None:
            if not authorization.startswith("Bearer "):
                raise HTTPException(
                    401,
                    {"code": "AUTH_INVALID_HEADER", "message": "Expected Bearer token"},
                )
            raw_token = authorization.removeprefix("Bearer ").strip()
            try:
                return verify_access_token(
                    cfg.db_path,
                    secret=cfg.auth_secret,
                    token=raw_token,
                )
            except AuthError as exc:
                raise HTTPException(
                    401, {"code": exc.code, "message": exc.message}
                ) from None

        if require_token or not cfg.allow_demo_header:
            raise HTTPException(
                401,
                {"code": "AUTH_REQUIRED", "message": "Bearer authentication required"},
            )
        if not re.fullmatch(r"[a-zA-Z0-9_-]{4,64}", x_demo_actor):
            raise HTTPException(400, "Demo actor must be 4–64 safe characters")
        return Principal(actor_id=x_demo_actor, role="listener", authenticated=False)

    def enforce_right(action: str, scene_id: str | None = None) -> None:
        try:
            assert_permission(manifest, action, scene_id=scene_id)
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None

    @app.get("/healthz")
    def health():
        ai_mode = (
            "enabled-gemini"
            if (cfg.ai_enabled and cfg.gemini_api_key)
            else ("enabled-mock" if cfg.ai_enabled else "disabled")
        )
        return {
            "status": "ok",
            "environment": "demo",
            "ai": ai_mode,
            "billing": "disabled",
        }

    # --- Catalog & Rights (Anonymous browse permitted per ACC-01) ---

    @app.get("/api/v1/catalog")
    def catalog():
        cot = manifest.grant.chain_of_title
        ab_cot = audiobook_manifest.grant.chain_of_title
        return [
            {
                "id": story["id"],
                "edition_id": manifest.grant.edition_id,
                "title": story["title"],
                "description": story["description"],
                "genre": story["genre"],
                "locale": "vi-VN",
                "mode": "interactive",
                "supports_pause_diverge": False,
                "chapters_count": 0,
                "demo": True,
                "licensed": True,
                "attribution": cot.attribution_text,
                "voice_label": cot.voice_label,
                "rights_grant_id": manifest.grant.grant_id,
                "rights_grant_version": manifest.grant.version,
            },
            {
                "id": audiobook["id"],
                "edition_id": audiobook_manifest.grant.edition_id,
                "title": audiobook["title"],
                "description": audiobook["description"],
                "genre": audiobook["genre"],
                "locale": audiobook.get("locale", "vi-VN"),
                "mode": "audiobook",
                "supports_pause_diverge": True,
                "chapters_count": len(audiobook.get("chapters", [])),
                "demo": True,
                "licensed": True,
                "attribution": ab_cot.attribution_text,
                "voice_label": ab_cot.voice_label,
                "rights_grant_id": audiobook_manifest.grant.grant_id,
                "rights_grant_version": audiobook_manifest.grant.version,
            },
        ]

    @app.get("/api/v1/works/{story_id}")
    def work(story_id: str):
        for item in catalog():
            if item["id"] == story_id:
                return item
        raise HTTPException(404, "Work not found")

    @app.get("/api/v1/works/{story_id}/editions")
    def work_editions(story_id: str):
        editions = list_work_editions(cfg.db_path, story_id)
        if not editions and story_id not in {story["id"], audiobook["id"]}:
            raise HTTPException(404, "Work not found")
        return editions

    @app.get("/api/v1/works/{story_id}/rights")
    def work_rights(story_id: str):
        if story_id == story["id"]:
            target_manifest = manifest
        elif story_id == audiobook["id"]:
            target_manifest = audiobook_manifest
        else:
            raise HTTPException(404, "Work not found")
        g = target_manifest.grant
        return {
            "grant_id": g.grant_id,
            "version": g.version,
            "work_id": g.work_id,
            "edition_id": g.edition_id,
            "source_type": g.source_type,
            "state": g.state,
            "verified_for_demo": g.verified_for_demo,
            "production_approval": g.production_approval,
            "granted_actions": g.granted_actions,
            "denied_actions": g.denied_actions,
            "territories": g.territories,
            "languages": g.languages,
            "valid_from": g.valid_from.isoformat(),
            "expires_at": g.expires_at.isoformat() if g.expires_at else None,
            "renewal_warning": renewal_warning_level(g),
            "takedown_active": g.takedown_active,
            "dispute_active": g.dispute_active,
            "attribution": g.chain_of_title.attribution_text,
            "voice_label": g.chain_of_title.voice_label,
            "reviewer_id": g.reviewer_id,
            "evidence_version": g.evidence.contract_version,
            "asset_count": len(target_manifest.assets),
        }

    # --- Authentication, Device Sessions, Migration, Export/Delete (T003) ---

    @app.post("/api/v1/auth/register", status_code=201)
    def auth_register(body: RegisterBody):
        try:
            return register_user(
                cfg.db_path,
                secret=cfg.auth_secret,
                email=body.email,
                password=body.password,
                display_name=body.display_name,
                device_name=body.device_name,
                role="listener",
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/api/v1/auth/login")
    def auth_login(body: LoginBody):
        try:
            return login_user(
                cfg.db_path,
                secret=cfg.auth_secret,
                email=body.email,
                password=body.password,
                device_name=body.device_name,
            )
        except AuthError as exc:
            raise HTTPException(401, {"code": exc.code, "message": exc.message}) from None

    @app.post("/api/v1/auth/refresh")
    def auth_refresh(body: RefreshBody):
        try:
            return refresh_device_session(
                cfg.db_path,
                secret=cfg.auth_secret,
                session_id=body.session_id,
                refresh_token=body.refresh_token,
            )
        except AuthError as exc:
            raise HTTPException(401, {"code": exc.code, "message": exc.message}) from None

    @app.post("/api/v1/auth/logout")
    def auth_logout(authorization: Annotated[str | None, Header()] = None):
        principal = resolve_principal(authorization, require_token=True)
        assert principal.session_id is not None
        revoke_device_session(
            cfg.db_path,
            user_id=principal.actor_id,
            session_id=principal.session_id,
        )
        return {"status": "revoked", "session_id": principal.session_id}

    @app.get("/api/v1/me/devices")
    def me_devices(authorization: Annotated[str | None, Header()] = None):
        principal = resolve_principal(authorization, require_token=True)
        return list_device_sessions(cfg.db_path, user_id=principal.actor_id)

    @app.delete("/api/v1/me/devices/{session_id}")
    def me_revoke_device(
        session_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        ok = revoke_device_session(
            cfg.db_path,
            user_id=principal.actor_id,
            session_id=session_id,
        )
        if not ok:
            raise HTTPException(404, "Session not found")
        return {"status": "revoked", "session_id": session_id}

    @app.post("/api/v1/me/migrate-guest")
    def me_migrate_guest(
        body: MigrateGuestBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return migrate_guest_runs(
                cfg.db_path,
                guest_actor=body.guest_actor,
                target_user_id=principal.actor_id,
            )
        except ForbiddenError as exc:
            raise HTTPException(409, {"code": exc.code, "message": exc.message}) from None

    @app.get("/api/v1/me/export")
    def me_export(authorization: Annotated[str | None, Header()] = None):
        principal = resolve_principal(authorization, require_token=True)
        return export_user_data(cfg.db_path, user_id=principal.actor_id)

    @app.delete("/api/v1/me")
    def me_delete(authorization: Annotated[str | None, Header()] = None):
        principal = resolve_principal(authorization, require_token=True)
        return delete_user_account(cfg.db_path, user_id=principal.actor_id)

    @app.get("/api/v1/admin/security-audit")
    def admin_security_audit(authorization: Annotated[str | None, Header()] = None):
        principal = resolve_principal(authorization, require_token=True)
        try:
            require_role(
                cfg.db_path,
                principal,
                STAFF_REVIEWER_ROLES,
                action="READ_SECURITY_AUDIT",
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        return {
            "chain_valid": verify_security_audit_chain(cfg.db_path),
            "actor_id": principal.actor_id,
            "role": principal.role,
        }

    # --- Authenticated Media Streaming & Signed Delivery (T004) ---

    @app.post("/api/v1/playback/authorize")
    def playback_authorize(
        body: PlaybackAuthorizeBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return authorize_playback(
                cfg.db_path,
                secret=cfg.auth_secret,
                manifest=manifest,
                principal=principal,
                work_id=body.work_id,
                scene_id=body.scene_id,
                action=body.action,
                edition_id=body.edition_id,
                territory=body.territory,
                ttl_seconds=body.ttl_seconds,
                require_entitlement=cfg.require_entitlement,
            )
        except MediaAccessError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/media/{asset_id}")
    def serve_signed_media(
        asset_id: str,
        token: Annotated[str, Query(min_length=16)],
        range_hdr: Annotated[str | None, Header(alias="Range")] = None,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str | None, Header()] = None,
    ):
        caller_actor: str | None = None
        if authorization is not None or x_demo_actor is not None:
            principal = resolve_principal(
                authorization, x_demo_actor or "demo-local"
            )
            caller_actor = principal.actor_id

        try:
            result = deliver_signed_media(
                cfg.db_path,
                secret=cfg.auth_secret,
                manifest=manifest,
                media_dir=cfg.media_path,
                asset_id=asset_id,
                token=token,
                caller_actor_id=caller_actor,
                range_header=range_hdr,
                require_entitlement=cfg.require_entitlement,
            )
        except MediaAccessError as exc:
            raise HTTPException(
                exc.status_code,
                {"code": exc.code, "message": exc.message},
                headers={"Cache-Control": "no-store"},
            ) from None

        return Response(
            content=result.data,
            status_code=result.status_code,
            media_type=result.content_type,
            headers=result.headers,
        )

    @app.post("/api/v1/admin/media/{asset_id}/invalidate")
    def admin_invalidate_media(
        asset_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            require_role(
                cfg.db_path,
                principal,
                STAFF_REVIEWER_ROLES,
                action="INVALIDATE_MEDIA_CACHE",
                target_id=asset_id,
            )
            new_epoch = invalidate_media_cache(cfg.db_path, asset_id=asset_id)
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except MediaAccessError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None
        return {"asset_id": asset_id, "cache_epoch": new_epoch, "status": "invalidated"}

    # --- Player Lifecycle, Library Follow, Progress Resume & Offline Leases (T005) ---

    @app.post("/api/v1/me/library/{work_id}")
    def me_follow_work(
        work_id: str,
        body: LibraryFollowBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        if work_id not in {story["id"], audiobook["id"]}:
            raise HTTPException(404, "Work not found")
        return set_library_follow(
            cfg.db_path,
            principal.actor_id,
            work_id,
            body.followed,
        )

    @app.get("/api/v1/me/library")
    def me_library(
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        return get_library_items(cfg.db_path, principal.actor_id)

    @app.get("/api/v1/me/continue-listening")
    def me_continue_listening(
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        return list_continue_listening(cfg.db_path, story, principal.actor_id)

    @app.post("/api/v1/runs/{run_id}/progress")
    def save_run_progress(
        run_id: str,
        body: ProgressBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return update_playback_progress(
                cfg.db_path,
                story,
                principal.actor_id,
                run_id,
                scene_id=body.scene_id,
                position_ms=body.position_ms,
                playback_speed=body.playback_speed,
            )
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except VersionConflict as exc:
            raise HTTPException(409, str(exc)) from None

    @app.post("/api/v1/downloads/leases", status_code=201)
    def issue_offline_lease(
        body: OfflineLeaseBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return create_offline_lease(
                cfg.db_path,
                secret=cfg.auth_secret,
                manifest=manifest,
                story=story,
                principal=principal,
                work_id=body.work_id,
                scene_id=body.scene_id,
                edition_id=body.edition_id,
                territory=body.territory,
                lease_hours=body.lease_hours,
                max_quota_bytes=body.max_quota_bytes,
                require_entitlement=cfg.require_entitlement,
            )
        except MediaAccessError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/downloads/leases/{lease_id}/validate")
    def check_offline_lease(
        lease_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return validate_offline_lease(
                cfg.db_path,
                manifest=manifest,
                principal=principal,
                lease_id=lease_id,
            )
        except MediaAccessError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    # --- Story Runs & Choices (Scoped per authenticated user or demo actor) ---

    @app.post("/api/v1/runs", status_code=201)
    def new_run(
        body: NewRun,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        if body.story_id != story["id"]:
            raise HTTPException(404, "Story not found")
        enforce_right("derivative")
        return create_run(
            cfg.db_path,
            story,
            principal.actor_id,
            edition_id=manifest.grant.edition_id,
        )

    @app.get("/api/v1/runs/{run_id}")
    def run(
        run_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return get_run(cfg.db_path, story, principal.actor_id, run_id)
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None

    @app.post("/api/v1/runs/{run_id}/choices")
    def select_choice(
        run_id: str,
        body: ChoiceBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        enforce_right("derivative")
        try:
            return choose(
                cfg.db_path,
                story,
                principal.actor_id,
                run_id,
                body.choice_id,
                body.expected_version,
                body.idempotency_key,
            )
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except InvalidChoice as exc:
            raise HTTPException(422, str(exc)) from None
        except (VersionConflict, ReplayConflict) as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/v1/runs/{run_id}/events")
    def events(
        run_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return event_history(cfg.db_path, principal.actor_id, run_id)
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None

    @app.post("/api/v1/runs/{run_id}/restore")
    def restore_run(
        run_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return restore_run_from_events(cfg.db_path, story, principal.actor_id, run_id)
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except TamperDetectedError as exc:
            raise HTTPException(409, str(exc)) from None

    # --- Story Versioning, Graph Validator, Passive Default & Run Forks (T009) ---

    @app.post("/api/v1/studio/validate-graph")
    def studio_validate_graph(body: ValidateGraphBody):
        try:
            rep = validate_branching_graph(body.story)
        except VersioningError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message, "details": exc.details}
            ) from None
        return {
            "valid": rep.valid,
            "graph_schema_version": rep.graph_schema_version,
            "scene_count": rep.scene_count,
            "reachable_scenes": list(rep.reachable_scenes),
            "unreachable_scenes": list(rep.unreachable_scenes),
            "endings": list(rep.endings),
            "dead_end_cycles": list(rep.dead_end_cycles),
            "unsatisfiable_choices": list(rep.unsatisfiable_choices),
            "meaningful_consequence_edges": rep.meaningful_consequence_edges,
            "passive_default_path": list(rep.passive_default_path),
            "errors": list(rep.errors),
        }

    @app.post("/api/v1/runs/{run_id}/passive-next")
    def run_passive_next(
        run_id: str,
        body: PassiveNextBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        enforce_right("derivative")
        try:
            return apply_passive_next(
                cfg.db_path,
                story,
                principal.actor_id,
                run_id,
                expected_version=body.expected_version,
                idempotency_key=body.idempotency_key,
            )
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except (VersionConflict, ReplayConflict) as exc:
            raise HTTPException(409, str(exc)) from None
        except VersioningError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/runs/{run_id}/fork", status_code=201)
    def run_fork(
        run_id: str,
        body: ForkRunBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        enforce_right("derivative")
        try:
            return fork_run_at_version(
                cfg.db_path,
                story,
                principal.actor_id,
                run_id,
                target_version=body.target_version,
            )
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except VersioningError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/runs/{run_id}/migrate-edition")
    def run_migrate_edition(
        run_id: str,
        body: MigrateEditionBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return migrate_run_edition(
                cfg.db_path,
                principal.actor_id,
                run_id,
                target_edition_id=body.target_edition_id,
                scene_mapping=body.scene_mapping,
            )
        except RunNotFound:
            raise HTTPException(404, "Run not found") from None
        except VersioningError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    # --- Narrative AI Provider Gateway & Non-Canonical Drafts (T006) ---

    @app.post("/api/v1/runs/{run_id}/narrative-draft", status_code=201)
    def generate_narrative_draft(
        run_id: str,
        body: NarrativeDraftBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        if is_kill_switch_active(cfg.db_path, "remote_generation_kill"):
            raise HTTPException(
                503,
                {
                    "code": "FEATURE_KILL_SWITCH_ACTIVE",
                    "message": "Narrative generation halted by remote kill switch",
                },
            )
        adapter = (
            DisabledExternalLLMAdapter()
            if body.provider == "remote"
            else DeterministicMockAdapter()
        )
        gateway = NarrativeGateway(
            adapters=[adapter],
            budget=GenerationBudget(
                max_cost_usd_per_run=cfg.ai_max_cost_usd_per_run,
                max_retries=cfg.ai_max_retries,
            ),
        )
        try:
            outcome = gateway.generate_draft(
                cfg.db_path,
                manifest=manifest,
                story=story,
                actor_id=principal.actor_id,
                run_id=run_id,
                idempotency_key=body.idempotency_key,
                ai_enabled=cfg.ai_enabled,
                user_intent=body.user_intent,
                territory=body.territory,
                allowed_age_rating=body.allowed_age_rating,
            )
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except NarrativeGatewayError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None
        return outcome_to_dict(outcome)

    @app.get("/api/v1/runs/{run_id}/narrative-drafts")
    def run_narrative_drafts(
        run_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return list_run_drafts(cfg.db_path, principal.actor_id, run_id)
        except NarrativeGatewayError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    # --- TTS Provider Pipeline, Pre-Render Resolution, Cache & Benchmark (T007) ---

    @app.post("/api/v1/tts/synthesize", status_code=201)
    def tts_synthesize(
        body: TTSSynthesizeBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        if is_kill_switch_active(cfg.db_path, "remote_generation_kill"):
            raise HTTPException(
                503,
                {
                    "code": "FEATURE_KILL_SWITCH_ACTIVE",
                    "message": "TTS synthesis halted by remote kill switch",
                },
            )
        if body.work_id != story["id"]:
            raise HTTPException(404, "Work not found")
        if body.preferred_provider == "remote":
            pipeline = TTSPipeline(candidates=[DisabledCloudTTSAdapter()])
        else:
            pipeline = TTSPipeline(
                candidates=[FptAiSimulatedAdapter(), GoogleChirpSimulatedAdapter()]
            )
        req = TTSRequest(
            text=body.text,
            work_id=body.work_id,
            edition_id=manifest.grant.edition_id,
            scene_id=body.scene_id,
            idempotency_key=body.idempotency_key,
            locale=body.locale,
            voice_id=body.voice_id,
            speed=body.speed,
            cache_scope=body.cache_scope,
            owner_actor_id=principal.actor_id,
            preferred_provider=body.preferred_provider,
            max_cost_usd=body.max_cost_usd,
            territory=body.territory,
        )
        try:
            return pipeline.synthesize(cfg.db_path, manifest=manifest, req=req)
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except TTSPipelineError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/tts/prerendered/{scene_id}")
    def tts_prerendered(scene_id: str, territory: str = "VN"):
        try:
            clip = resolve_prerendered_clip(
                manifest, cfg.media_path, scene_id, territory=territory
            )
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except TTSPipelineError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None
        if clip is None:
            raise HTTPException(404, "Pre-rendered clip not found")
        return clip

    @app.get("/api/v1/tts/benchmark")
    def tts_benchmark():
        paragraphs = [scene["text"] for scene in story["scenes"].values()]
        return benchmark_tts_candidates(paragraphs)

    @app.post("/api/v1/tts/voice-clone/validate")
    def tts_voice_clone_validate(
        body: VoiceCloneValidateBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        _ = resolve_principal(authorization, x_demo_actor)
        try:
            return validate_voice_clone_sample(
                manifest,
                voice_owner_id=body.voice_owner_id,
                consent_record_sha256=body.consent_record_sha256,
                explicit_signed_consent=body.explicit_signed_consent,
                territory=body.territory,
            )
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None

    # --- Authoring CMS, Quarantine Upload & Maker-Checker Publishing Gate (T008) ---

    @app.post("/api/v1/studio/invitations", status_code=201)
    def studio_create_invitation(
        body: CMSInviteBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return create_role_invitation(
                cfg.db_path,
                issuer=principal,
                email=body.email,
                target_role=body.target_role,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/invitations/accept")
    def studio_accept_invitation(
        body: CMSAcceptInviteBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return accept_role_invitation(
                cfg.db_path, principal=principal, invite_token=body.invite_token
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/works", status_code=201)
    def studio_create_work(
        body: CMSCreateWorkBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return create_cms_work(
                cfg.db_path,
                creator=principal,
                work_id=body.work_id,
                title=body.title,
                description=body.description,
                genre=body.genre,
                locale=body.locale,
                mode=body.mode,
                age_rating=body.age_rating,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/works/{work_id}/editions", status_code=201)
    def studio_save_edition(
        work_id: str,
        body: CMSSaveEditionBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return save_draft_edition(
                cfg.db_path, author=principal, work_id=work_id, story=body.story
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/uploads", status_code=201)
    def studio_upload_audio(
        body: CMSUploadAudioBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return upload_studio_audio(
                cfg.db_path,
                uploader=principal,
                work_id=body.work_id,
                edition_id=body.edition_id,
                scene_id=body.scene_id,
                filename=body.filename,
                audio_base64=body.audio_base64,
                transcript=body.transcript,
                mime_type=body.mime_type,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/editions/{edition_id}/submit-review")
    def studio_submit_review(
        edition_id: str,
        body: CMSSubmitReviewBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return submit_edition_for_review(
                cfg.db_path,
                author=principal,
                edition_id=edition_id,
                rights_grant_id=body.rights_grant_id,
                rights_evidence_sha256=body.rights_evidence_sha256,
                source_url=body.source_url,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/editions/{edition_id}/review-rights")
    def studio_review_rights(
        edition_id: str,
        body: CMSRightsReviewBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return review_edition_rights(
                cfg.db_path,
                reviewer=principal,
                edition_id=edition_id,
                approved=body.approved,
                note=body.note,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/editions/{edition_id}/review-moderation")
    def studio_review_moderation(
        edition_id: str,
        body: CMSModerationReviewBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return review_edition_moderation(
                cfg.db_path,
                reviewer=principal,
                edition_id=edition_id,
                approved=body.approved,
                age_rating=body.age_rating,
                note=body.note,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/editions/{edition_id}/publish")
    def studio_publish_edition(
        edition_id: str,
        body: CMSPublishBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return publish_edition(
                cfg.db_path,
                publisher=principal,
                edition_id=edition_id,
                scheduled_publish_at=body.scheduled_publish_at,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/works/{work_id}/unpublish")
    def studio_unpublish_work(
        work_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return unpublish_work(cfg.db_path, staff=principal, work_id=work_id)
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/studio/works/{work_id}/rollback")
    def studio_rollback_work(
        work_id: str,
        body: CMSRollbackBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return rollback_work_edition(
                cfg.db_path,
                staff=principal,
                work_id=work_id,
                target_edition_id=body.target_edition_id,
                reason=body.reason,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/studio/published-works")
    def studio_public_works():
        return list_public_cms_works(cfg.db_path)

    @app.get("/api/v1/studio/works/{work_id}/dashboard")
    def studio_creator_dashboard(
        work_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return creator_dashboard_stats(
                cfg.db_path, principal=principal, work_id=work_id
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        except CMSError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/studio/works/{work_id}/audit")
    def studio_work_audit(
        work_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return list_cms_publish_audit(cfg.db_path, staff=principal, work_id=work_id)
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None

    @app.post("/api/v1/reports", status_code=201)
    def submit_content_report(
        body: ContentReportBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        return report_content(
            cfg.db_path,
            reporter=principal,
            work_id=body.work_id,
            edition_id=body.edition_id,
            category=body.category,
            reason=body.reason,
        )

    # --- Telemetry, AI Cost Ledger, Circuit Breakers & Kill Switches (T010) ---

    @app.put("/api/v1/me/privacy/analytics")
    def update_analytics_privacy(
        body: AnalyticsPrivacyBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        return set_analytics_opt_out(cfg.db_path, principal.actor_id, body.analytics_opt_out)

    @app.post("/api/v1/telemetry/events", status_code=201)
    def ingest_telemetry_event(
        body: TelemetryEventBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return record_telemetry_event(
                cfg.db_path,
                actor_id=principal.actor_id,
                event_type=body.event_type,
                platform=body.platform,
                app_version=body.app_version,
                work_id=body.work_id,
                edition_id=body.edition_id,
                scene_id=body.scene_id,
                network_class=body.network_class,
                properties=body.properties,
            )
        except TelemetryGuardrailError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/ops/cost-ledger/debit", status_code=201)
    def ops_debit_cost(
        body: CostDebitBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return debit_ai_cost_ledger(
                cfg.db_path,
                idempotency_key=body.idempotency_key,
                actor_id=principal.actor_id,
                provider=body.provider,
                model_version=body.model_version,
                operation=body.operation,
                input_tokens=body.input_tokens,
                output_tokens=body.output_tokens,
                tts_characters=body.tts_characters,
                gpu_seconds=body.gpu_seconds,
                latency_ms=body.latency_ms,
                status=body.status,
                user_segment=body.user_segment,
                run_id=body.run_id,
                actor_cap_usd=body.actor_cap_usd,
                global_cap_usd=body.global_cap_usd,
            )
        except TelemetryGuardrailError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.post("/api/v1/admin/kill-switches/{switch_key}")
    def admin_toggle_kill_switch(
        switch_key: str,
        body: KillSwitchBody,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return set_kill_switch(
                cfg.db_path,
                staff=principal,
                key=switch_key,
                enabled=body.enabled,
                reason=body.reason,
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None

    @app.post("/api/v1/admin/circuit-breakers/{provider}/reset")
    def admin_reset_circuit_breaker(
        provider: str,
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            return reset_provider_circuit(cfg.db_path, staff=principal, provider=provider)
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None

    @app.get("/api/v1/admin/ops/dashboard")
    def admin_ops_dashboard(
        baseline_hourly_usd: float = Query(default=0.01, gt=0.0),
        error_rate_threshold: float = Query(default=0.05, ge=0.0, le=1.0),
        authorization: Annotated[str | None, Header()] = None,
    ):
        principal = resolve_principal(authorization, require_token=True)
        try:
            require_role(
                cfg.db_path,
                principal,
                STAFF_REVIEWER_ROLES,
                action="OPS_READ_DASHBOARD",
            )
        except ForbiddenError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.message}) from None
        return compute_ops_dashboard(
            cfg.db_path,
            baseline_hourly_usd=baseline_hourly_usd,
            error_rate_threshold=error_rate_threshold,
        )

    # --- Chaptered Audiobook & Pause-and-Diverge AI (T010C) ---

    @app.get("/api/v1/audiobooks/{work_id}")
    def get_audiobook_detail(work_id: str):
        if work_id != audiobook["id"]:
            raise HTTPException(404, "Audiobook not found")
        ab_cot = audiobook_manifest.grant.chain_of_title
        live_gemini_ready = bool(cfg.ai_enabled and cfg.gemini_api_key)
        chapters_out = []
        for ch in audiobook["chapters"]:
            chapters_out.append(
                {
                    "id": ch["id"],
                    "index": ch["index"],
                    "title": ch["title"],
                    "summary": ch["summary"],
                    "duration_ms": ch["duration_ms"],
                    "audio_url": f"/api/v1/audiobooks/{work_id}/chapters/{ch['id']}/audio",
                    "transcript_segments": ch.get("transcript_segments", []),
                }
            )
        return {
            "id": audiobook["id"],
            "edition_id": audiobook_manifest.grant.edition_id,
            "title": audiobook["title"],
            "author": audiobook.get("author", ""),
            "genre": audiobook["genre"],
            "description": audiobook["description"],
            "locale": audiobook.get("locale", "vi-VN"),
            "mode": "audiobook",
            "supports_pause_diverge": True,
            "attribution": ab_cot.attribution_text,
            "voice_label": ab_cot.voice_label,
            "world_bible": {
                "setting": audiobook.get("world_bible", {}).get("setting", ""),
                "tone": audiobook.get("world_bible", {}).get("tone", ""),
                "rules": audiobook.get("world_bible", {}).get("rules", []),
                "characters": audiobook.get("world_bible", {}).get("characters", []),
            },
            "suggested_prompts": audiobook.get("suggested_prompts", []),
            "chapters": chapters_out,
            "ai_capabilities": {
                "live_gemini_ready": live_gemini_ready,
                "gemini_model": cfg.gemini_model,
                "local_vi_tts_enabled": cfg.local_vi_tts_enabled,
                "engine_label": (
                    f"Gemini Live ({cfg.gemini_model})"
                    if live_gemini_ready
                    else "Local Contextual AI (đặt GEMINI_API_KEY + AUDIOVERSE_AI_ENABLED=true để bật Gemini Live)"
                ),
            },
        }

    @app.get("/api/v1/audiobooks/{work_id}/chapters/{chapter_id}/audio")
    def stream_audiobook_chapter(
        work_id: str,
        chapter_id: str,
        range_hdr: Annotated[str | None, Header(alias="Range")] = None,
    ):
        if work_id != audiobook["id"]:
            raise HTTPException(404, "Audiobook not found")
        try:
            chapter = get_chapter(audiobook, chapter_id)
            assert_permission(audiobook_manifest, "stream", scene_id=chapter_id)
            wav_path = (audiobook_bundle.media_dir / chapter["audio_relpath"]).resolve()
            data, status_code, headers = serve_wav_range(wav_path, range_header=range_hdr)
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except AudiobookError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None
        return Response(
            content=data,
            status_code=status_code,
            media_type="audio/wav",
            headers=headers,
        )

    @app.post("/api/v1/audiobooks/{work_id}/diverge", status_code=201)
    def post_audiobook_diverge(
        work_id: str,
        body: AudiobookDivergeBody,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        if work_id != audiobook["id"]:
            raise HTTPException(404, "Audiobook not found")
        principal = resolve_principal(authorization, x_demo_actor)
        try:
            return create_audiobook_divergence(
                cfg.db_path,
                bundle=audiobook_bundle,
                actor_id=principal.actor_id,
                chapter_id=body.chapter_id,
                position_ms=body.position_ms,
                user_prompt=body.user_prompt,
                idempotency_key=body.idempotency_key,
                parent_divergence_id=body.parent_divergence_id,
                use_live_llm=body.use_live_llm,
                ai_enabled=cfg.ai_enabled,
                gemini_api_key=cfg.gemini_api_key,
                gemini_model=cfg.gemini_model,
                local_vi_tts_enabled=cfg.local_vi_tts_enabled,
                territory=body.territory,
            )
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except AudiobookError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None

    @app.get("/api/v1/audiobooks/{work_id}/divergences")
    def get_audiobook_divergences(
        work_id: str,
        authorization: Annotated[str | None, Header()] = None,
        x_demo_actor: Annotated[str, Header()] = "demo-local",
    ):
        if work_id != audiobook["id"]:
            raise HTTPException(404, "Audiobook not found")
        principal = resolve_principal(authorization, x_demo_actor)
        return list_audiobook_divergences(
            cfg.db_path,
            actor_id=principal.actor_id,
            work_id=work_id,
        )

    @app.get("/api/v1/audiobooks/{work_id}/divergences/{divergence_id}/audio")
    def stream_divergence_audio(
        work_id: str,
        divergence_id: str,
        range_hdr: Annotated[str | None, Header(alias="Range")] = None,
        authorization: Annotated[str | None, Header()] = None,
    ):
        if work_id != audiobook["id"]:
            raise HTTPException(404, "Audiobook not found")
        actor_filter: str | None = None
        if authorization is not None:
            actor_filter = resolve_principal(authorization, require_token=True).actor_id
        elif not cfg.allow_public_sample_audio:
            raise HTTPException(
                401,
                {"code": "AUTH_REQUIRED", "message": "Bearer authentication required"},
            )
        try:
            assert_permission(audiobook_manifest, "stream")
            wav_path = get_divergence_audio_path(
                cfg.db_path,
                work_id=work_id,
                divergence_id=divergence_id,
                actor_id=actor_filter,
            )
            data, status_code, headers = serve_wav_range(wav_path, range_header=range_hdr)
        except RightsViolationError as exc:
            raise HTTPException(403, {"code": exc.code, "message": exc.reason}) from None
        except AudiobookError as exc:
            raise HTTPException(
                exc.status_code, {"code": exc.code, "message": exc.message}
            ) from None
        return Response(
            content=data,
            status_code=status_code,
            media_type="audio/wav",
            headers=headers,
        )

    @app.get("/studio", include_in_schema=False)
    def studio_page():
        file = cfg.web_path / "studio.html"
        return HTMLResponse(file.read_text(encoding="utf-8"))

    @app.get("/api/v1/audio/{scene_id}.mp3")
    def stream_demo(scene_id: str):
        if not cfg.allow_public_sample_audio:
            raise HTTPException(
                403,
                {
                    "code": "PUBLIC_SAMPLE_ROUTE_DISABLED",
                    "message": "Use POST /api/v1/playback/authorize for signed media delivery",
                },
            )
        if scene_id not in story["scenes"]:
            raise HTTPException(404, "Scene not found")
        enforce_right("stream", scene_id=scene_id)
        file = cfg.media_path / f"{scene_id}.mp3"
        if not file.is_file():
            raise HTTPException(404, "Demo audio unavailable; run generate_demo_audio.py")
        return FileResponse(
            file,
            media_type="audio/mpeg",
            filename=f"{scene_id}.mp3",
            content_disposition_type="inline",
            headers={"Cache-Control": "public, max-age=300"},
        )

    @app.get("/", include_in_schema=False)
    def index():
        file = cfg.web_path / "index.html"
        return HTMLResponse(file.read_text(encoding="utf-8"))

    @app.get("/web/{name}", include_in_schema=False)
    def assets(name: str):
        # Strictly allowlisted immutable paths; no generic static directory exposure.
        if name not in {"app.js", "studio.js", "style.css"}:
            raise HTTPException(404, "Asset not found")
        file = cfg.web_path / name
        return FileResponse(
            file,
            media_type="text/javascript" if name.endswith(".js") else "text/css",
        )

    @app.get("/robots.txt", include_in_schema=False)
    def robots():
        return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="16" fill="#0d1220"/>'
            '<circle cx="32" cy="32" r="18" fill="none" stroke="#67d8c4" stroke-width="5"/>'
            '<circle cx="32" cy="32" r="7" fill="#67d8c4"/></svg>'
        )
        return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

    return app


app = create_app()

if __name__ == "__main__":
    import os

    import uvicorn

    uvicorn.run(
        "audioverse.main:app",
        host=os.getenv("AUDIOVERSE_HOST", "127.0.0.1"),
        port=int(os.getenv("AUDIOVERSE_PORT", "8765")),
        reload=False,
    )
