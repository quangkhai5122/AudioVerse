"""Unit and integration tests for T009 story versioning, branching graph validator, and run forks."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from audioverse.content import read_json
from audioverse.main import create_app
from audioverse.settings import ROOT, Settings
from audioverse.storage import restore_run_from_events
from audioverse.versioning import (
    VersioningError,
    register_versioned_edition,
    validate_branching_graph,
)
from fastapi.testclient import TestClient


def test_graph_validator_passes_demo_and_rejects_dangling_cycles_unreachable_and_unsatisfiable():
    story = read_json(ROOT / "content/demo_story/story.json")
    rep = validate_branching_graph(story)
    assert rep.valid is True
    assert set(rep.endings) == {"s8", "s9", "s10"}
    assert rep.meaningful_consequence_edges >= 6
    assert rep.passive_default_path[0] == "s0"
    assert rep.passive_default_path[-1] in {"s8", "s9", "s10"}

    # 1. Dangling target rejected
    dangling = copy.deepcopy(story)
    dangling["scenes"]["s0"]["choices"][0]["target"] = "missing-scene"
    with pytest.raises(VersioningError) as exc_dang:
        validate_branching_graph(dangling)
    assert exc_dang.value.code == "GRAPH_SCHEMA_INVALID"

    # 2. Terminal-less cycle rejected (`s0 -> s1 -> s0`)
    cyclic = {
        "id": "cyclic-story",
        "start_scene": "s0",
        "scenes": {
            "s0": {
                "title": "A",
                "text": "Cảnh A",
                "choices": [{"id": "to-b", "label": "Sang B", "target": "s1"}],
            },
            "s1": {
                "title": "B",
                "text": "Cảnh B",
                "choices": [{"id": "to-a", "label": "Quay lại A", "target": "s0"}],
            },
        },
    }
    cyc_rep = validate_branching_graph(cyclic)
    assert cyc_rep.valid is False
    assert set(cyc_rep.dead_end_cycles) == {"s0", "s1"}
    assert any("DEAD_END_OR_CYCLE_SCENES" in e for e in cyc_rep.errors)

    # 3. Unsatisfiable choice precondition + unreachable scene rejected
    unsat = copy.deepcopy(story)
    unsat["scenes"]["s_locked"] = {
        "title": "Cảnh bị khóa mãi mãi",
        "text": "Không bao giờ mở được.",
        "choices": [],
    }
    unsat["scenes"]["s0"]["choices"].append(
        {
            "id": "impossible-choice",
            "label": "Dùng chìa không tồn tại",
            "target": "s_locked",
            "requires": ["never_set_flag"],
        }
    )
    unsat_rep = validate_branching_graph(unsat)
    assert unsat_rep.valid is False
    assert "impossible-choice" in unsat_rep.unsatisfiable_choices
    assert "s_locked" in unsat_rep.unreachable_scenes


def test_fixed_vs_interactive_editions_passive_default_fork_and_explicit_migration(tmp_path: Path):
    db = tmp_path / "t009.db"
    app = create_app(Settings(db_path=db))
    base_story = read_json(ROOT / "content/demo_story/story.json")

    with TestClient(app) as client:
        # 1. Fixed vs interactive edition separation (`CAT-03`)
        fixed_story = copy.deepcopy(base_story)
        # Fixed edition cannot enable interactive AI derivatives
        with pytest.raises(VersioningError) as exc_fix:
            register_versioned_edition(
                db,
                fixed_story,
                edition_id="ben-kia-canh-cua-fixed-ed1",
                version=2,
                edition_mode="fixed",
                ai_derivative_allowed=True,
            )
        assert exc_fix.value.code == "FIXED_EDITION_AI_FORBIDDEN"

        register_versioned_edition(
            db,
            fixed_story,
            edition_id="ben-kia-canh-cua-fixed-ed1",
            version=2,
            edition_mode="fixed",
            ai_derivative_allowed=False,
        )

        # Register compatible v3 interactive edition (text refined, graph compatible)
        v3_story = copy.deepcopy(base_story)
        v3_story["scenes"]["s0"]["text"] = "Bản biên tập v3: " + v3_story["scenes"]["s0"]["text"]
        v3_story["scenes"]["s3"]["text"] = "Bản biên tập v3: " + v3_story["scenes"]["s3"]["text"]
        register_versioned_edition(
            db,
            v3_story,
            edition_id="ben-kia-canh-cua-ed3",
            version=3,
            edition_mode="interactive",
        )

        # Register incompatible v4 edition that removes `s3`
        v4_story = {
            "id": "ben-kia-canh-cua",
            "start_scene": "s0",
            "scenes": {
                "s0": {
                    "title": "Bản v4 mới",
                    "text": "Cảnh mở đầu mới.",
                    "choices": [{"id": "go-end", "label": "Tới cuối", "target": "s_end"}],
                },
                "s_end": {"title": "Kết", "text": "Kết thúc v4.", "choices": []},
            },
        }
        register_versioned_edition(
            db,
            v4_story,
            edition_id="ben-kia-canh-cua-ed4",
            version=4,
            edition_mode="interactive",
        )

        eds = client.get("/api/v1/works/ben-kia-canh-cua/editions").json()
        assert len(eds) == 4
        assert any(e["edition_mode"] == "fixed" and e["ai_derivative_allowed"] is False for e in eds)

        # 2. Passive authored default traverses from s0 to a valid ending (`INT-09`)
        run = client.post("/api/v1/runs", json={"story_id": "ben-kia-canh-cua"}).json()
        rid = run["run_id"]
        assert run["edition_id"] == "ben-kia-canh-cua-ed1"
        assert run["scene"]["default_choice_id"] == "follow-tracks"

        cur = run
        steps = 0
        while not cur["scene"]["ending"]:
            resp = client.post(
                f"/api/v1/runs/{rid}/passive-next",
                json={
                    "expected_version": cur["version"],
                    "idempotency_key": f"passive-step-{steps}",
                },
            )
            assert resp.status_code == 200, resp.text
            cur = resp.json()
            steps += 1
        assert cur["scene"]["id"] == "s8"
        assert cur["version"] == 4

        # Old run still resolves pinned ed1 and deterministic replay hash matches (`INT-08`, `INT-18`)
        restored = restore_run_from_events(db, v3_story, "demo-local", rid)
        assert restored["edition_id"] == "ben-kia-canh-cua-ed1"
        assert restored["scene"]["id"] == "s8"
        assert "Bản biên tập v3" not in restored["scene"]["text"]

        # 3. Non-destructive rewind / what-if fork at version 1 (`INT-13`, `INT-17`)
        forked = client.post(f"/api/v1/runs/{rid}/fork", json={"target_version": 1})
        assert forked.status_code == 201, forked.text
        f_data = forked.json()
        assert f_data["run_id"] != rid
        assert f_data["parent_run_id"] == rid
        assert f_data["forked_from_version"] == 1
        assert f_data["version"] == 1
        assert f_data["scene"]["id"] == "s1"

        # Take alternative choice on forked run (`call-vy` -> `s3` -> `ask-vy` -> `s5` -> `share-discovery` -> `s9`)
        f_id = f_data["run_id"]
        for idx, cid in enumerate(("call-vy", "ask-vy", "share-discovery"), start=1):
            r = client.post(
                f"/api/v1/runs/{f_id}/choices",
                json={
                    "choice_id": cid,
                    "expected_version": idx,
                    "idempotency_key": f"whatif-branch-{idx}",
                },
            )
            assert r.status_code == 200, r.text
            f_data = r.json()
        assert f_data["scene"]["id"] == "s9"
        # Original run & its event history remain completely untouched at s8!
        orig_after = client.get(f"/api/v1/runs/{rid}").json()
        assert orig_after["scene"]["id"] == "s8"
        assert len(client.get(f"/api/v1/runs/{rid}/events").json()) == 4

        # Forked run also passes deterministic hash replay
        f_restored = client.post(f"/api/v1/runs/{f_id}/restore")
        assert f_restored.status_code == 200
        assert f_restored.json()["scene"]["id"] == "s9"

        # 4. Explicit run edition migration: incompatible v4 rejected (409), compatible v3 succeeds
        bad_mig = client.post(
            f"/api/v1/runs/{rid}/migrate-edition",
            json={"target_edition_id": "ben-kia-canh-cua-ed4"},
        )
        assert bad_mig.status_code == 409
        assert bad_mig.json()["detail"]["code"] == "EDITION_MIGRATION_INCOMPATIBLE"

        ok_mig = client.post(
            f"/api/v1/runs/{rid}/migrate-edition",
            json={"target_edition_id": "ben-kia-canh-cua-ed3"},
        )
        assert ok_mig.status_code == 200, ok_mig.text
        assert ok_mig.json()["edition_id"] == "ben-kia-canh-cua-ed3"
        assert ok_mig.json()["previous_edition_id"] == "ben-kia-canh-cua-ed1"

        # Validate-graph studio endpoint works
        val_resp = client.post("/api/v1/studio/validate-graph", json={"story": base_story})
        assert val_resp.status_code == 200
        assert val_resp.json()["valid"] is True
