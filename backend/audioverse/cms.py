"""Authoring CMS, quarantined media ingestion, maker-checker rights/moderation review, and rollback.

Implements T008 (`CMS-01`–`CMS-10`, `CMS-12`, `CAT-09`, `SEC-15`, `CONTENT_PIPELINE.md`):
- Creators and staff reviewers are separated via RBAC invitations (`CMS-01`, `CMS-12`).
- Creator cannot self-approve rights or moderation (`CMS-07`, `RGT-04`).
- Unpublished, rejected, or future-scheduled works/editions NEVER appear in public catalog or stream.
- All uploads undergo size quota, magic-byte/malware screening, SHA-256 checksum, and audio QC
  inside quarantine (`CMS-05`, `CMS-06`).
- Published editions register immutable snapshots in `editions` and support safe rollback without
  corrupting active listener runs (`CMS-09`).
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from audioverse.auth import (
    STAFF_REVIEWER_ROLES,
    VALID_ROLES,
    ForbiddenError,
    Principal,
    append_security_audit,
    require_role,
)
from audioverse.content import ContentError, validate_story
from audioverse.narrative_ai import moderate_content
from audioverse.rights import RightsViolationError, check_prohibited_source_url
from audioverse.storage import register_edition
from audioverse.tts import ingest_human_narration_quarantine

CREATOR_OR_STAFF_ROLES: set[str] = {"creator"} | STAFF_REVIEWER_ROLES
RIGHTS_REVIEW_ROLES: set[str] = {"rights_officer", "legal_reviewer", "compliance_admin"}
MODERATION_REVIEW_ROLES: set[str] = {"legal_reviewer", "compliance_admin"}
INVITE_ISSUER_ROLES: set[str] = {"rights_officer", "compliance_admin"}

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MiB per studio audio upload
MALWARE_SIGNATURES: tuple[tuple[str, bytes], ...] = (
    ("PE_EXECUTABLE", b"MZ"),
    ("ELF_EXECUTABLE", b"\x7fELF"),
    ("SCRIPT_TAG", b"<script"),
    ("SHEBANG_SCRIPT", b"#!/"),
)


class CMSError(RuntimeError):
    """Typed Content Studio / publishing gate error."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=8)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _iso_utc(dt: datetime | None = None) -> str:
    target = dt or datetime.now(UTC)
    if target.tzinfo is None:
        target = target.replace(tzinfo=UTC)
    return target.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _log_cms_audit(
    con: sqlite3.Connection,
    *,
    work_id: str,
    edition_id: str | None,
    principal: Principal,
    action: str,
    detail: str,
) -> None:
    con.execute(
        """
        INSERT INTO cms_publish_audit(work_id, edition_id, actor_id, actor_role, action, detail)
        VALUES(?, ?, ?, ?, ?, ?)
        """,
        (work_id, edition_id, principal.actor_id, principal.role, action, detail),
    )


def validate_studio_story_graph(story: dict[str, Any]) -> dict[str, Any]:
    """Validate story nodes, edges, world bible, reachability, and reachable endings (`CMS-03`, `CMS-04`)."""
    try:
        validate_story(story)
    except ContentError as exc:
        raise CMSError("CMS_INVALID_STORY_GRAPH", str(exc), status_code=422) from None

    world_bible = story.get("world_bible")
    if not isinstance(world_bible, dict) or not world_bible.get("setting"):
        raise CMSError(
            "CMS_WORLD_BIBLE_REQUIRED",
            "Story world_bible with setting, rules, and characters is required",
            status_code=422,
        )

    scenes: dict[str, Any] = story["scenes"]
    start = story["start_scene"]
    visited: set[str] = set()
    queue: deque[str] = deque([start])
    while queue:
        sid = queue.popleft()
        if sid in visited:
            continue
        visited.add(sid)
        for ch in scenes[sid].get("choices", []):
            nxt = ch["target"]
            if nxt not in visited:
                queue.append(nxt)

    unreachable = sorted(set(scenes.keys()) - visited)
    if unreachable:
        raise CMSError(
            "CMS_UNREACHABLE_SCENES",
            f"Graph has unreachable scenes from '{start}': {', '.join(unreachable)}",
            status_code=422,
        )

    endings = sorted(sid for sid in visited if len(scenes[sid].get("choices", [])) == 0)
    if not endings:
        raise CMSError(
            "CMS_NO_REACHABLE_ENDING",
            "Graph must contain at least one reachable terminal ending scene",
            status_code=422,
        )

    return {
        "scene_count": len(scenes),
        "reachable_count": len(visited),
        "endings": endings,
    }


