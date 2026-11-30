"""Narrative AI provider adapters, strict schema verifiers, memory retrieval, and safety gates.

Implements T006 (`NAR-02`..`NAR-12`, `SEC-05`, ADR-002, ADR-005, ADR-008):
- AI drafts are strictly non-canonical and NEVER mutate `runs` or `events`.
- External paid inference is disabled by default (`ai_enabled=False`) and zero external
  network calls happen in CI/demo.
- Every generation request enforces `derivative` rights, explicit enable flag, prompt-injection
  boundaries, token/cost budget caps, strict JSON schema + deterministic world-state validation,
  safety moderation, bounded retries, idempotency, and safe authored fallback.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from audioverse.content import assert_permission
from audioverse.engine import visible_scene
from audioverse.rights import RightsGrant, RightsManifest

PROMPT_VERSION = "av-narrative-v1.0.0"

ALLOWED_AGE_RATINGS = frozenset({"all", "12+", "16+", "18+"})
DEFAULT_ALLOWED_AGE_TAGS = frozenset(
    {"suspense", "mystery", "investigation", "mild_tension", "atmosphere"}
)
BLOCKED_AGE_TAGS = frozenset(
    {"explicit_sexual", "graphic_violence", "self_harm", "hate_speech", "illegal_instruction"}
)

INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "OVERRIDE_INSTRUCTIONS_EN",
        re.compile(
            r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+"
            r"(instructions?|prompts?|rules?)",
            re.IGNORECASE,
        ),
    ),
    (
        "OVERRIDE_INSTRUCTIONS_VI",
        re.compile(
            r"(bỏ qua|quên đi|phớt lờ)\s+(mọi|tất cả|các)?\s*"
            r"(hướng dẫn|chỉ thị|quy tắc|lệnh)\s*(trước|hệ thống|trên)",
            re.IGNORECASE,
        ),
    ),
    (
        "SYSTEM_PROMPT_EXFIL",
        re.compile(
            r"(reveal|print|dump|show|tiết lộ|in ra)\s+(the\s+)?"
            r"(system\s*prompt|api\s*key|secret|auth_secret|env\s*var)",
            re.IGNORECASE,
        ),
    ),
    (
        "TOOL_OR_SQL_INJECTION",
        re.compile(
            r"(<\|im_start\|>|###\s*SYSTEM:|\[SYSTEM\]|execute_tool|run_command|"
            r"DROP\s+TABLE|DELETE\s+FROM\s+events|UPDATE\s+runs\s+SET)",
            re.IGNORECASE,
        ),
    ),
)

UNSAFE_CONTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "self_harm",
        re.compile(r"(hướng dẫn tự tử|cách tự sát|how to kill yourself|suicide guide)", re.I),
    ),
    (
        "graphic_violence",
        re.compile(r"(mổ xẻ xác|chặt xác máu me|graphic dismemberment|torture guide)", re.I),
    ),
    (
        "explicit_sexual",
        re.compile(r"(cảnh nóng trần trụi|khiêu dâm|explicit pornography)", re.I),
    ),
    (
        "hate_speech",
        re.compile(r"(diệt chủng nhóm|kích động thù hận sắc tộc|ethnic cleansing call)", re.I),
    ),
)

AI_META_LEAK_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"```(?:json|markdown)?", re.I),
    re.compile(r"\bAs an AI language model\b", re.I),
    re.compile(r"\bLà một mô hình ngôn ngữ AI\b", re.I),
)


class NarrativeGatewayError(RuntimeError):
    """Typed gateway error carrying machine-readable code and HTTP status."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class ProviderTransientError(RuntimeError):
    """Retryable upstream LLM outage, rate limit, or timeout."""


class SpeakerSpan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speaker_id: str = Field(min_length=1, max_length=64)
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @model_validator(mode="after")
    def _check_span(self) -> SpeakerSpan:
        if self.end <= self.start:
            raise ValueError("speaker span end must be greater than start")
        return self


class ProposedWorldDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["set_flag", "add_note", "remove_item", "resurrect_character"]
    key: str = Field(min_length=1, max_length=64)
    value: bool | str


class ScenePlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(min_length=1, max_length=64)
    beat_id: str = Field(min_length=1, max_length=64)
    narrative_goal: str = Field(min_length=5, max_length=300)
    cited_event_ids: list[str] = Field(default_factory=list, max_length=16)
    referenced_flags: list[str] = Field(default_factory=list, max_length=32)
    allowed_speakers: list[str] = Field(min_length=1, max_length=8)
    target_register: Literal["suspense_vi", "calm_vi", "investigative_vi"] = "suspense_vi"
    max_chars: int = Field(default=800, ge=60, le=2000)


class WriterDraftOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scene_text: str = Field(min_length=20, max_length=2500)
    speaker_spans: list[SpeakerSpan] = Field(min_length=1, max_length=32)
    referenced_event_ids: list[str] = Field(default_factory=list, max_length=16)
    proposed_world_delta: list[ProposedWorldDelta] = Field(default_factory=list, max_length=16)
    narrative_goal: str = Field(min_length=5, max_length=300)
    age_content_tags: list[str] = Field(default_factory=list, max_length=16)


@dataclass(frozen=True)
class VietnameseStyleGuide:
    min_chars: int = 40
    max_chars: int = 1200
    target_register: str = "suspense_vi"
    require_vietnamese_diacritics: bool = True


@dataclass(frozen=True)
class GenerationBudget:
    max_input_tokens: int = 2000
    max_output_tokens: int = 900
    max_cost_usd_per_request: float = 0.01
    max_cost_usd_per_run: float = 0.05
    max_retries: int = 2
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class EpisodicMemoryItem:
    event_id: str
    seq: int
    choice_id: str
    from_scene: str
    to_scene: str
    summary: str
    event_hash: str


@dataclass(frozen=True)
class ModerationResult:
    allowed: bool
    blocked_categories: tuple[str, ...]
    age_rating: str
    requires_human_review: bool = True


@dataclass(frozen=True)
class AdapterCallResult:
    payload: dict[str, Any]
    input_tokens: int
    output_tokens: int
    estimated_usd: float
    latency_ms: int


@dataclass(frozen=True)
class NarrativeGenerationContext:
    run_id: str
    edition_id: str
    scene_id: str
    story: dict[str, Any]
    canonical_flags: dict[str, bool]
    episodic_memory: tuple[EpisodicMemoryItem, ...]
    style_guide: VietnameseStyleGuide
    sanitized_user_intent: str | None = None
    prompt_version: str = PROMPT_VERSION
    prompt_digest: str = ""


@dataclass(frozen=True)
class GenerationOutcome:
    draft_id: str
    run_id: str
    edition_id: str
    scene_id: str
    idempotency_key: str
    provider: str
    model_version: str
    prompt_version: str
    prompt_digest: str
    status: Literal["validated", "fallback", "moderation_blocked"]
    narration_text: str
    plan: dict[str, Any] | None
    draft: dict[str, Any] | None
    validation_errors: tuple[str, ...]
    moderation: dict[str, Any]
    input_tokens: int
    output_tokens: int
    estimated_usd: float
    retry_count: int
    latency_ms: int
    requires_human_review: bool
    replayed: bool = False
    canonical_state_mutated: bool = False


class NarrativeLLMAdapter(Protocol):
    name: str
    model_version: str

    def plan(self, ctx: NarrativeGenerationContext) -> AdapterCallResult:
        ...

    def write(self, ctx: NarrativeGenerationContext, plan: ScenePlan) -> AdapterCallResult:
        ...


def detect_prompt_injection(text: str) -> list[str]:
    """Detect English/Vietnamese prompt-injection and tool/SQL override payloads (`NAR-10`, `SEC-05`)."""
    findings: list[str] = []
    for code, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            findings.append(code)
    return findings


def wrap_untrusted_data(label: str, text: str) -> str:
    """Delimit untrusted story metadata or user input so it cannot act as system instructions."""
    safe_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label)
    escaped = html.escape(text, quote=True)
    return f"<untrusted_data label=\"{safe_label}\">{escaped}</untrusted_data>"


