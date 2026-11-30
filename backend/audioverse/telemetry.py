"""Privacy-aware telemetry, atomic AI cost ledger, provider circuit breakers, and kill switches.

Implements T010 (`OPS-01`–`OPS-05`, `OPS-07`, `OPS-08`, `BIL-07`, `BIL-08`, `LIB-07`):
- Privacy-aware event taxonomy with explicit opt-out, actor hashing, and strict redaction of
  raw story text, payment data, credentials, and voice recordings (`OBSERVABILITY.md`).
- Atomic idempotent AI cost ledger (`ai_cost_ledger`, append-only via DB immutability triggers)
  calculating USD/VND from actual captured billable units (tokens, TTS chars, GPU seconds).
- Per-user and global budget guardrails denying excess jobs atomically and firing overspend alerts.
- Remote feature kill switch (`OPS-07`) and per-provider circuit breaker (`OPS-03`, `OPS-08`).
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from audioverse.auth import STAFF_REVIEWER_ROLES, Principal, append_security_audit, require_role
from audioverse.storage import _connect

PRICING_VERSION = "2026-11-17-ref"
FX_VND_PER_USD = 26_000.0

# Illustrative reference unit rates recorded with PRICING_VERSION (NOT vendor guarantees).
PROVIDER_RATES: dict[str, dict[str, float]] = {
    "mock-vietnamese-v1": {
        "usd_per_1m_in_tokens": 0.50,
        "usd_per_1m_out_tokens": 1.50,
        "usd_per_1m_tts_chars": 0.0,
        "usd_per_gpu_hour": 0.0,
    },
    "fpt-ai-pro-sim": {
        "usd_per_1m_in_tokens": 0.0,
        "usd_per_1m_out_tokens": 0.0,
        "usd_per_1m_tts_chars": 16.50,
        "usd_per_gpu_hour": 0.0,
    },
    "google-chirp-hd-sim": {
        "usd_per_1m_in_tokens": 0.0,
        "usd_per_1m_out_tokens": 0.0,
        "usd_per_1m_tts_chars": 30.00,
        "usd_per_gpu_hour": 0.0,
    },
    "gemini-live-api": {
        # Illustrative reference rate for Gemini Flash tier (retrieved 2026-12-01, NOT a billing guarantee)
        "usd_per_1m_in_tokens": 0.30,
        "usd_per_1m_out_tokens": 2.50,
        "usd_per_1m_tts_chars": 0.0,
        "usd_per_gpu_hour": 0.0,
    },
    "local-contextual-vi-v1": {
        "usd_per_1m_in_tokens": 0.0,
        "usd_per_1m_out_tokens": 0.0,
        "usd_per_1m_tts_chars": 0.0,
        "usd_per_gpu_hour": 0.0,
    },
    "default": {
        "usd_per_1m_in_tokens": 1.00,
        "usd_per_1m_out_tokens": 3.00,
        "usd_per_1m_tts_chars": 20.00,
        "usd_per_gpu_hour": 1.50,
    },
}

ALLOWED_TELEMETRY_EVENTS: frozenset[str] = frozenset(
    {
        "app_open",
        "app_crash",
        "work_impression",
        "work_detail",
        "play_started",
        "play_buffering",
        "play_paused",
        "episode_complete",
        "choice_offered",
        "choice_selected",
        "choice_committed",
        "choice_conflict",
        "generation_requested",
        "generation_completed",
        "generation_failed",
        "tts_started",
        "tts_ready",
        "download_authorized",
        "purchase_offered",
        "purchase_verified",
        "entitlement_revoked",
        "story_reported",
        "audiobook_chapter_started",
        "audiobook_diverged",
    }
)

PROHIBITED_PROPERTY_KEYS: frozenset[str] = frozenset(
    {
        "raw_story_text",
        "scene_text",
        "transcript",
        "raw_voice",
        "voice_audio",
        "payment_card",
        "password",
        "access_token",
        "refresh_token",
        "email",
        "phone",
    }
)


class TelemetryGuardrailError(RuntimeError):
    """Typed guardrail, quota, kill-switch, or circuit-breaker error."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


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


