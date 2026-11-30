"""Integration and negative tests for T008 Authoring CMS, quarantine upload, and publishing gate."""
from __future__ import annotations

import base64
import copy
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from audioverse.auth import register_user
from audioverse.cms import list_public_cms_works
from audioverse.main import create_app
from audioverse.settings import ROOT, Settings
from fastapi.testclient import TestClient


def _sample_story(work_id: str = "dem-mua-ben-song") -> dict:
    return {
        "id": work_id,
        "license_id": "lic-dem-mua-v1",
        "title": "Đêm Mưa Bên Sông",
        "description": "Tác phẩm thử nghiệm nguyên bản trong Content Studio.",
        "genre": "Trinh thám",
        "start_scene": "s0",
        "world_bible": {
            "setting": "Bến phà cũ bên bờ sông vào đêm mưa.",
            "rules": ["Không siêu nhiên", "Mọi lựa chọn tạo hậu quả rõ ràng."],
            "characters": [{"id": "minh", "name": "Minh", "role": "nhân chứng"}],
        },
        "scenes": {
            "s0": {
                "title": "Bến phà tối",
                "text": "Minh đứng dưới mái hiên nghe tiếng còi tàu vang lên từ phía bên kia sông.",
                "choices": [
                    {
                        "id": "inspect-dock",
                        "label": "Kiểm tra bến tàu",
                        "target": "s1",
                        "set_flags": ["checked_dock"],
                    }
                ],
            },
            "s1": {
                "title": "Kết thúc: Chiếc đèn lồng",
                "text": "Minh nhặt được cuốn sổ nhật ký còn nguyên vẹn và rời bến an toàn.",
                "choices": [],
            },
        },
    }


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_cms_maker_checker_quarantine_schedule_rollback_and_audit(tmp_path: Path):
    db = tmp_path / "cms.db"
    secret = "test-secret-cms-2026"
    app = create_app(Settings(db_path=db, auth_secret=secret))

    with TestClient(app) as client:
        assert client.get("/studio").status_code == 200

        # Seed distinct roles: compliance_admin, rights_officer, legal_reviewer, creator1, creator2, listener
        admin = register_user(
            db,
            secret=secret,
            email="admin@audioverse.local",
            password="Password123!",
            display_name="Admin",
            role="compliance_admin",
        )
        rights_officer = register_user(
            db,
            secret=secret,
            email="rights@audioverse.local",
            password="Password123!",
            display_name="Rights Officer",
            role="rights_officer",
        )
        legal_reviewer = register_user(
            db,
            secret=secret,
            email="legal@audioverse.local",
            password="Password123!",
            display_name="Legal Reviewer",
            role="legal_reviewer",
        )
        creator1 = register_user(
            db,
            secret=secret,
            email="creator1@audioverse.local",
            password="Password123!",
            display_name="Creator 1",
            role="listener",  # starts as listener, invited to creator (`CMS-01`)
        )
        creator2 = register_user(
            db,
            secret=secret,
            email="creator2@audioverse.local",
            password="Password123!",
            display_name="Creator 2",
            role="creator",
        )
        listener = register_user(
            db,
            secret=secret,
            email="listener@audioverse.local",
            password="Password123!",
            display_name="Listener",
            role="listener",
        )

        # 1. Invitation workflow (`CMS-01`): listener cannot create work before accepting creator invite
        deny_create = client.post(
            "/api/v1/studio/works",
            headers=_bearer(creator1["access_token"]),
            json={
                "work_id": "dem-mua-ben-song",
                "title": "Đêm Mưa Bên Sông",
                "description": "Mô tả truyện trinh thám nguyên bản.",
                "genre": "Trinh thám",
            },
        )
        assert deny_create.status_code == 403

        inv = client.post(
            "/api/v1/studio/invitations",
            headers=_bearer(admin["access_token"]),
            json={"email": "creator1@audioverse.local", "target_role": "creator"},
        )
        assert inv.status_code == 201
        inv_token = inv.json()["invite_token"]

        # Wrong email cannot accept invitation
        assert (
            client.post(
                "/api/v1/studio/invitations/accept",
                headers=_bearer(listener["access_token"]),
                json={"invite_token": inv_token},
            ).status_code
            == 403
        )
        acc = client.post(
            "/api/v1/studio/invitations/accept",
            headers=_bearer(creator1["access_token"]),
            json={"invite_token": inv_token},
        )
        assert acc.status_code == 200
        assert acc.json()["new_role"] == "creator"

        # Re-login creator1 to receive fresh token with updated `creator` role
        c1_login = client.post(
            "/api/v1/auth/login",
            json={"email": "creator1@audioverse.local", "password": "Password123!"},
        ).json()
        c1_tok = c1_login["access_token"]

        # 2. Create draft work & validate graph/world-bible (`CMS-02`, `CMS-03`, `CMS-04`)
        w_resp = client.post(
            "/api/v1/studio/works",
            headers=_bearer(c1_tok),
            json={
                "work_id": "dem-mua-ben-song",
                "title": "Đêm Mưa Bên Sông",
                "description": "Mô tả truyện trinh thám nguyên bản.",
                "genre": "Trinh thám",
            },
        )
        assert w_resp.status_code == 201

        # Graph with unreachable scene rejected (`CMS-03`)
        broken = _sample_story()
        broken["scenes"]["s_orphan"] = {"title": "Cảnh mồ côi", "text": "Không thể đi tới.", "choices": []}
        assert (
            client.post(
                "/api/v1/studio/works/dem-mua-ben-song/editions",
                headers=_bearer(c1_tok),
                json={"story": broken},
            ).status_code
            == 422
        )

        ed1 = client.post(
            "/api/v1/studio/works/dem-mua-ben-song/editions",
            headers=_bearer(c1_tok),
            json={"story": _sample_story()},
        )
        assert ed1.status_code == 201
        ed1_id = ed1.json()["edition_id"]
        assert ed1.json()["world_bible_version"] == 1

        # Unpublished draft NEVER appears in public catalog
        assert client.get("/api/v1/studio/published-works").json() == []

        # 3. Secure audio upload + malware block + quarantine QC (`CMS-05`, `CMS-06`)
        pe_bytes = base64.b64encode(b"MZ" + b"\x90" * 64).decode("ascii")
        assert (
            client.post(
                "/api/v1/studio/uploads",
                headers=_bearer(c1_tok),
                json={
                    "work_id": "dem-mua-ben-song",
                    "edition_id": ed1_id,
                    "scene_id": "s0",
                    "filename": "fake.mp3",
                    "audio_base64": pe_bytes,
                    "transcript": "Lời thoại cảnh s0",
                },
            ).status_code
            == 422
        )

        good_mp3_b64 = base64.b64encode((ROOT / "media/demo/s0.mp3").read_bytes()).decode("ascii")
        up = client.post(
            "/api/v1/studio/uploads",
            headers=_bearer(c1_tok),
            json={
                "work_id": "dem-mua-ben-song",
                "edition_id": ed1_id,
                "scene_id": "s0",
                "filename": "s0.mp3",
                "audio_base64": good_mp3_b64,
                "transcript": "Minh đứng dưới mái hiên nghe tiếng còi tàu.",
            },
        )
        assert up.status_code == 201
        assert up.json()["qc_status"] == "quarantine"
        assert up.json()["public_stream_allowed"] is False

        # 4. Submit review blocks prohibited YouTube URL; valid evidence succeeds
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed1_id}/submit-review",
                headers=_bearer(c1_tok),
                json={
                    "rights_grant_id": "grant-dem-mua-v1",
                    "rights_evidence_sha256": "a" * 64,
                    "source_url": "https://youtube.com/watch?v=unauthorized",
                },
            ).status_code
            == 422
        )
        sub = client.post(
            f"/api/v1/studio/editions/{ed1_id}/submit-review",
            headers=_bearer(c1_tok),
            json={
                "rights_grant_id": "grant-dem-mua-v1",
                "rights_evidence_sha256": "a" * 64,
            },
        )
        assert sub.status_code == 200

        # Cannot publish before rights + moderation approval (`CMS-07`)
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed1_id}/publish",
                headers=_bearer(admin["access_token"]),
                json={},
            ).status_code
            == 403
        )

        # Creator cannot approve own rights (RBAC + maker-checker check)
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed1_id}/review-rights",
                headers=_bearer(c1_tok),
                json={"approved": True, "note": "Self approve"},
            ).status_code
            == 403
        )

        # Even if a staff member creates an edition, they CANNOT self-approve own edition!
        staff_story = _sample_story("staff-authored-work")
        assert (
            client.post(
                "/api/v1/studio/works",
                headers=_bearer(rights_officer["access_token"]),
                json={
                    "work_id": "staff-authored-work",
                    "title": "Staff Work",
                    "description": "Tác phẩm để kiểm thử chặn tự phê duyệt.",
                    "genre": "Kỳ bí",
                },
            ).status_code
            == 201
        )
        staff_ed = client.post(
            "/api/v1/studio/works/staff-authored-work/editions",
            headers=_bearer(rights_officer["access_token"]),
            json={"story": staff_story},
        ).json()["edition_id"]
        client.post(
            f"/api/v1/studio/editions/{staff_ed}/submit-review",
            headers=_bearer(rights_officer["access_token"]),
            json={"rights_grant_id": "g-staff", "rights_evidence_sha256": "b" * 64},
        )
        self_app = client.post(
            f"/api/v1/studio/editions/{staff_ed}/review-rights",
            headers=_bearer(rights_officer["access_token"]),
            json={"approved": True},
        )
        assert self_app.status_code == 403
        assert self_app.json()["detail"]["code"] == "CMS_SELF_APPROVAL_FORBIDDEN"

        # Independent staff approvals (`CMS-12`): rights_officer + legal_reviewer
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed1_id}/review-rights",
                headers=_bearer(rights_officer["access_token"]),
                json={"approved": True, "note": "Verified contract"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed1_id}/review-moderation",
                headers=_bearer(legal_reviewer["access_token"]),
                json={"approved": True, "age_rating": "16+", "note": "Clean mystery"},
            ).status_code
            == 200
        )

        # 5. Publish ed1 live -> now visible in public CMS catalog
        pub1 = client.post(
            f"/api/v1/studio/editions/{ed1_id}/publish",
            headers=_bearer(admin["access_token"]),
            json={},
        )
        assert pub1.status_code == 200
        assert pub1.json()["publish_state"] == "published"
        public_works = client.get("/api/v1/studio/published-works").json()
        assert len(public_works) == 1 and public_works[0]["edition_id"] == ed1_id

        # 6. Create ed2 with updated world_bible (version increments), schedule in future (`CAT-09`), then publish & rollback (`CMS-09`)
        story_v2 = copy.deepcopy(_sample_story())
        story_v2["world_bible"]["setting"] = "Bến phà cũ bên bờ sông vào đêm bão lớn."
        ed2 = client.post(
            "/api/v1/studio/works/dem-mua-ben-song/editions",
            headers=_bearer(c1_tok),
            json={"story": story_v2},
        )
        assert ed2.status_code == 201
        ed2_id = ed2.json()["edition_id"]
        assert ed2.json()["version"] == 2
        assert ed2.json()["world_bible_version"] == 2

        client.post(
            f"/api/v1/studio/editions/{ed2_id}/submit-review",
            headers=_bearer(c1_tok),
            json={"rights_grant_id": "grant-dem-mua-v2", "rights_evidence_sha256": "c" * 64},
        )
        client.post(
            f"/api/v1/studio/editions/{ed2_id}/review-rights",
            headers=_bearer(rights_officer["access_token"]),
            json={"approved": True},
        )
        client.post(
            f"/api/v1/studio/editions/{ed2_id}/review-moderation",
            headers=_bearer(legal_reviewer["access_token"]),
            json={"approved": True, "age_rating": "16+"},
        )

        future_iso = (datetime.now(UTC) + timedelta(days=7)).isoformat().replace("+00:00", "Z")
        sched = client.post(
            f"/api/v1/studio/editions/{ed2_id}/publish",
            headers=_bearer(admin["access_token"]),
            json={"scheduled_publish_at": future_iso},
        )
        assert sched.status_code == 200
        assert sched.json()["publish_state"] == "scheduled"
        # Active public edition is STILL ed1 before scheduled time (`CAT-09`)
        assert client.get("/api/v1/studio/published-works").json()[0]["edition_id"] == ed1_id

        # Publish ed2 live, then rollback to ed1 (`CMS-09`)
        assert (
            client.post(
                f"/api/v1/studio/editions/{ed2_id}/publish",
                headers=_bearer(admin["access_token"]),
                json={},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/studio/published-works").json()[0]["edition_id"] == ed2_id

        rb = client.post(
            "/api/v1/studio/works/dem-mua-ben-song/rollback",
            headers=_bearer(admin["access_token"]),
            json={"target_edition_id": ed1_id, "reason": "Audio regression in v2"},
        )
        assert rb.status_code == 200
        assert rb.json()["active_edition_id"] == ed1_id
        assert client.get("/api/v1/studio/published-works").json()[0]["edition_id"] == ed1_id

        # 7. User report (`SEC-15`) & creator dashboard isolation (`CMS-10`)
        rep = client.post(
            "/api/v1/reports",
            headers=_bearer(listener["access_token"]),
            json={
                "work_id": "dem-mua-ben-song",
                "edition_id": ed1_id,
                "category": "audio_broken",
                "reason": "Tiếng nền hơi nhỏ ở cuối đoạn s0.",
            },
        )
        assert rep.status_code == 201

        # Creator2 cannot view Creator1's work dashboard
        assert (
            client.get(
                "/api/v1/studio/works/dem-mua-ben-song/dashboard",
                headers=_bearer(creator2["access_token"]),
            ).status_code
            == 403
        )
        dash = client.get(
            "/api/v1/studio/works/dem-mua-ben-song/dashboard",
            headers=_bearer(c1_tok),
        )
        assert dash.status_code == 200
        assert dash.json()["open_reports_count"] == 1
        assert dash.json()["editions_count"] == 2

        # 8. Unpublish hides work immediately (`CMS-08`) and audit log is immutable
        unpub = client.post(
            "/api/v1/studio/works/dem-mua-ben-song/unpublish",
            headers=_bearer(admin["access_token"]),
        )
        assert unpub.status_code == 200
        assert list_public_cms_works(db) == []

        audit = client.get(
            "/api/v1/studio/works/dem-mua-ben-song/audit",
            headers=_bearer(admin["access_token"]),
        ).json()
        assert len(audit) >= 8

        with sqlite3.connect(db) as raw_con:
            with pytest.raises(sqlite3.DatabaseError, match="append-only"):
                raw_con.execute("DELETE FROM cms_publish_audit")