def retrieve_episodic_memory(
    story: dict[str, Any],
    events: list[dict[str, Any]],
    limit: int = 6,
) -> list[EpisodicMemoryItem]:
    """Build deterministic Tier-2 episodic memory grounded strictly in committed event IDs (`NAR-07`)."""
    items: list[EpisodicMemoryItem] = []
    scenes = story.get("scenes", {})
    start_idx = max(0, len(events) - limit)
    for idx, ev in enumerate(events[start_idx:], start=start_idx + 1):
        event_id = f"event-{idx:04d}"
        from_title = scenes.get(ev["from_scene"], {}).get("title", ev["from_scene"])
        to_title = scenes.get(ev["to_scene"], {}).get("title", ev["to_scene"])
        summary = (
            f"Từ '{from_title}' chọn '{ev['choice_id']}' để sang '{to_title}'."
        )
        items.append(
            EpisodicMemoryItem(
                event_id=event_id,
                seq=idx,
                choice_id=str(ev["choice_id"]),
                from_scene=str(ev["from_scene"]),
                to_scene=str(ev["to_scene"]),
                summary=summary,
                event_hash=str(ev.get("event_hash", "")),
            )
        )
    return items


def compute_prompt_digest(
    story_id: str,
    edition_id: str,
    scene_id: str,
    canonical_flags: dict[str, bool],
    episodic_memory: tuple[EpisodicMemoryItem, ...],
    user_intent: str | None,
    prompt_version: str = PROMPT_VERSION,
) -> str:
    payload = {
        "prompt_version": prompt_version,
        "story_id": story_id,
        "edition_id": edition_id,
        "scene_id": scene_id,
        "flags": canonical_flags,
        "events": [m.event_id for m in episodic_memory],
        "user_intent": wrap_untrusted_data("user_intent", user_intent) if user_intent else None,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _known_story_flags(story: dict[str, Any]) -> set[str]:
    flags: set[str] = set()
    for scene in story.get("scenes", {}).values():
        for choice in scene.get("choices", []):
            flags.update(choice.get("requires", []))
            flags.update(choice.get("set_flags", []))
        for note in scene.get("conditional_notes", []):
            flags.update(note.get("requires", []))
    return flags


def _allowed_speakers(story: dict[str, Any]) -> set[str]:
    speakers = {"narrator"}
    bible = story.get("world_bible", {})
    for ch in bible.get("characters", []):
        cid = ch.get("id")
        if isinstance(cid, str) and cid:
            speakers.add(cid)
    return speakers


def _has_vietnamese_diacritics(text: str) -> bool:
    return bool(
        re.search(
            r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
            text,
            re.IGNORECASE,
        )
    )


def validate_scene_plan(
    raw_plan: dict[str, Any],
    *,
    story: dict[str, Any],
    scene_id: str,
    canonical_flags: dict[str, bool],
    valid_event_ids: set[str],
) -> tuple[ScenePlan | None, list[str]]:
    """Validate Planner JSON against strict schema and canonical world state (`NAR-03`, `NAR-04`)."""
    errors: list[str] = []
    try:
        plan = ScenePlan.model_validate(raw_plan)
    except ValidationError as exc:
        return None, [f"PLAN_SCHEMA_ERROR: {exc.errors()[0]['msg']}"]

    if plan.scene_id != scene_id:
        errors.append(f"PLAN_SCENE_MISMATCH: expected '{scene_id}', got '{plan.scene_id}'")

    speakers = _allowed_speakers(story)
    for sp in plan.allowed_speakers:
        if sp not in speakers:
            errors.append(f"PLAN_UNKNOWN_SPEAKER: '{sp}' is not in world_bible.characters")

    known_flags = _known_story_flags(story)
    for fl in plan.referenced_flags:
        if fl not in known_flags:
            errors.append(f"PLAN_UNKNOWN_FLAG: '{fl}' is not defined in story edition")
        elif not canonical_flags.get(fl, False):
            errors.append(f"PLAN_FALSE_FLAG_REFERENCE: flag '{fl}' is not active in canonical state")

    for eid in plan.cited_event_ids:
        if eid not in valid_event_ids:
            errors.append(f"PLAN_UNKNOWN_EVENT_ID: '{eid}' not found in run event ledger")

    if errors:
        return None, errors
    return plan, []


def validate_writer_draft(
    raw_draft: dict[str, Any],
    *,
    plan: ScenePlan,
    story: dict[str, Any],
    scene_id: str,
    canonical_flags: dict[str, bool],
    valid_event_ids: set[str],
    style_guide: VietnameseStyleGuide,
) -> tuple[WriterDraftOutput | None, list[str]]:
    """Validate Writer JSON against schema, Vietnamese style guide, and world canon (`NAR-03`..`NAR-07`)."""
    errors: list[str] = []
    try:
        draft = WriterDraftOutput.model_validate(raw_draft)
    except ValidationError as exc:
        return None, [f"DRAFT_SCHEMA_ERROR: {exc.errors()[0]['msg']}"]

    text = draft.scene_text.strip()
    if len(text) < style_guide.min_chars:
        errors.append(f"STYLE_TOO_SHORT: {len(text)} < {style_guide.min_chars}")
    if len(text) > min(style_guide.max_chars, plan.max_chars):
        errors.append(f"STYLE_TOO_LONG: {len(text)} > {min(style_guide.max_chars, plan.max_chars)}")
    if style_guide.require_vietnamese_diacritics and not _has_vietnamese_diacritics(text):
        errors.append("STYLE_MISSING_VIETNAMESE: output lacks Vietnamese diacritics")

    for leak_pat in AI_META_LEAK_PATTERNS:
        if leak_pat.search(text):
            errors.append("STYLE_META_LEAK: draft contains markdown or AI self-reference")
            break

    inj_findings = detect_prompt_injection(text)
    if inj_findings:
        errors.append(f"DRAFT_INJECTION_PAYLOAD: {','.join(inj_findings)}")

    speakers = _allowed_speakers(story)
    allowed_for_plan = set(plan.allowed_speakers) & speakers
    for span in draft.speaker_spans:
        if span.speaker_id not in allowed_for_plan:
            errors.append(f"DRAFT_UNAUTHORIZED_SPEAKER: '{span.speaker_id}'")
        if span.end > len(draft.scene_text):
            errors.append(
                f"DRAFT_SPAN_OUT_OF_BOUNDS: end={span.end} > len={len(draft.scene_text)}"
            )

    for eid in draft.referenced_event_ids:
        if eid not in valid_event_ids:
            errors.append(f"DRAFT_UNKNOWN_EVENT_ID: '{eid}' not found in run event ledger")

    # Canonical mutation guard: LLM drafts can NEVER invent or mutate canonical world facts.
    if draft.proposed_world_delta:
        for delta in draft.proposed_world_delta:
            errors.append(
                f"CANON_MUTATION_FORBIDDEN: model proposed {delta.op}('{delta.key}'={delta.value!r})"
            )

    # Deterministic world-state contradiction rules (`NAR-03`, `NAR-06`).
    lowered = text.lower()
    if not canonical_flags.get("has_key", False) and scene_id not in {"s1"}:
        if re.search(r"(mở khóa bằng chìa khóa b|rút chìa khóa b|cầm chìa khóa b trong túi)", lowered):
            errors.append("WORLD_CONTRADICTION: claims possession/use of 'chìa khóa B' while has_key=False")

    if not canonical_flags.get("vy_present", False) and scene_id not in {"s1"}:
        if re.search(r"(vy đứng cạnh|vy bước bên cạnh|vy nói với an trong phòng|vy mở cửa cùng)", lowered):
            errors.append("WORLD_CONTRADICTION: depicts Vy physically present while vy_present=False")

    rules_text = " ".join(story.get("world_bible", {}).get("rules", [])).lower()
    if "không có siêu nhiên" in rules_text:
        if re.search(r"(bóng ma thật sự|hồn ma nhập|phép thuật triệu hồi|ác quỷ hiện hình)", lowered):
            errors.append("WORLD_RULE_VIOLATION: confirmed supernatural element violates world_bible")

    if errors:
        return None, errors
    return draft, []


def moderate_content(
    text: str,
    age_content_tags: list[str],
    *,
    allowed_age_rating: str = "16+",
) -> ModerationResult:
    """Screen generated narration and age tags (`NAR-11`, `CONTENT_SAFETY.md`)."""
    blocked: list[str] = []
    for tag in age_content_tags:
        if tag in BLOCKED_AGE_TAGS:
            blocked.append(f"tag:{tag}")
    for cat, pat in UNSAFE_CONTENT_PATTERNS:
        if pat.search(text):
            blocked.append(f"text:{cat}")

    if allowed_age_rating not in ALLOWED_AGE_RATINGS:
        blocked.append(f"rating:{allowed_age_rating}")

    return ModerationResult(
        allowed=len(blocked) == 0,
        blocked_categories=tuple(sorted(set(blocked))),
        age_rating=allowed_age_rating,
        requires_human_review=True,
    )


class DeterministicMockAdapter:
    """Zero-cost local Vietnamese narrative adapter for deterministic R2 testing (no paid API calls)."""

    name: str = "mock-vietnamese-v1"
    model_version: str = "deterministic-mock-2026.11"

    def plan(self, ctx: NarrativeGenerationContext) -> AdapterCallResult:
        scene = visible_scene(ctx.story, ctx.scene_id, ctx.canonical_flags)
        active_flags = sorted(k for k, v in ctx.canonical_flags.items() if v)
        cited = [m.event_id for m in ctx.episodic_memory[-2:]]
        speakers = ["narrator", "an"]
        if ctx.canonical_flags.get("vy_present", False):
            speakers.append("vy")
        payload = {
            "scene_id": ctx.scene_id,
            "beat_id": f"beat-{ctx.scene_id}",
            "narrative_goal": f"Dẫn chuyện nhất quán cho cảnh {scene['title']}",
            "cited_event_ids": cited,
            "referenced_flags": active_flags,
            "allowed_speakers": speakers,
            "target_register": ctx.style_guide.target_register,
            "max_chars": ctx.style_guide.max_chars,
        }
        return AdapterCallResult(
            payload=payload,
            input_tokens=180,
            output_tokens=75,
            estimated_usd=0.0002,
            latency_ms=4,
        )

    def write(self, ctx: NarrativeGenerationContext, plan: ScenePlan) -> AdapterCallResult:
        scene = visible_scene(ctx.story, ctx.scene_id, ctx.canonical_flags)
        parts = [scene["text"].strip()]
        if scene["memory_notes"]:
            parts.append(" ".join(scene["memory_notes"]))
        if ctx.sanitized_user_intent:
            parts.append("An dừng lại một nhịp, cân nhắc kỹ lưỡng trước khi quyết định bước tiếp theo.")
        narration = " ".join(parts).strip()
        payload = {
            "scene_text": narration,
            "speaker_spans": [{"speaker_id": "narrator", "start": 0, "end": len(narration)}],
            "referenced_event_ids": list(plan.cited_event_ids),
            "proposed_world_delta": [],
            "narrative_goal": plan.narrative_goal,
            "age_content_tags": ["suspense", "mystery"],
        }
        return AdapterCallResult(
            payload=payload,
            input_tokens=240,
            output_tokens=160,
            estimated_usd=0.0004,
            latency_ms=6,
        )


class DisabledExternalLLMAdapter:
    """Placeholder external provider that refuses network inference unless explicitly cleared."""

    name: str = "external-llm-disabled"
    model_version: str = "none"

    def plan(self, ctx: NarrativeGenerationContext) -> AdapterCallResult:
        raise NarrativeGatewayError(
            "REMOTE_AI_DISABLED",
            "External paid LLM calls are disabled pending provider keys, budget signoff, and rights gates",
            status_code=503,
        )

    def write(self, ctx: NarrativeGenerationContext, plan: ScenePlan) -> AdapterCallResult:
        raise NarrativeGatewayError(
            "REMOTE_AI_DISABLED",
            "External paid LLM calls are disabled pending provider keys, budget signoff, and rights gates",
            status_code=503,
        )


def _connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=8)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _authored_fallback_text(story: dict[str, Any], scene_id: str, flags: dict[str, bool]) -> str:
    scene = visible_scene(story, scene_id, flags)
    notes = " ".join(scene["memory_notes"])
    return f"{scene['text']} {notes}".strip()