def create_role_invitation(
    db_path: Path,
    *,
    issuer: Principal,
    email: str,
    target_role: str,
) -> dict[str, Any]:
    """Invite a creator or reviewer role (`CMS-01`, `CMS-12`)."""
    require_role(db_path, issuer, INVITE_ISSUER_ROLES, action="CMS_INVITE_ROLE", target_id=email)
    if target_role not in VALID_ROLES or target_role == "listener":
        raise CMSError("CMS_INVALID_ROLE", f"Cannot invite role '{target_role}'", status_code=422)
    raw_token = f"inv_{secrets.token_urlsafe(24)}"
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    inv_id = f"inv-{uuid4().hex[:12]}"
    normalized_email = email.strip().lower()
    with _connect(db_path) as con:
        con.execute(
            """
            INSERT INTO cms_invitations(id, email, target_role, invited_by, token_hash, status)
            VALUES(?, ?, ?, ?, ?, 'pending')
            """,
            (inv_id, normalized_email, target_role, issuer.actor_id, token_hash),
        )
    append_security_audit(
        db_path,
        actor_id=issuer.actor_id,
        actor_role=issuer.role,
        action="CMS_INVITE_ISSUED",
        target_id=inv_id,
        decision="ALLOW",
        detail=f"Invited {normalized_email} as {target_role}",
    )
    return {
        "invitation_id": inv_id,
        "email": normalized_email,
        "target_role": target_role,
        "invite_token": raw_token,
        "status": "pending",
    }


def accept_role_invitation(
    db_path: Path,
    *,
    principal: Principal,
    invite_token: str,
) -> dict[str, Any]:
    """Accept a pending studio role invitation for the authenticated user (`CMS-01`)."""
    if not principal.authenticated or not principal.email:
        raise CMSError("CMS_AUTH_REQUIRED", "Authenticated user required to accept invite", 401)
    token_hash = hashlib.sha256(invite_token.encode("utf-8")).hexdigest()
    with _connect(db_path) as con:
        row = con.execute(
            "SELECT * FROM cms_invitations WHERE token_hash=? AND status='pending'",
            (token_hash,),
        ).fetchone()
        if row is None:
            raise CMSError("CMS_INVITE_INVALID", "Invitation token is invalid or already used", 404)
        if row["email"] != principal.email.strip().lower():
            raise ForbiddenError(
                "CMS_INVITE_EMAIL_MISMATCH",
                "Invitation belongs to a different email address",
            )
        con.execute(
            "UPDATE users SET role=? WHERE id=?",
            (row["target_role"], principal.actor_id),
        )
        con.execute("UPDATE cms_invitations SET status='accepted' WHERE id=?", (row["id"],))
    append_security_audit(
        db_path,
        actor_id=principal.actor_id,
        actor_role=row["target_role"],
        action="CMS_INVITE_ACCEPTED",
        target_id=row["id"],
        decision="ALLOW",
        detail=f"Role updated to {row['target_role']}",
    )
    return {
        "invitation_id": row["id"],
        "user_id": principal.actor_id,
        "new_role": row["target_role"],
        "status": "accepted",
    }


def create_cms_work(
    db_path: Path,
    *,
    creator: Principal,
    work_id: str,
    title: str,
    description: str,
    genre: str,
    locale: str = "vi-VN",
    mode: str = "interactive",
    age_rating: str = "16+",
) -> dict[str, Any]:
    """Create a draft work in Content Studio (`CMS-02`)."""
    require_role(db_path, creator, CREATOR_OR_STAFF_ROLES, action="CMS_CREATE_WORK", target_id=work_id)
    with _connect(db_path) as con:
        existing = con.execute("SELECT id FROM cms_works WHERE id=?", (work_id,)).fetchone()
        if existing is not None:
            raise CMSError("CMS_WORK_EXISTS", f"Work '{work_id}' already exists", 409)
        con.execute(
            """
            INSERT INTO cms_works(
                id, owner_id, title, description, genre, locale, mode, age_rating, status
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'draft')
            """,
            (work_id, creator.actor_id, title, description, genre, locale, mode, age_rating),
        )
        _log_cms_audit(
            con,
            work_id=work_id,
            edition_id=None,
            principal=creator,
            action="WORK_CREATED",
            detail=f"Created draft work '{title}' ({mode})",
        )
        row = con.execute("SELECT * FROM cms_works WHERE id=?", (work_id,)).fetchone()
    return dict(row)