def _anonymize_actor(actor_id: str) -> str:
    return hashlib.sha256(f"av-telemetry-salt|{actor_id}".encode()).hexdigest()[:32]


def _record_alert(
    con: sqlite3.Connection,
    *,
    severity: str,
    alert_code: str,
    summary: str,
    metric_value: float,
    threshold_value: float,
    runbook_ref: str = "docs/operations/RELEASE_RUNBOOK.md",
) -> str:
    alert_id = f"alrt-{uuid4().hex[:14]}"
    con.execute(
        """
        INSERT INTO alert_incidents(
            id, severity, alert_code, summary, runbook_ref, metric_value, threshold_value
        ) VALUES(?, ?, ?, ?, ?, ?, ?)
        """,
        (alert_id, severity, alert_code, summary, runbook_ref, metric_value, threshold_value),
    )
    return alert_id


def set_analytics_opt_out(db_path: Path, actor_id: str, opt_out: bool) -> dict[str, Any]:
    """Persist user's private analytics opt-out preference (`LIB-07`, `OBSERVABILITY.md`)."""
    with _connect(db_path) as con:
        con.execute(
            """
            INSERT INTO user_privacy_preferences(actor_id, analytics_opt_out, updated_at)
            VALUES(?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(actor_id) DO UPDATE SET
                analytics_opt_out=excluded.analytics_opt_out,
                updated_at=CURRENT_TIMESTAMP
            """,
            (actor_id, int(opt_out)),
        )
    return {"actor_id": actor_id, "analytics_opt_out": opt_out}


def get_analytics_opt_out(db_path: Path, actor_id: str) -> bool:
    with _connect(db_path) as con:
        row = con.execute(
            "SELECT analytics_opt_out FROM user_privacy_preferences WHERE actor_id=?",
            (actor_id,),
        ).fetchone()
    return bool(row["analytics_opt_out"]) if row else False


def record_telemetry_event(
    db_path: Path,
    *,
    actor_id: str,
    event_type: str,
    platform: str = "android",
    app_version: str = "0.1.0",
    work_id: str | None = None,
    edition_id: str | None = None,
    scene_id: str | None = None,
    network_class: str | None = None,
    properties: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a privacy-minimized event honoring opt-out and stripping prohibited PII/text keys."""
    if event_type not in ALLOWED_TELEMETRY_EVENTS:
        raise TelemetryGuardrailError(
            "TELEMETRY_UNKNOWN_EVENT",
            f"Event type '{event_type}' is not in approved taxonomy",
            status_code=422,
        )

    if get_analytics_opt_out(db_path, actor_id):
        return {"recorded": False, "reason": "ANALYTICS_OPT_OUT", "event_type": event_type}

    raw_props = properties or {}
    sanitized_props: dict[str, Any] = {}
    redacted_keys: list[str] = []
    for k, v in raw_props.items():
        if k.lower() in PROHIBITED_PROPERTY_KEYS:
            redacted_keys.append(k)
            continue
        sanitized_props[k] = v

    ev_id = f"tev-{uuid4().hex[:16]}"
    actor_hash = _anonymize_actor(actor_id)
    with _connect(db_path) as con:
        con.execute(
            """
            INSERT INTO telemetry_events(
                id, event_type, actor_hash, platform, app_version,
                work_id, edition_id, scene_id, network_class, properties_json
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ev_id,
                event_type,
                actor_hash,
                platform,
                app_version,
                work_id,
                edition_id,
                scene_id,
                network_class,
                json.dumps(sanitized_props, ensure_ascii=False, sort_keys=True),
            ),
        )
    return {
        "recorded": True,
        "event_id": ev_id,
        "event_type": event_type,
        "actor_hash": actor_hash,
        "redacted_keys": redacted_keys,
    }


