"""Integration and negative tests for T010 telemetry, atomic AI cost ledger, kill switch, and circuit breakers."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from audioverse.auth import register_user
from audioverse.main import create_app
from audioverse.settings import Settings
from audioverse.telemetry import (
    calculate_billable_cost,
    is_provider_circuit_open,
    record_provider_outcome,
)
from fastapi.testclient import TestClient


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_telemetry_opt_out_redaction_cost_ledger_quotas_circuit_breaker_and_kill_switch(
    tmp_path: Path,
):
    db = tmp_path / "t010.db"
    secret = "test-secret-t010-2026"
    app = create_app(Settings(db_path=db, auth_secret=secret, ai_enabled=True))

    # Unit check on billable cost arithmetic (`OPS-04`)
    usd, vnd = calculate_billable_cost(provider="fpt-ai-pro-sim", tts_characters=100_000)
    assert usd == 1.65
    assert vnd == 42_900.0

    with TestClient(app) as client:
        staff = register_user(
            db,
            secret=secret,
            email="ops@audioverse.local",
            password="Password123!",
            display_name="Ops Admin",
            role="compliance_admin",
        )
        listener = register_user(
            db,
            secret=secret,
            email="user@audioverse.local",
            password="Password123!",
            display_name="Listener",
            role="listener",
        )

        # 1. Privacy-aware telemetry redacts prohibited raw text/PII & honors opt-out (`LIB-07`, `OPS-01`, `OPS-05`)
        ev1 = client.post(
            "/api/v1/telemetry/events",
            headers=_bearer(listener["access_token"]),
            json={
                "event_type": "app_open",
                "platform": "android",
                "app_version": "0.1.0",
                "properties": {
                    "raw_story_text": "SECRET STORY TEXT MUST BE STRIPPED",
                    "email": "user@audioverse.local",
                    "network_ok": True,
                },
            },
        )
        assert ev1.status_code == 201
        assert ev1.json()["recorded"] is True
        assert set(ev1.json()["redacted_keys"]) == {"raw_story_text", "email"}

        # Record funnel events
        for et in ("work_impression", "play_started", "choice_committed", "episode_complete"):
            assert (
                client.post(
                    "/api/v1/telemetry/events",
                    headers=_bearer(listener["access_token"]),
                    json={"event_type": et, "work_id": "ben-kia-canh-cua"},
                ).status_code
                == 201
            )

        # Unknown event rejected
        assert (
            client.post(
                "/api/v1/telemetry/events",
                headers=_bearer(listener["access_token"]),
                json={"event_type": "arbitrary_unapproved_event"},
            ).status_code
            == 422
        )

        # Enable analytics opt-out -> events are NOT recorded!
        opt = client.put(
            "/api/v1/me/privacy/analytics",
            headers=_bearer(listener["access_token"]),
            json={"analytics_opt_out": True},
        )
        assert opt.status_code == 200 and opt.json()["analytics_opt_out"] is True
        suppressed = client.post(
            "/api/v1/telemetry/events",
            headers=_bearer(listener["access_token"]),
            json={"event_type": "app_crash", "platform": "android"},
        )
        assert suppressed.status_code == 201
        assert suppressed.json()["recorded"] is False
        assert suppressed.json()["reason"] == "ANALYTICS_OPT_OUT"

        # 2. Atomic AI cost ledger: idempotent debit never bills twice (`BIL-07`, `OPS-04`)
        debit_payload = {
            "idempotency_key": "cost-job-001",
            "provider": "fpt-ai-pro-sim",
            "model_version": "fpt-tts-pro-2026.01",
            "operation": "tts_synthesis",
            "tts_characters": 10_000,  # $0.165
            "latency_ms": 240,
            "status": "completed",
            "user_segment": "trial",
            "actor_cap_usd": 0.25,
            "global_cap_usd": 10.0,
        }
        d1 = client.post(
            "/api/v1/ops/cost-ledger/debit",
            headers=_bearer(listener["access_token"]),
            json=debit_payload,
        )
        assert d1.status_code == 201, d1.text
        assert d1.json()["replayed"] is False
        assert d1.json()["estimated_usd"] == 0.165

        # Duplicate debit with same idempotency_key replays without double-debiting
        d1_replay = client.post(
            "/api/v1/ops/cost-ledger/debit",
            headers=_bearer(listener["access_token"]),
            json=debit_payload,
        )
        assert d1_replay.status_code == 201
        assert d1_replay.json()["replayed"] is True
        assert d1_replay.json()["id"] == d1.json()["id"]

        # 3. Per-user spend cap atomically blocks excess job and emits alert (`BIL-08`, `OPS-08`)
        over_payload = {
            **debit_payload,
            "idempotency_key": "cost-job-002-over-cap",
            "tts_characters": 10_000,  # +$0.165 = $0.330 > $0.25 cap
        }
        d_over = client.post(
            "/api/v1/ops/cost-ledger/debit",
            headers=_bearer(listener["access_token"]),
            json=over_payload,
        )
        assert d_over.status_code == 429
        assert d_over.json()["detail"]["code"] == "USER_COST_CAP_EXCEEDED"

        # Verify `ai_cost_ledger` DB append-only immutability trigger
        with sqlite3.connect(db) as raw_con:
            with pytest.raises(sqlite3.DatabaseError, match="append-only"):
                raw_con.execute("DELETE FROM ai_cost_ledger")

        # 4. Provider circuit breaker opens after 3 consecutive failures & blocks debits until reset
        for i in range(3):
            st = record_provider_outcome(
                db,
                provider="google-chirp-hd-sim",
                success=False,
                error_detail=f"504 timeout #{i + 1}",
                failure_threshold=3,
                cooldown_seconds=120,
            )
        assert st["state"] == "open"
        assert is_provider_circuit_open(db, "google-chirp-hd-sim") is True

        blocked_cb = client.post(
            "/api/v1/ops/cost-ledger/debit",
            headers=_bearer(listener["access_token"]),
            json={
                **debit_payload,
                "idempotency_key": "cost-job-cb-open",
                "provider": "google-chirp-hd-sim",
                "tts_characters": 100,
                "actor_cap_usd": 5.0,
            },
        )
        assert blocked_cb.status_code == 503
        assert blocked_cb.json()["detail"]["code"] == "PROVIDER_CIRCUIT_OPEN"

        # Non-staff cannot reset circuit breaker or toggle kill switch
        assert (
            client.post(
                "/api/v1/admin/circuit-breakers/google-chirp-hd-sim/reset",
                headers=_bearer(listener["access_token"]),
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/admin/kill-switches/remote_generation_kill",
                headers=_bearer(listener["access_token"]),
                json={"enabled": True, "reason": "Unauthorized"},
            ).status_code
            == 403
        )

        # Staff resets circuit breaker -> closed again
        res_cb = client.post(
            "/api/v1/admin/circuit-breakers/google-chirp-hd-sim/reset",
            headers=_bearer(staff["access_token"]),
        )
        assert res_cb.status_code == 200
        assert res_cb.json()["state"] == "closed"

        # 5. Remote generation kill switch immediately halts TTS, narrative AI, and cost debits (`OPS-07`)
        run = client.post(
            "/api/v1/runs",
            headers=_bearer(listener["access_token"]),
            json={"story_id": "ben-kia-canh-cua"},
        ).json()

        ks_on = client.post(
            "/api/v1/admin/kill-switches/remote_generation_kill",
            headers=_bearer(staff["access_token"]),
            json={"enabled": True, "reason": "Emergency overspend mitigation"},
        )
        assert ks_on.status_code == 200 and ks_on.json()["enabled"] is True

        assert (
            client.post(
                f"/api/v1/runs/{run['run_id']}/narrative-draft",
                headers=_bearer(listener["access_token"]),
                json={"idempotency_key": "ks-test-nar-1"},
            ).status_code
            == 503
        )
        assert (
            client.post(
                "/api/v1/tts/synthesize",
                headers=_bearer(listener["access_token"]),
                json={
                    "work_id": "ben-kia-canh-cua",
                    "scene_id": "s0",
                    "text": "Kiểm tra kill switch khẩn cấp.",
                    "idempotency_key": "ks-test-tts-1",
                },
            ).status_code
            == 503
        )
        assert (
            client.post(
                "/api/v1/ops/cost-ledger/debit",
                headers=_bearer(listener["access_token"]),
                json={
                    **debit_payload,
                    "idempotency_key": "cost-job-during-ks",
                    "tts_characters": 100,
                    "actor_cap_usd": 5.0,
                },
            ).status_code
            == 503
        )

        # 6. Ops dashboard reports crash-free rate, funnel, cost ledger, and overspend alert (`OPS-01`..`OPS-08`)
        assert (
            client.get(
                "/api/v1/admin/ops/dashboard",
                headers=_bearer(listener["access_token"]),
            ).status_code
            == 403
        )
        dash = client.get(
            "/api/v1/admin/ops/dashboard?baseline_hourly_usd=0.05",
            headers=_bearer(staff["access_token"]),
        )
        assert dash.status_code == 200, dash.text
        d = dash.json()
        assert d["crash_diagnostics"][0]["crash_free_rate"] == 1.0
        assert d["content_funnel"]["episode_complete"] == 1
        assert d["cost_ledger_summary"]["total_usd"] == 0.165
        assert any(a["alert_code"] == "OVERSPEND_2X_BASELINE" for a in d["newly_triggered_alerts"])
        assert any(a["alert_code"] == "USER_BUDGET_CAP_HIT" for a in d["recent_alerts"])
        assert any(a["alert_code"] == "PROVIDER_CIRCUIT_OPENED" for a in d["recent_alerts"])