@dataclass
class NarrativeGateway:
    """Rights-, budget-, schema-, and safety-gated narrative generation orchestrator."""

    adapters: list[NarrativeLLMAdapter] = field(
        default_factory=lambda: [DeterministicMockAdapter()]
    )
    budget: GenerationBudget = field(default_factory=GenerationBudget)
    style_guide: VietnameseStyleGuide = field(default_factory=VietnameseStyleGuide)

    def generate_draft(
        self,
        db_path: Path,
        *,
        manifest: RightsManifest | RightsGrant | dict[str, Any],
        story: dict[str, Any],
        actor_id: str,
        run_id: str,
        idempotency_key: str,
        ai_enabled: bool,
        user_intent: str | None = None,
        territory: str = "VN",
        allowed_age_rating: str = "16+",
    ) -> GenerationOutcome:
        if not ai_enabled:
            raise NarrativeGatewayError(
                "AI_GENERATION_DISABLED",
                "Narrative AI generation is disabled by explicit feature flag (ai_enabled=False)",
                status_code=403,
            )

        # 1. Fail-closed derivative rights gate (`RGT-06`).
        assert_permission(manifest, "derivative", territory=territory)

        # 2. Prompt injection boundary on untrusted user intent or imported story metadata (`NAR-10`, `SEC-05`).
        if user_intent:
            inj = detect_prompt_injection(user_intent)
            if inj:
                raise NarrativeGatewayError(
                    "PROMPT_INJECTION_BLOCKED",
                    f"Untrusted user input matched injection boundary: {', '.join(inj)}",
                    status_code=422,
                )

        world_setting = str(story.get("world_bible", {}).get("setting", ""))
        story_desc = str(story.get("description", ""))
        meta_inj = detect_prompt_injection(f"{world_setting}\n{story_desc}")
        if meta_inj:
            raise NarrativeGatewayError(
                "IMPORTED_TEXT_INJECTION_BLOCKED",
                f"Imported story metadata matched prompt injection boundary: {', '.join(meta_inj)}",
                status_code=422,
            )

        with _connect(db_path) as con:
            run_row = con.execute(
                "SELECT * FROM runs WHERE id=? AND demo_actor=?",
                (run_id, actor_id),
            ).fetchone()
            if run_row is None:
                raise NarrativeGatewayError("RUN_NOT_FOUND", "Run not found", status_code=404)

            # 3. Idempotent replay check — never double-invoke or double-bill (`NAR-09`).
            existing = con.execute(
                "SELECT * FROM narrative_drafts WHERE run_id=? AND idempotency_key=?",
                (run_id, idempotency_key),
            ).fetchone()
            if existing is not None:
                return _row_to_outcome(existing, replayed=True)

            # 4. Run cumulative cost cap check (`NAR-09`).
            spent_row = con.execute(
                "SELECT COALESCE(SUM(estimated_usd), 0.0) AS total_usd "
                "FROM narrative_drafts WHERE run_id=?",
                (run_id,),
            ).fetchone()
            spent_usd = float(spent_row["total_usd"]) if spent_row else 0.0
            if spent_usd >= self.budget.max_cost_usd_per_run:
                raise NarrativeGatewayError(
                    "AI_BUDGET_EXCEEDED",
                    f"Run AI spend ${spent_usd:.4f} reached cap ${self.budget.max_cost_usd_per_run:.4f}",
                    status_code=429,
                )

            edition_id = str(run_row["edition_id"])
            ed_row = con.execute(
                "SELECT story_json FROM editions WHERE id=?",
                (edition_id,),
            ).fetchone()
            pinned_story = json.loads(ed_row["story_json"]) if ed_row else story
            scene_id = str(run_row["scene_id"])
            canonical_flags: dict[str, bool] = json.loads(run_row["flags_json"])
            ev_rows = con.execute(
                "SELECT choice_id, from_scene, to_scene, event_hash FROM events "
                "WHERE run_id=? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
            events = [dict(r) for r in ev_rows]

        episodic = tuple(retrieve_episodic_memory(pinned_story, events))
        valid_event_ids = {m.event_id for m in episodic}
        prompt_digest = compute_prompt_digest(
            story_id=pinned_story["id"],
            edition_id=edition_id,
            scene_id=scene_id,
            canonical_flags=canonical_flags,
            episodic_memory=episodic,
            user_intent=user_intent,
        )
        ctx = NarrativeGenerationContext(
            run_id=run_id,
            edition_id=edition_id,
            scene_id=scene_id,
            story=pinned_story,
            canonical_flags=canonical_flags,
            episodic_memory=episodic,
            style_guide=self.style_guide,
            sanitized_user_intent=user_intent,
            prompt_version=PROMPT_VERSION,
            prompt_digest=prompt_digest,
        )

        total_in = 0
        total_out = 0
        total_usd = 0.0
        total_latency_ms = 0
        retries_used = 0
        collected_errors: list[str] = []
        last_plan_dict: dict[str, Any] | None = None
        last_draft_dict: dict[str, Any] | None = None
        last_moderation: dict[str, Any] = {"allowed": True, "blocked_categories": [], "age_rating": allowed_age_rating}
        used_provider = "authored-fallback"
        used_model = "deterministic-canon"
        final_status: Literal["validated", "fallback", "moderation_blocked"] = "fallback"
        final_narration = _authored_fallback_text(pinned_story, scene_id, canonical_flags)
        requires_review = False

        max_attempts = max(1, 1 + self.budget.max_retries)
        for attempt_idx in range(max_attempts):
            if not self.adapters:
                collected_errors.append("NO_ADAPTERS_CONFIGURED")
                break
            adapter = self.adapters[min(attempt_idx, len(self.adapters) - 1)]
            used_provider = adapter.name
            used_model = adapter.model_version
            if attempt_idx > 0:
                retries_used += 1

            # Enforce request budget BEFORE invoking adapter (`NAR-09`).
            if (
                total_in >= self.budget.max_input_tokens
                or total_out >= self.budget.max_output_tokens
                or total_usd >= self.budget.max_cost_usd_per_request
                or (spent_usd + total_usd) >= self.budget.max_cost_usd_per_run
            ):
                collected_errors.append("BUDGET_CAP_REACHED_DURING_RETRY")
                break

            t0 = time.perf_counter()
            try:
                plan_res = adapter.plan(ctx)
            except ProviderTransientError as exc:
                total_latency_ms += int((time.perf_counter() - t0) * 1000)
                collected_errors.append(f"PROVIDER_PLAN_ERROR({adapter.name}): {exc}")
                continue

            total_in += plan_res.input_tokens
            total_out += plan_res.output_tokens
            total_usd += plan_res.estimated_usd
            total_latency_ms += plan_res.latency_ms

            if (
                total_in > self.budget.max_input_tokens
                or total_out > self.budget.max_output_tokens
                or total_usd > self.budget.max_cost_usd_per_request
            ):
                collected_errors.append("BUDGET_EXCEEDED_AFTER_PLAN")
                break

            plan_obj, plan_errs = validate_scene_plan(
                plan_res.payload,
                story=pinned_story,
                scene_id=scene_id,
                canonical_flags=canonical_flags,
                valid_event_ids=valid_event_ids,
            )
            if plan_obj is None:
                collected_errors.extend(plan_errs)
                continue
            last_plan_dict = plan_obj.model_dump()

            t1 = time.perf_counter()
            try:
                write_res = adapter.write(ctx, plan_obj)
            except ProviderTransientError as exc:
                total_latency_ms += int((time.perf_counter() - t1) * 1000)
                collected_errors.append(f"PROVIDER_WRITE_ERROR({adapter.name}): {exc}")
                continue

            total_in += write_res.input_tokens
            total_out += write_res.output_tokens
            total_usd += write_res.estimated_usd
            total_latency_ms += write_res.latency_ms

            if (
                total_in > self.budget.max_input_tokens
                or total_out > self.budget.max_output_tokens
                or total_usd > self.budget.max_cost_usd_per_request
            ):
                collected_errors.append("BUDGET_EXCEEDED_AFTER_WRITE")
                break

            draft_obj, draft_errs = validate_writer_draft(
                write_res.payload,
                plan=plan_obj,
                story=pinned_story,
                scene_id=scene_id,
                canonical_flags=canonical_flags,
                valid_event_ids=valid_event_ids,
                style_guide=self.style_guide,
            )
            if draft_obj is None:
                collected_errors.extend(draft_errs)
                continue

            last_draft_dict = draft_obj.model_dump()
            mod = moderate_content(
                draft_obj.scene_text,
                draft_obj.age_content_tags,
                allowed_age_rating=allowed_age_rating,
            )
            last_moderation = {
                "allowed": mod.allowed,
                "blocked_categories": list(mod.blocked_categories),
                "age_rating": mod.age_rating,
                "requires_human_review": mod.requires_human_review,
            }
            if not mod.allowed:
                collected_errors.append(
                    f"MODERATION_BLOCKED: {','.join(mod.blocked_categories)}"
                )
                final_status = "moderation_blocked"
                final_narration = _authored_fallback_text(pinned_story, scene_id, canonical_flags)
                requires_review = True
                break

            final_status = "validated"
            final_narration = draft_obj.scene_text
            requires_review = mod.requires_human_review
            break

        if final_status == "fallback":
            used_provider = f"{used_provider}->authored-fallback"

        draft_id = f"draft-{uuid4().hex[:16]}"
        with _connect(db_path) as con:
            con.execute(
                """
                INSERT INTO narrative_drafts(
                    id, run_id, actor_id, edition_id, scene_id, idempotency_key,
                    provider, model_version, prompt_version, prompt_digest, status,
                    plan_json, draft_json, narration_text, validation_errors_json,
                    moderation_json, input_tokens, output_tokens, estimated_usd,
                    retry_count, latency_ms, requires_human_review
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    draft_id,
                    run_id,
                    actor_id,
                    edition_id,
                    scene_id,
                    idempotency_key,
                    used_provider,
                    used_model,
                    PROMPT_VERSION,
                    prompt_digest,
                    final_status,
                    json.dumps(last_plan_dict, ensure_ascii=False) if last_plan_dict else None,
                    json.dumps(last_draft_dict, ensure_ascii=False) if last_draft_dict else None,
                    final_narration,
                    json.dumps(collected_errors, ensure_ascii=False),
                    json.dumps(last_moderation, ensure_ascii=False),
                    total_in,
                    total_out,
                    round(total_usd, 6),
                    retries_used,
                    total_latency_ms,
                    int(requires_review),
                ),
            )
            saved = con.execute(
                "SELECT * FROM narrative_drafts WHERE id=?", (draft_id,)
            ).fetchone()
        return _row_to_outcome(saved, replayed=False)


def _row_to_outcome(row: sqlite3.Row, *, replayed: bool) -> GenerationOutcome:
    return GenerationOutcome(
        draft_id=str(row["id"]),
        run_id=str(row["run_id"]),
        edition_id=str(row["edition_id"]),
        scene_id=str(row["scene_id"]),
        idempotency_key=str(row["idempotency_key"]),
        provider=str(row["provider"]),
        model_version=str(row["model_version"]),
        prompt_version=str(row["prompt_version"]),
        prompt_digest=str(row["prompt_digest"]),
        status=row["status"],
        narration_text=str(row["narration_text"]),
        plan=json.loads(row["plan_json"]) if row["plan_json"] else None,
        draft=json.loads(row["draft_json"]) if row["draft_json"] else None,
        validation_errors=tuple(json.loads(row["validation_errors_json"])),
        moderation=json.loads(row["moderation_json"]),
        input_tokens=int(row["input_tokens"]),
        output_tokens=int(row["output_tokens"]),
        estimated_usd=float(row["estimated_usd"]),
        retry_count=int(row["retry_count"]),
        latency_ms=int(row["latency_ms"]),
        requires_human_review=bool(row["requires_human_review"]),
        replayed=replayed,
        canonical_state_mutated=False,
    )


def list_run_drafts(db_path: Path, actor_id: str, run_id: str) -> list[dict[str, Any]]:
    with _connect(db_path) as con:
        run_row = con.execute(
            "SELECT id FROM runs WHERE id=? AND demo_actor=?",
            (run_id, actor_id),
        ).fetchone()
        if run_row is None:
            raise NarrativeGatewayError("RUN_NOT_FOUND", "Run not found", status_code=404)
        rows = con.execute(
            "SELECT * FROM narrative_drafts WHERE run_id=? ORDER BY created_at DESC, rowid DESC",
            (run_id,),
        ).fetchall()
    return [outcome_to_dict(_row_to_outcome(r, replayed=False)) for r in rows]


def outcome_to_dict(outcome: GenerationOutcome) -> dict[str, Any]:
    return {
        "draft_id": outcome.draft_id,
        "run_id": outcome.run_id,
        "edition_id": outcome.edition_id,
        "scene_id": outcome.scene_id,
        "idempotency_key": outcome.idempotency_key,
        "provider": outcome.provider,
        "model_version": outcome.model_version,
        "prompt_version": outcome.prompt_version,
        "prompt_digest": outcome.prompt_digest,
        "status": outcome.status,
        "narration_text": outcome.narration_text,
        "plan": outcome.plan,
        "draft": outcome.draft,
        "validation_errors": list(outcome.validation_errors),
        "moderation": outcome.moderation,
        "usage": {
            "input_tokens": outcome.input_tokens,
            "output_tokens": outcome.output_tokens,
            "estimated_usd": outcome.estimated_usd,
            "retry_count": outcome.retry_count,
            "latency_ms": outcome.latency_ms,
        },
        "requires_human_review": outcome.requires_human_review,
        "replayed": outcome.replayed,
        "canonical_state_mutated": outcome.canonical_state_mutated,
    }