def save_draft_edition(
    db_path: Path,
    *,
    author: Principal,
    work_id: str,
    story: dict[str, Any],
) -> dict[str, Any]:
    """Validate graph & world bible and persist a new versioned draft edition (`CMS-02`, `CMS-03`, `CMS-04`)."""
    require_role(db_path, author, CREATOR_OR_STAFF_ROLES, action="CMS_SAVE_EDITION", target_id=work_id)
    if story.get("id") != work_id:
        raise CMSError("CMS_WORK_ID_MISMATCH", "story.id must match work_id", 422)
    graph_stats = validate_studio_story_graph(story)

    with _connect(db_path) as con:
        work = con.execute("SELECT * FROM cms_works WHERE id=?", (work_id,)).fetchone()
        if work is None:
            raise CMSError("CMS_WORK_NOT_FOUND", "Work not found", 404)
        if work["owner_id"] != author.actor_id and author.role not in STAFF_REVIEWER_ROLES:
            raise ForbiddenError("CMS_NOT_WORK_OWNER", "Only work owner or staff may edit drafts")

        prev = con.execute(
            "SELECT version, world_bible_version, story_json FROM cms_editions "
            "WHERE work_id=? ORDER BY version DESC LIMIT 1",
            (work_id,),
        ).fetchone()
        next_ver = (int(prev["version"]) + 1) if prev else 1
        wb_ver = 1
        if prev:
            prev_wb = json.loads(prev["story_json"]).get("world_bible")
            wb_ver = (
                int(prev["world_bible_version"]) + 1
                if prev_wb != story.get("world_bible")
                else int(prev["world_bible_version"])
            )

        edition_id = f"{work_id}-ed{next_ver}"
        story_copy = dict(story)
        story_copy["edition_id"] = edition_id
        serialized = json.dumps(story_copy, ensure_ascii=False, sort_keys=True)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

        con.execute(
            """
            INSERT INTO cms_editions(
                id, work_id, version, author_id, world_bible_version,
                story_json, content_sha256, publish_state
            ) VALUES(?, ?, ?, ?, ?, ?, ?, 'draft')
            """,
            (edition_id, work_id, next_ver, author.actor_id, wb_ver, serialized, digest),
        )
        _log_cms_audit(
            con,
            work_id=work_id,
            edition_id=edition_id,
            principal=author,
            action="EDITION_DRAFT_SAVED",
            detail=f"v{next_ver}, world_bible v{wb_ver}, scenes={graph_stats['scene_count']}",
        )
        row = con.execute("SELECT * FROM cms_editions WHERE id=?", (edition_id,)).fetchone()
    return {
        "edition_id": row["id"],
        "work_id": row["work_id"],
        "version": int(row["version"]),
        "world_bible_version": int(row["world_bible_version"]),
        "content_sha256": row["content_sha256"],
        "publish_state": row["publish_state"],
        "graph_validation": graph_stats,
    }