def calculate_billable_cost(
    *,
    provider: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    tts_characters: int = 0,
    gpu_seconds: float = 0.0,
) -> tuple[float, float]:
    """Compute USD and VND spend deterministically from actual billable units (`OPS-04`)."""
    rates = PROVIDER_RATES.get(provider, PROVIDER_RATES["default"])
    usd = (
        (input_tokens / 1_000_000) * rates["usd_per_1m_in_tokens"]
        + (output_tokens / 1_000_000) * rates["usd_per_1m_out_tokens"]
        + (tts_characters / 1_000_000) * rates["usd_per_1m_tts_chars"]
        + (gpu_seconds / 3600.0) * rates["usd_per_gpu_hour"]
    )
    usd_rounded = round(usd, 6)
    vnd_rounded = round(usd_rounded * FX_VND_PER_USD, 2)
    return usd_rounded, vnd_rounded


def set_kill_switch(
    db_path: Path,
    *,
    staff: Principal,
    key: str,
    enabled: bool,
    reason: str = "",
) -> dict[str, Any]:
    """Toggle a remote feature kill switch without an app release (`OPS-07`)."""
    require_role(db_path, staff, STAFF_REVIEWER_ROLES, action="OPS_KILL_SWITCH", target_id=key)
    with _connect(db_path) as con:
        con.execute(
            """
            INSERT INTO feature_kill_switches(key, enabled, reason, updated_by, updated_at)
            VALUES(?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET
                enabled=excluded.enabled,
                reason=excluded.reason,
                updated_by=excluded.updated_by,
                updated_at=CURRENT_TIMESTAMP
            """,
            (key, int(enabled), reason, staff.actor_id),
        )
    append_security_audit(
        db_path,
        actor_id=staff.actor_id,
        actor_role=staff.role,
        action="KILL_SWITCH_UPDATED",
        target_id=key,
        decision="ALLOW",
        detail=f"enabled={enabled}; reason={reason}",
    )
    return {"key": key, "enabled": enabled, "reason": reason, "updated_by": staff.actor_id}


def is_kill_switch_active(db_path: Path, key: str) -> bool:
    with _connect(db_path) as con:
        row = con.execute(
            "SELECT enabled FROM feature_kill_switches WHERE key=?", (key,)
        ).fetchone()
    return bool(row["enabled"]) if row else False


def record_provider_outcome(
    db_path: Path,
    *,
    provider: str,
    success: bool,
    error_detail: str = "",
    failure_threshold: int = 3,
    cooldown_seconds: int = 60,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Update provider circuit breaker state; opens circuit after consecutive failures (`OPS-03`, `OPS-08`)."""
    now_dt = now or datetime.now(UTC)
    with _connect(db_path) as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            row = con.execute(
                "SELECT * FROM provider_circuit_state WHERE provider=?", (provider,)
            ).fetchone()
            if success:
                con.execute(
                    """
                    INSERT INTO provider_circuit_state(
                        provider, consecutive_failures, state, opened_at, cooldown_seconds,
                        last_error, updated_at
                    ) VALUES(?, 0, 'closed', NULL, ?, '', CURRENT_TIMESTAMP)
                    ON CONFLICT(provider) DO UPDATE SET
                        consecutive_failures=0,
                        state='closed',
                        opened_at=NULL,
                        last_error='',
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (provider, cooldown_seconds),
                )
                state = "closed"
                fails = 0
            else:
                fails = (int(row["consecutive_failures"]) + 1) if row else 1
                state = "open" if fails >= failure_threshold else "closed"
                opened_at = _iso_utc(now_dt) if state == "open" else None
                con.execute(
                    """
                    INSERT INTO provider_circuit_state(
                        provider, consecutive_failures, state, opened_at, cooldown_seconds,
                        last_error, updated_at
                    ) VALUES(?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(provider) DO UPDATE SET
                        consecutive_failures=excluded.consecutive_failures,
                        state=excluded.state,
                        opened_at=COALESCE(provider_circuit_state.opened_at, excluded.opened_at),
                        cooldown_seconds=excluded.cooldown_seconds,
                        last_error=excluded.last_error,
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (provider, fails, state, opened_at, cooldown_seconds, error_detail),
                )
                if state == "open":
                    _record_alert(
                        con,
                        severity="SEV2",
                        alert_code="PROVIDER_CIRCUIT_OPENED",
                        summary=f"Provider '{provider}' circuit opened after {fails} failures: {error_detail}",
                        metric_value=float(fails),
                        threshold_value=float(failure_threshold),
                    )
            con.execute("COMMIT")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
    return {"provider": provider, "state": state, "consecutive_failures": fails}


def is_provider_circuit_open(
    db_path: Path, provider: str, *, now: datetime | None = None
) -> bool:
    now_dt = now or datetime.now(UTC)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=UTC)
    with _connect(db_path) as con:
        row = con.execute(
            "SELECT * FROM provider_circuit_state WHERE provider=?", (provider,)
        ).fetchone()
    if row is None or row["state"] != "open" or not row["opened_at"]:
        return False
    opened_dt = _parse_iso(row["opened_at"])
    return now_dt < opened_dt + timedelta(seconds=int(row["cooldown_seconds"]))


def reset_provider_circuit(
    db_path: Path, *, staff: Principal, provider: str
) -> dict[str, Any]:
    require_role(
        db_path, staff, STAFF_REVIEWER_ROLES, action="OPS_RESET_CIRCUIT", target_id=provider
    )
    return record_provider_outcome(db_path, provider=provider, success=True)


def debit_ai_cost_ledger(
    db_path: Path,
    *,
    idempotency_key: str,
    actor_id: str,
    provider: str,
    model_version: str,
    operation: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    tts_characters: int = 0,
    gpu_seconds: float = 0.0,
    latency_ms: int = 0,
    status: str = "completed",
    user_segment: str = "free",
    run_id: str | None = None,
    actor_cap_usd: float = 0.50,
    global_cap_usd: float = 50.0,
) -> dict[str, Any]:
    """Atomically debit AI spend with idempotency, kill-switch, circuit-breaker, and budget caps (`BIL-07`, `BIL-08`, `OPS-04`)."""
    est_usd, est_vnd = calculate_billable_cost(
        provider=provider,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        tts_characters=tts_characters,
        gpu_seconds=gpu_seconds,
    )

    with _connect(db_path) as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            # 1. Idempotent replay — duplicate request NEVER debits twice (`BIL-07`)
            existing = con.execute(
                "SELECT * FROM ai_cost_ledger WHERE idempotency_key=?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                con.execute("COMMIT")
                out = dict(existing)
                out["replayed"] = True
                return out

            # 2. Remote generation kill switch check (`OPS-07`)
            ks = con.execute(
                "SELECT enabled, reason FROM feature_kill_switches WHERE key='remote_generation_kill'"
            ).fetchone()
            if ks is not None and int(ks["enabled"]) == 1:
                con.execute("COMMIT")
                raise TelemetryGuardrailError(
                    "FEATURE_KILL_SWITCH_ACTIVE",
                    f"Remote generation halted by kill switch: {ks['reason']}",
                    status_code=503,
                )

            # 3. Provider circuit breaker check
            cb = con.execute(
                "SELECT * FROM provider_circuit_state WHERE provider=?",
                (provider,),
            ).fetchone()
            if cb is not None and cb["state"] == "open" and cb["opened_at"]:
                opened_dt = _parse_iso(cb["opened_at"])
                if datetime.now(UTC) < opened_dt + timedelta(seconds=int(cb["cooldown_seconds"])):
                    con.execute("COMMIT")
                    raise TelemetryGuardrailError(
                        "PROVIDER_CIRCUIT_OPEN",
                        f"Circuit breaker open for provider '{provider}'",
                        status_code=503,
                    )

            # 4. Atomic per-user & global spend ceilings (`BIL-08`)
            actor_spent = float(
                con.execute(
                    "SELECT COALESCE(SUM(estimated_usd), 0.0) FROM ai_cost_ledger WHERE actor_id=?",
                    (actor_id,),
                ).fetchone()[0]
            )
            if actor_spent + est_usd > actor_cap_usd:
                _record_alert(
                    con,
                    severity="SEV2",
                    alert_code="USER_BUDGET_CAP_HIT",
                    summary=f"Actor spend ${actor_spent + est_usd:.6f} would exceed cap ${actor_cap_usd:.4f}",
                    metric_value=round(actor_spent + est_usd, 6),
                    threshold_value=actor_cap_usd,
                )
                con.execute("COMMIT")
                raise TelemetryGuardrailError(
                    "USER_COST_CAP_EXCEEDED",
                    f"Per-user budget ceiling ${actor_cap_usd:.4f} exceeded",
                    status_code=429,
                )

            global_spent = float(
                con.execute(
                    "SELECT COALESCE(SUM(estimated_usd), 0.0) FROM ai_cost_ledger"
                ).fetchone()[0]
            )
            if global_spent + est_usd > global_cap_usd:
                _record_alert(
                    con,
                    severity="SEV1",
                    alert_code="GLOBAL_BUDGET_CAP_HIT",
                    summary=f"Global spend ${global_spent + est_usd:.6f} would exceed cap ${global_cap_usd:.4f}",
                    metric_value=round(global_spent + est_usd, 6),
                    threshold_value=global_cap_usd,
                )
                con.execute("COMMIT")
                raise TelemetryGuardrailError(
                    "GLOBAL_COST_CAP_EXCEEDED",
                    f"Global monthly budget ceiling ${global_cap_usd:.4f} exceeded",
                    status_code=429,
                )

            entry_id = f"cost-{uuid4().hex[:16]}"
            con.execute(
                """
                INSERT INTO ai_cost_ledger(
                    id, idempotency_key, actor_id, user_segment, run_id, provider,
                    model_version, pricing_version, operation, input_tokens, output_tokens,
                    tts_characters, gpu_seconds, latency_ms, status, estimated_usd, estimated_vnd
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    idempotency_key,
                    actor_id,
                    user_segment,
                    run_id,
                    provider,
                    model_version,
                    PRICING_VERSION,
                    operation,
                    input_tokens,
                    output_tokens,
                    tts_characters,
                    gpu_seconds,
                    latency_ms,
                    status,
                    est_usd,
                    est_vnd,
                ),
            )
            saved = con.execute(
                "SELECT * FROM ai_cost_ledger WHERE id=?", (entry_id,)
            ).fetchone()
            con.execute("COMMIT")
        except TelemetryGuardrailError:
            raise
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise

    out = dict(saved)
    out["replayed"] = False
    return out