def upload_studio_audio(
    db_path: Path,
    *,
    uploader: Principal,
    work_id: str,
    edition_id: str,
    scene_id: str,
    filename: str,
    audio_base64: str,
    transcript: str,
    mime_type: str = "audio/mpeg",
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> dict[str, Any]:
    """Securely scan, QC, and quarantine uploaded audio + transcript (`CMS-05`, `CMS-06`)."""
    require_role(db_path, uploader, CREATOR_OR_STAFF_ROLES, action="CMS_UPLOAD_AUDIO", target_id=edition_id)
    if not transcript.strip():
        raise CMSError("CMS_TRANSCRIPT_REQUIRED", "Audio upload requires non-empty transcript", 422)
    if mime_type not in {"audio/mpeg", "audio/wav", "audio/x-wav"}:
        raise CMSError("CMS_UNSUPPORTED_MIME", f"Unsupported MIME type '{mime_type}'", 422)

    try:
        raw_bytes = base64.b64decode(audio_base64, validate=True)
    except Exception:
        raise CMSError("CMS_INVALID_BASE64", "Invalid base64 audio payload", 422) from None

    if len(raw_bytes) > max_bytes:
        raise CMSError(
            "CMS_UPLOAD_QUOTA_EXCEEDED",
            f"Upload size {len(raw_bytes)} exceeds quota {max_bytes} bytes",
            413,
        )

    lowered_head = raw_bytes[:128].lower()
    for sig_name, sig_bytes in MALWARE_SIGNATURES:
        if raw_bytes.startswith(sig_bytes) or (sig_bytes.isascii() and sig_bytes.lower() in lowered_head):
            raise CMSError(
                "CMS_MALWARE_SIGNATURE_BLOCKED",
                f"Upload rejected by malware/executable filter ({sig_name})",
                422,
            )

    with _connect(db_path) as con:
        ed = con.execute(
            "SELECT * FROM cms_editions WHERE id=? AND work_id=?",
            (edition_id, work_id),
        ).fetchone()
        if ed is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Edition not found", 404)

    qup = ingest_human_narration_quarantine(
        db_path,
        work_id=work_id,
        edition_id=edition_id,
        scene_id=scene_id,
        uploader_id=uploader.actor_id,
        filename=filename,
        raw_bytes=raw_bytes,
        mime_type=mime_type,
    )
    qup["transcript_chars"] = len(transcript.strip())
    return qup


def submit_edition_for_review(
    db_path: Path,
    *,
    author: Principal,
    edition_id: str,
    rights_grant_id: str,
    rights_evidence_sha256: str,
    source_url: str | None = None,
) -> dict[str, Any]:
    """Submit a draft edition with contract evidence for independent staff review (`CMS-07`)."""
    require_role(db_path, author, CREATOR_OR_STAFF_ROLES, action="CMS_SUBMIT_REVIEW", target_id=edition_id)
    if len(rights_evidence_sha256) != 64:
        raise CMSError("CMS_EVIDENCE_HASH_INVALID", "rights_evidence_sha256 must be 64 hex chars", 422)
    try:
        check_prohibited_source_url(source_url)
    except RightsViolationError as exc:
        raise CMSError(exc.code, exc.reason, 422) from None

    with _connect(db_path) as con:
        ed = con.execute("SELECT * FROM cms_editions WHERE id=?", (edition_id,)).fetchone()
        if ed is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Edition not found", 404)
        if ed["author_id"] != author.actor_id and author.role not in STAFF_REVIEWER_ROLES:
            raise ForbiddenError("CMS_NOT_EDITION_AUTHOR", "Only edition author or staff may submit")
        con.execute(
            """
            UPDATE cms_editions
            SET rights_grant_id=?, rights_evidence_sha256=?, publish_state='in_review'
            WHERE id=?
            """,
            (rights_grant_id, rights_evidence_sha256, edition_id),
        )
        con.execute(
            "UPDATE cms_works SET status='in_review', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='draft'",
            (ed["work_id"],),
        )
        _log_cms_audit(
            con,
            work_id=ed["work_id"],
            edition_id=edition_id,
            principal=author,
            action="EDITION_SUBMITTED_FOR_REVIEW",
            detail=f"grant={rights_grant_id}, evidence={rights_evidence_sha256[:12]}...",
        )
    return {"edition_id": edition_id, "publish_state": "in_review", "rights_grant_id": rights_grant_id}


def review_edition_rights(
    db_path: Path,
    *,
    reviewer: Principal,
    edition_id: str,
    approved: bool,
    note: str = "",
) -> dict[str, Any]:
    """Maker-checker rights approval blocking creator self-approval (`CMS-07`, `CMS-12`)."""
    require_role(db_path, reviewer, RIGHTS_REVIEW_ROLES, action="CMS_RIGHTS_REVIEW", target_id=edition_id)
    with _connect(db_path) as con:
        ed = con.execute("SELECT * FROM cms_editions WHERE id=?", (edition_id,)).fetchone()
        if ed is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Edition not found", 404)
        if ed["author_id"] == reviewer.actor_id:
            append_security_audit(
                db_path,
                actor_id=reviewer.actor_id,
                actor_role=reviewer.role,
                action="CMS_RIGHTS_SELF_APPROVAL",
                target_id=edition_id,
                decision="DENY",
                detail="Creator attempted to self-approve own edition rights",
            )
            raise ForbiddenError(
                "CMS_SELF_APPROVAL_FORBIDDEN",
                "Maker-checker violation: author cannot approve own rights",
            )
        if not ed["rights_evidence_sha256"]:
            raise CMSError("CMS_EVIDENCE_MISSING", "Submit rights evidence before review", 422)

        if approved:
            con.execute(
                "UPDATE cms_editions SET rights_reviewer_id=?, rights_approved_at=CURRENT_TIMESTAMP WHERE id=?",
                (reviewer.actor_id, edition_id),
            )
        else:
            con.execute(
                "UPDATE cms_editions SET rights_reviewer_id=NULL, rights_approved_at=NULL, publish_state='draft' WHERE id=?",
                (edition_id,),
            )
        _log_cms_audit(
            con,
            work_id=ed["work_id"],
            edition_id=edition_id,
            principal=reviewer,
            action="RIGHTS_APPROVED" if approved else "RIGHTS_REJECTED",
            detail=note or ("Approved" if approved else "Rejected"),
        )
    return {
        "edition_id": edition_id,
        "rights_approved": approved,
        "reviewer_id": reviewer.actor_id,
    }


def review_edition_moderation(
    db_path: Path,
    *,
    reviewer: Principal,
    edition_id: str,
    approved: bool,
    age_rating: str = "16+",
    note: str = "",
) -> dict[str, Any]:
    """Age & content safety moderation review (`CMS-07`, `CMS-12`, `SEC-15`)."""
    require_role(db_path, reviewer, MODERATION_REVIEW_ROLES, action="CMS_MODERATION_REVIEW", target_id=edition_id)
    with _connect(db_path) as con:
        ed = con.execute("SELECT * FROM cms_editions WHERE id=?", (edition_id,)).fetchone()
        if ed is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Edition not found", 404)
        if ed["author_id"] == reviewer.actor_id:
            raise ForbiddenError(
                "CMS_SELF_MODERATION_FORBIDDEN",
                "Author cannot moderate own edition",
            )
        story = json.loads(ed["story_json"])
        if approved:
            for sid, scene in story.get("scenes", {}).items():
                mod = moderate_content(
                    scene.get("text", ""),
                    scene.get("age_content_tags", []),
                    allowed_age_rating=age_rating,
                )
                if not mod.allowed:
                    raise CMSError(
                        "CMS_HARMFUL_CONTENT_BLOCKED",
                        f"Scene '{sid}' failed safety screening: {', '.join(mod.blocked_categories)}",
                        422,
                    )

        mod_status = "approved" if approved else "rejected"
        con.execute(
            """
            UPDATE cms_editions
            SET moderation_reviewer_id=?, moderation_status=?,
                moderation_age_rating=?, moderation_notes=?
            WHERE id=?
            """,
            (reviewer.actor_id, mod_status, age_rating, note, edition_id),
        )
        _log_cms_audit(
            con,
            work_id=ed["work_id"],
            edition_id=edition_id,
            principal=reviewer,
            action="MODERATION_APPROVED" if approved else "MODERATION_REJECTED",
            detail=f"age_rating={age_rating}; {note}",
        )
    return {
        "edition_id": edition_id,
        "moderation_status": mod_status,
        "age_rating": age_rating,
        "reviewer_id": reviewer.actor_id,
    }


def publish_edition(
    db_path: Path,
    *,
    publisher: Principal,
    edition_id: str,
    scheduled_publish_at: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Publish or schedule an approved edition into immutable `editions` (`CMS-07`, `CMS-08`, `CAT-09`)."""
    require_role(db_path, publisher, STAFF_REVIEWER_ROLES, action="CMS_PUBLISH", target_id=edition_id)
    now_dt = now or datetime.now(UTC)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=UTC)

    with _connect(db_path) as con:
        ed = con.execute("SELECT * FROM cms_editions WHERE id=?", (edition_id,)).fetchone()
        if ed is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Edition not found", 404)
        if not ed["rights_reviewer_id"] or not ed["rights_approved_at"]:
            raise CMSError("CMS_RIGHTS_APPROVAL_REQUIRED", "Edition lacks independent rights approval", 403)
        if ed["moderation_status"] != "approved":
            raise CMSError(
                "CMS_MODERATION_APPROVAL_REQUIRED",
                "Edition cannot publish without approved content safety moderation",
                403,
            )

        sched_dt = _parse_iso(scheduled_publish_at) if scheduled_publish_at else None
        is_future = sched_dt is not None and sched_dt > now_dt
        pub_state = "scheduled" if is_future else "published"
        pub_ts = _iso_utc(now_dt) if not is_future else None
        sched_iso = _iso_utc(sched_dt) if sched_dt else None

        story_obj = json.loads(ed["story_json"])
        register_edition(db_path, story_obj, edition_id=edition_id, version=int(ed["version"]))

        con.execute(
            """
            UPDATE cms_editions
            SET publish_state=?, scheduled_publish_at=?, published_at=COALESCE(?, published_at)
            WHERE id=?
            """,
            (pub_state, sched_iso, pub_ts, edition_id),
        )
        if not is_future:
            con.execute(
                """
                UPDATE cms_works
                SET status='published', active_edition_id=?,
                    age_rating=COALESCE(?, age_rating), updated_at=CURRENT_TIMESTAMP
                WHERE id=?
                """,
                (edition_id, ed["moderation_age_rating"], ed["work_id"]),
            )
        _log_cms_audit(
            con,
            work_id=ed["work_id"],
            edition_id=edition_id,
            principal=publisher,
            action="EDITION_SCHEDULED" if is_future else "EDITION_PUBLISHED",
            detail=f"scheduled_publish_at={sched_iso}" if is_future else "Published live",
        )
    return {
        "edition_id": edition_id,
        "work_id": ed["work_id"],
        "publish_state": pub_state,
        "scheduled_publish_at": sched_iso,
        "published_at": pub_ts,
    }


def unpublish_work(
    db_path: Path,
    *,
    staff: Principal,
    work_id: str,
    reason: str = "staff_unpublish",
) -> dict[str, Any]:
    """Immediately hide a work from public delivery (`CMS-08`)."""
    require_role(db_path, staff, STAFF_REVIEWER_ROLES, action="CMS_UNPUBLISH", target_id=work_id)
    with _connect(db_path) as con:
        work = con.execute("SELECT * FROM cms_works WHERE id=?", (work_id,)).fetchone()
        if work is None:
            raise CMSError("CMS_WORK_NOT_FOUND", "Work not found", 404)
        con.execute(
            "UPDATE cms_works SET status='unpublished', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (work_id,),
        )
        if work["active_edition_id"]:
            con.execute(
                "UPDATE cms_editions SET publish_state='unpublished' WHERE id=?",
                (work["active_edition_id"],),
            )
        _log_cms_audit(
            con,
            work_id=work_id,
            edition_id=work["active_edition_id"],
            principal=staff,
            action="WORK_UNPUBLISHED",
            detail=reason,
        )
    return {"work_id": work_id, "status": "unpublished", "reason": reason}


def rollback_work_edition(
    db_path: Path,
    *,
    staff: Principal,
    work_id: str,
    target_edition_id: str,
    reason: str = "rollback",
) -> dict[str, Any]:
    """Rollback active edition without breaking runs pinned to prior editions (`CMS-09`)."""
    require_role(db_path, staff, STAFF_REVIEWER_ROLES, action="CMS_ROLLBACK", target_id=work_id)
    with _connect(db_path) as con:
        work = con.execute("SELECT * FROM cms_works WHERE id=?", (work_id,)).fetchone()
        if work is None:
            raise CMSError("CMS_WORK_NOT_FOUND", "Work not found", 404)
        target = con.execute(
            "SELECT * FROM cms_editions WHERE id=? AND work_id=?",
            (target_edition_id, work_id),
        ).fetchone()
        if target is None:
            raise CMSError("CMS_EDITION_NOT_FOUND", "Target edition not found", 404)
        if not target["rights_reviewer_id"] or target["moderation_status"] != "approved":
            raise CMSError(
                "CMS_ROLLBACK_TARGET_UNAPPROVED",
                "Cannot rollback to an unapproved edition",
                403,
            )
        prev_active = work["active_edition_id"]
        if prev_active and prev_active != target_edition_id:
            con.execute(
                "UPDATE cms_editions SET publish_state='rolled_back' WHERE id=?",
                (prev_active,),
            )
        con.execute(
            "UPDATE cms_editions SET publish_state='published' WHERE id=?",
            (target_edition_id,),
        )
        con.execute(
            "UPDATE cms_works SET status='published', active_edition_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (target_edition_id, work_id),
        )
        _log_cms_audit(
            con,
            work_id=work_id,
            edition_id=target_edition_id,
            principal=staff,
            action="EDITION_ROLLED_BACK",
            detail=f"from={prev_active} to={target_edition_id}; {reason}",
        )
    return {
        "work_id": work_id,
        "previous_edition_id": prev_active,
        "active_edition_id": target_edition_id,
        "status": "published",
    }


def list_public_cms_works(db_path: Path, *, at_time: datetime | None = None) -> list[dict[str, Any]]:
    """Return ONLY published CMS works whose active edition is eligible at `at_time` (`CAT-09`, `CMS-08`)."""
    now_dt = at_time or datetime.now(UTC)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=UTC)
    with _connect(db_path) as con:
        rows = con.execute(
            """
            SELECT w.*, e.publish_state, e.scheduled_publish_at, e.version AS edition_version
            FROM cms_works w
            JOIN cms_editions e ON e.id = w.active_edition_id
            WHERE w.status = 'published' AND e.publish_state IN ('published', 'scheduled')
            ORDER BY w.updated_at DESC
            """
        ).fetchall()
    visible: list[dict[str, Any]] = []
    for r in rows:
        sched = r["scheduled_publish_at"]
        if sched and _parse_iso(sched) > now_dt:
            continue
        visible.append(
            {
                "id": r["id"],
                "edition_id": r["active_edition_id"],
                "edition_version": int(r["edition_version"]),
                "title": r["title"],
                "description": r["description"],
                "genre": r["genre"],
                "locale": r["locale"],
                "mode": r["mode"],
                "age_rating": r["age_rating"],
                "status": r["status"],
            }
        )
    return visible


def report_content(
    db_path: Path,
    *,
    reporter: Principal,
    work_id: str,
    category: str,
    reason: str,
    edition_id: str | None = None,
) -> dict[str, Any]:
    """Record a user content safety or audio-quality report (`SEC-15`)."""
    rep_id = f"rep-{uuid4().hex[:14]}"
    with _connect(db_path) as con:
        con.execute(
            """
            INSERT INTO content_reports(id, work_id, edition_id, reporter_id, category, reason, status)
            VALUES(?, ?, ?, ?, ?, ?, 'open')
            """,
            (rep_id, work_id, edition_id, reporter.actor_id, category, reason.strip()),
        )
    return {"report_id": rep_id, "work_id": work_id, "category": category, "status": "open"}


def creator_dashboard_stats(
    db_path: Path,
    *,
    principal: Principal,
    work_id: str,
) -> dict[str, Any]:
    """Return authorized performance statistics only to the work owner or staff (`CMS-10`)."""
    require_role(db_path, principal, CREATOR_OR_STAFF_ROLES, action="CMS_DASHBOARD", target_id=work_id)
    with _connect(db_path) as con:
        work = con.execute("SELECT * FROM cms_works WHERE id=?", (work_id,)).fetchone()
        if work is None:
            raise CMSError("CMS_WORK_NOT_FOUND", "Work not found", 404)
        if work["owner_id"] != principal.actor_id and principal.role not in STAFF_REVIEWER_ROLES:
            raise ForbiddenError(
                "CMS_DASHBOARD_FORBIDDEN",
                "Creators may only view statistics for their own works",
            )
        runs_count = int(
            con.execute("SELECT COUNT(*) FROM runs WHERE story_id=?", (work_id,)).fetchone()[0]
        )
        follows_count = int(
            con.execute(
                "SELECT COUNT(*) FROM user_library WHERE work_id=? AND followed=1",
                (work_id,),
            ).fetchone()[0]
        )
        reports_count = int(
            con.execute(
                "SELECT COUNT(*) FROM content_reports WHERE work_id=? AND status='open'",
                (work_id,),
            ).fetchone()[0]
        )
        editions_count = int(
            con.execute("SELECT COUNT(*) FROM cms_editions WHERE work_id=?", (work_id,)).fetchone()[0]
        )
    return {
        "work_id": work_id,
        "owner_id": work["owner_id"],
        "status": work["status"],
        "active_edition_id": work["active_edition_id"],
        "editions_count": editions_count,
        "runs_count": runs_count,
        "follows_count": follows_count,
        "open_reports_count": reports_count,
    }


def list_cms_publish_audit(db_path: Path, *, staff: Principal, work_id: str) -> list[dict[str, Any]]:
    require_role(db_path, staff, STAFF_REVIEWER_ROLES, action="CMS_READ_AUDIT", target_id=work_id)
    with _connect(db_path) as con:
        rows = con.execute(
            "SELECT * FROM cms_publish_audit WHERE work_id=? ORDER BY id ASC",
            (work_id,),
        ).fetchall()
    return [dict(r) for r in rows]