def _percentile(vals: list[int], pct: float) -> int:
    if not vals:
        return 0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil((pct / 100.0) * len(s)) - 1))
    return s[idx]


def compute_ops_dashboard(
    db_path: Path,
    *,
    baseline_hourly_usd: float = 0.01,
    error_rate_threshold: float = 0.05,
) -> dict[str, Any]:
    """Compile operational dashboards and evaluate overspend/error-rate alerts (`OPS-01`..`OPS-05`, `OPS-08`)."""
    with _connect(db_path) as con:
        # 1. Crash-free session rate by platform/app_version (`OPS-01`)
        sess_rows = con.execute(
            """
            SELECT platform, app_version,
                   SUM(CASE WHEN event_type='app_open' THEN 1 ELSE 0 END) AS opens,
                   SUM(CASE WHEN event_type='app_crash' THEN 1 ELSE 0 END) AS crashes
            FROM telemetry_events
            WHERE event_type IN ('app_open', 'app_crash')
            GROUP BY platform, app_version
            """
        ).fetchall()
        crash_diagnostics = []
        for r in sess_rows:
            opens = int(r["opens"])
            crashes = int(r["crashes"])
            rate = round(max(0.0, (opens - crashes) / opens), 4) if opens > 0 else 1.0
            crash_diagnostics.append(
                {
                    "platform": r["platform"],
                    "app_version": r["app_version"],
                    "sessions_opened": opens,
                    "crashes": crashes,
                    "crash_free_rate": rate,
                }
            )

        # 2. Narrative contradiction & validation rate (`OPS-02`)
        draft_rows = con.execute(
            "SELECT prompt_version, edition_id, status FROM narrative_drafts"
        ).fetchall()
        total_drafts = len(draft_rows)
        failed_drafts = sum(1 for r in draft_rows if r["status"] != "validated")
        contradiction_rate = round(failed_drafts / total_drafts, 4) if total_drafts else 0.0

        # 3. Provider latency p50/p95, error rate, and cost ledger by provider/segment (`OPS-03`, `OPS-04`)
        ledger_rows = con.execute("SELECT * FROM ai_cost_ledger").fetchall()
        by_provider: dict[str, list[sqlite3.Row]] = {}
        by_segment_usd: dict[str, float] = {}
        total_usd = 0.0
        total_vnd = 0.0
        for r in ledger_rows:
            by_provider.setdefault(r["provider"], []).append(r)
            by_segment_usd[r["user_segment"]] = round(
                by_segment_usd.get(r["user_segment"], 0.0) + float(r["estimated_usd"]), 6
            )
            total_usd += float(r["estimated_usd"])
            total_vnd += float(r["estimated_vnd"])

        provider_stats: list[dict[str, Any]] = []
        triggered_alerts: list[dict[str, Any]] = []

        for prov, rows in sorted(by_provider.items()):
            lats = [int(x["latency_ms"]) for x in rows]
            errs = sum(1 for x in rows if x["status"] != "completed")
            err_rate = round(errs / len(rows), 4) if rows else 0.0
            prov_usd = round(sum(float(x["estimated_usd"]) for x in rows), 6)
            provider_stats.append(
                {
                    "provider": prov,
                    "requests": len(rows),
                    "errors": errs,
                    "error_rate": err_rate,
                    "p50_latency_ms": _percentile(lats, 50),
                    "p95_latency_ms": _percentile(lats, 95),
                    "total_usd": prov_usd,
                }
            )
            if err_rate > error_rate_threshold:
                aid = _record_alert(
                    con,
                    severity="SEV2",
                    alert_code="HIGH_GENERATION_ERROR_RATE",
                    summary=f"Provider '{prov}' error rate {err_rate:.2%} > {error_rate_threshold:.2%}",
                    metric_value=err_rate,
                    threshold_value=error_rate_threshold,
                )
                triggered_alerts.append({"alert_id": aid, "alert_code": "HIGH_GENERATION_ERROR_RATE", "provider": prov})

        if total_usd > (2.0 * baseline_hourly_usd):
            aid = _record_alert(
                con,
                severity="SEV1",
                alert_code="OVERSPEND_2X_BASELINE",
                summary=f"Observed AI spend ${total_usd:.6f} exceeds 2x baseline ${2.0 * baseline_hourly_usd:.6f}",
                metric_value=round(total_usd, 6),
                threshold_value=round(2.0 * baseline_hourly_usd, 6),
            )
            triggered_alerts.append({"alert_id": aid, "alert_code": "OVERSPEND_2X_BASELINE"})

        # 4. Content funnel (`OPS-05`)
        funnel_counts = {}
        for et in ("work_impression", "play_started", "choice_committed", "episode_complete"):
            funnel_counts[et] = int(
                con.execute(
                    "SELECT COUNT(*) FROM telemetry_events WHERE event_type=?", (et,)
                ).fetchone()[0]
            )

        switches = [
            dict(r)
            for r in con.execute("SELECT * FROM feature_kill_switches ORDER BY key").fetchall()
        ]
        circuits = [
            dict(r)
            for r in con.execute("SELECT * FROM provider_circuit_state ORDER BY provider").fetchall()
        ]
        alerts = [
            dict(r)
            for r in con.execute("SELECT * FROM alert_incidents ORDER BY created_at DESC LIMIT 25").fetchall()
        ]

    return {
        "crash_diagnostics": crash_diagnostics,
        "narrative_validation": {
            "total_drafts": total_drafts,
            "failed_or_fallback_drafts": failed_drafts,
            "contradiction_or_fallback_rate": contradiction_rate,
        },
        "provider_metrics": provider_stats,
        "cost_ledger_summary": {
            "pricing_version": PRICING_VERSION,
            "total_usd": round(total_usd, 6),
            "total_vnd": round(total_vnd, 2),
            "by_user_segment_usd": by_segment_usd,
        },
        "content_funnel": funnel_counts,
        "kill_switches": switches,
        "circuit_breakers": circuits,
        "recent_alerts": alerts,
        "newly_triggered_alerts": triggered_alerts,
    }
