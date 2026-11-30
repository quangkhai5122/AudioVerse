"""Versioned database schema migrations, append-only immutability triggers, and Postgres DDL/RLS.

Implements T003 data architecture:
- Tracks applied migrations with SHA-256 checksums in `schema_migrations`.
- Enforces append-only immutability on `events` and `security_audit_log` via DB triggers.
- Pins `runs` to immutable `editions` (`INT-08`) and stores `story_snapshots` (`INT-18`).
- Provides target PostgreSQL DDL + Row-Level Security (RLS) policy definitions.
"""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    up_sql: str


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=1,
        name="001_initial_runs_and_events",
        up_sql="""
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY,
            story_id TEXT NOT NULL,
            edition_id TEXT NOT NULL DEFAULT 'ben-kia-canh-cua-ed1',
            demo_actor TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            flags_json TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 0,
            state_checksum TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL REFERENCES runs(id),
            idem_key TEXT NOT NULL,
            from_scene TEXT NOT NULL,
            to_scene TEXT NOT NULL,
            choice_id TEXT NOT NULL,
            response_json TEXT NOT NULL,
            event_hash TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(run_id, idem_key)
        );
        """,
    ),
    Migration(
        version=2,
        name="002_auth_rbac_editions_snapshots_and_immutability",
        up_sql="""
        CREATE TABLE IF NOT EXISTS editions (
            id TEXT PRIMARY KEY,
            work_id TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            content_sha256 TEXT NOT NULL,
            story_json TEXT NOT NULL,
            published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS story_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL REFERENCES runs(id),
            edition_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            scene_id TEXT NOT NULL,
            flags_json TEXT NOT NULL,
            state_checksum TEXT NOT NULL,
            last_event_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(run_id, version)
        );

        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'listener',
            display_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            deleted_at TEXT
        );

        CREATE TABLE IF NOT EXISTS device_sessions (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id),
            device_name TEXT NOT NULL,
            refresh_token_hash TEXT NOT NULL,
            access_jti TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS guest_migrations (
            guest_actor TEXT PRIMARY KEY,
            target_user_id TEXT NOT NULL REFERENCES users(id),
            migrated_runs INTEGER NOT NULL,
            migrated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS security_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            action TEXT NOT NULL,
            target_id TEXT,
            decision TEXT NOT NULL,
            detail TEXT NOT NULL,
            prev_hash TEXT NOT NULL,
            entry_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TRIGGER IF NOT EXISTS trg_events_no_update
        BEFORE UPDATE ON events
        BEGIN
            SELECT RAISE(ABORT, 'events table is append-only and immutable');
        END;

        CREATE TRIGGER IF NOT EXISTS trg_events_no_delete
        BEFORE DELETE ON events
        BEGIN
            SELECT RAISE(ABORT, 'events table is append-only and immutable');
        END;

        CREATE TRIGGER IF NOT EXISTS trg_security_audit_no_update
        BEFORE UPDATE ON security_audit_log
        BEGIN
            SELECT RAISE(ABORT, 'security_audit_log table is append-only and immutable');
        END;

        CREATE TRIGGER IF NOT EXISTS trg_security_audit_no_delete
        BEFORE DELETE ON security_audit_log
        BEGIN
            SELECT RAISE(ABORT, 'security_audit_log table is append-only and immutable');
        END;
        """,
    ),
    Migration(
        version=3,
        name="003_private_media_registry_entitlements_and_delivery_logs",
        up_sql="""
        CREATE TABLE IF NOT EXISTS media_objects (
            asset_id TEXT PRIMARY KEY,
            work_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            storage_relpath TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            content_type TEXT NOT NULL DEFAULT 'audio/mpeg',
            rights_grant_id TEXT NOT NULL,
            rights_grant_version INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'published',
            cache_epoch INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS user_entitlements (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            work_id TEXT NOT NULL,
            allow_stream INTEGER NOT NULL DEFAULT 1,
            allow_offline INTEGER NOT NULL DEFAULT 0,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS media_delivery_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id TEXT NOT NULL,
            asset_id TEXT NOT NULL,
            action TEXT NOT NULL,
            status_code INTEGER NOT NULL,
            bytes_served INTEGER NOT NULL DEFAULT 0,
            detail TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=4,
        name="004_playback_progress_library_and_offline_leases",
        up_sql="""
        ALTER TABLE runs ADD COLUMN position_ms INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE runs ADD COLUMN playback_speed REAL NOT NULL DEFAULT 1.0;

        CREATE TABLE IF NOT EXISTS user_library (
            user_id TEXT NOT NULL,
            work_id TEXT NOT NULL,
            followed INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, work_id)
        );

        CREATE TABLE IF NOT EXISTS offline_leases (
            id TEXT PRIMARY KEY,
            actor_id TEXT NOT NULL,
            asset_id TEXT NOT NULL REFERENCES media_objects(asset_id),
            work_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            rights_grant_version INTEGER NOT NULL,
            cache_epoch INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=5,
        name="005_narrative_drafts_and_generation_audit",
        up_sql="""
        CREATE TABLE IF NOT EXISTS narrative_drafts (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL REFERENCES runs(id),
            actor_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            prompt_version TEXT NOT NULL,
            prompt_digest TEXT NOT NULL,
            status TEXT NOT NULL,
            plan_json TEXT,
            draft_json TEXT,
            narration_text TEXT NOT NULL,
            validation_errors_json TEXT NOT NULL DEFAULT '[]',
            moderation_json TEXT NOT NULL DEFAULT '{}',
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            estimated_usd REAL NOT NULL DEFAULT 0.0,
            retry_count INTEGER NOT NULL DEFAULT 0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            requires_human_review INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(run_id, idempotency_key)
        );
        """,
    ),
    Migration(
        version=6,
        name="006_tts_jobs_cache_and_quarantine",
        up_sql="""
        CREATE TABLE IF NOT EXISTS tts_jobs (
            id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE NOT NULL,
            actor_id TEXT NOT NULL,
            work_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            rights_grant_id TEXT NOT NULL,
            rights_grant_version INTEGER NOT NULL,
            cache_key TEXT NOT NULL,
            cache_scope TEXT NOT NULL,
            provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            voice_id TEXT NOT NULL,
            locale TEXT NOT NULL,
            characters_billed INTEGER NOT NULL,
            estimated_usd REAL NOT NULL,
            first_audio_ms INTEGER NOT NULL,
            duration_ms INTEGER NOT NULL,
            codec TEXT NOT NULL,
            loudness_lufs REAL NOT NULL,
            sha256 TEXT NOT NULL,
            transcript_segments_json TEXT NOT NULL,
            status TEXT NOT NULL,
            retry_count INTEGER NOT NULL DEFAULT 0,
            cache_hit INTEGER NOT NULL DEFAULT 0,
            provenance_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS tts_cache (
            cache_key TEXT PRIMARY KEY,
            cache_scope TEXT NOT NULL,
            owner_actor_id TEXT,
            rights_grant_id TEXT NOT NULL,
            rights_grant_version INTEGER NOT NULL,
            provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            voice_id TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            duration_ms INTEGER NOT NULL,
            codec TEXT NOT NULL,
            loudness_lufs REAL NOT NULL,
            characters_billed INTEGER NOT NULL,
            transcript_segments_json TEXT NOT NULL,
            provenance_json TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS quarantined_audio_uploads (
            id TEXT PRIMARY KEY,
            work_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            uploader_id TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'human_narration',
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            mime_type TEXT NOT NULL,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            loudness_lufs REAL NOT NULL DEFAULT -16.0,
            clipping_detected INTEGER NOT NULL DEFAULT 0,
            qc_status TEXT NOT NULL DEFAULT 'quarantine',
            qc_notes TEXT NOT NULL DEFAULT '',
            rights_grant_id TEXT,
            reviewer_id TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=7,
        name="007_cms_studio_and_publishing_gates",
        up_sql="""
        CREATE TABLE IF NOT EXISTS cms_invitations (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            target_role TEXT NOT NULL,
            invited_by TEXT NOT NULL,
            token_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS cms_works (
            id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            genre TEXT NOT NULL,
            locale TEXT NOT NULL DEFAULT 'vi-VN',
            mode TEXT NOT NULL DEFAULT 'interactive',
            age_rating TEXT NOT NULL DEFAULT '16+',
            status TEXT NOT NULL DEFAULT 'draft',
            active_edition_id TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS cms_editions (
            id TEXT PRIMARY KEY,
            work_id TEXT NOT NULL REFERENCES cms_works(id),
            version INTEGER NOT NULL,
            author_id TEXT NOT NULL,
            world_bible_version INTEGER NOT NULL DEFAULT 1,
            story_json TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            rights_grant_id TEXT,
            rights_evidence_sha256 TEXT,
            rights_reviewer_id TEXT,
            rights_approved_at TEXT,
            moderation_reviewer_id TEXT,
            moderation_status TEXT NOT NULL DEFAULT 'pending',
            moderation_age_rating TEXT,
            moderation_notes TEXT NOT NULL DEFAULT '',
            publish_state TEXT NOT NULL DEFAULT 'draft',
            scheduled_publish_at TEXT,
            published_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(work_id, version)
        );

        CREATE TABLE IF NOT EXISTS cms_publish_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_id TEXT NOT NULL,
            edition_id TEXT,
            actor_id TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            action TEXT NOT NULL,
            detail TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TRIGGER IF NOT EXISTS trg_cms_publish_audit_no_update
        BEFORE UPDATE ON cms_publish_audit
        BEGIN
            SELECT RAISE(ABORT, 'cms_publish_audit table is append-only and immutable');
        END;

        CREATE TRIGGER IF NOT EXISTS trg_cms_publish_audit_no_delete
        BEFORE DELETE ON cms_publish_audit
        BEGIN
            SELECT RAISE(ABORT, 'cms_publish_audit table is append-only and immutable');
        END;

        CREATE TABLE IF NOT EXISTS content_reports (
            id TEXT PRIMARY KEY,
            work_id TEXT NOT NULL,
            edition_id TEXT,
            reporter_id TEXT NOT NULL,
            category TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=8,
        name="008_edition_schema_versions_and_run_forks",
        up_sql="""
        ALTER TABLE editions ADD COLUMN graph_schema_version INTEGER NOT NULL DEFAULT 1;
        ALTER TABLE editions ADD COLUMN edition_mode TEXT NOT NULL DEFAULT 'interactive';
        ALTER TABLE editions ADD COLUMN ai_derivative_allowed INTEGER NOT NULL DEFAULT 1;

        ALTER TABLE runs ADD COLUMN parent_run_id TEXT;
        ALTER TABLE runs ADD COLUMN forked_from_version INTEGER;

        ALTER TABLE events ADD COLUMN event_schema_version INTEGER NOT NULL DEFAULT 1;

        CREATE TABLE IF NOT EXISTS run_edition_migrations (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL REFERENCES runs(id),
            from_edition_id TEXT NOT NULL,
            to_edition_id TEXT NOT NULL,
            scene_mapping_json TEXT NOT NULL DEFAULT '{}',
            migrated_by TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=9,
        name="009_telemetry_cost_ledger_and_kill_switches",
        up_sql="""
        CREATE TABLE IF NOT EXISTS user_privacy_preferences (
            actor_id TEXT PRIMARY KEY,
            analytics_opt_out INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS telemetry_events (
            id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            actor_hash TEXT NOT NULL,
            platform TEXT NOT NULL,
            app_version TEXT NOT NULL,
            work_id TEXT,
            edition_id TEXT,
            scene_id TEXT,
            network_class TEXT,
            properties_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS ai_cost_ledger (
            id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE NOT NULL,
            actor_id TEXT NOT NULL,
            user_segment TEXT NOT NULL DEFAULT 'free',
            run_id TEXT,
            provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            pricing_version TEXT NOT NULL,
            operation TEXT NOT NULL,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            tts_characters INTEGER NOT NULL DEFAULT 0,
            gpu_seconds REAL NOT NULL DEFAULT 0.0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'completed',
            estimated_usd REAL NOT NULL,
            estimated_vnd REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TRIGGER IF NOT EXISTS trg_ai_cost_ledger_no_update
        BEFORE UPDATE ON ai_cost_ledger
        BEGIN
            SELECT RAISE(ABORT, 'ai_cost_ledger table is append-only and immutable');
        END;

        CREATE TRIGGER IF NOT EXISTS trg_ai_cost_ledger_no_delete
        BEFORE DELETE ON ai_cost_ledger
        BEGIN
            SELECT RAISE(ABORT, 'ai_cost_ledger table is append-only and immutable');
        END;

        CREATE TABLE IF NOT EXISTS feature_kill_switches (
            key TEXT PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 0,
            reason TEXT NOT NULL DEFAULT '',
            updated_by TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS provider_circuit_state (
            provider TEXT PRIMARY KEY,
            consecutive_failures INTEGER NOT NULL DEFAULT 0,
            state TEXT NOT NULL DEFAULT 'closed',
            opened_at TEXT,
            cooldown_seconds INTEGER NOT NULL DEFAULT 60,
            last_error TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS alert_incidents (
            id TEXT PRIMARY KEY,
            severity TEXT NOT NULL,
            alert_code TEXT NOT NULL,
            summary TEXT NOT NULL,
            runbook_ref TEXT NOT NULL,
            metric_value REAL NOT NULL,
            threshold_value REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ),
    Migration(
        version=10,
        name="010_audiobook_divergences",
        up_sql="""
        CREATE TABLE IF NOT EXISTS audiobook_divergences (
            id TEXT PRIMARY KEY,
            idempotency_key TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            work_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            pause_ms INTEGER NOT NULL DEFAULT 0,
            parent_divergence_id TEXT,
            user_prompt TEXT NOT NULL,
            canon_context_digest TEXT NOT NULL,
            canon_summary_json TEXT NOT NULL,
            provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            scene_title TEXT NOT NULL,
            what_if_premise TEXT NOT NULL,
            canon_anchor TEXT NOT NULL,
            narration_text TEXT NOT NULL,
            characters_present_json TEXT NOT NULL DEFAULT '[]',
            suggested_followups_json TEXT NOT NULL DEFAULT '[]',
            transcript_segments_json TEXT NOT NULL DEFAULT '[]',
            audio_filename TEXT NOT NULL,
            audio_sha256 TEXT NOT NULL,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            voice_mode TEXT NOT NULL DEFAULT 'fallback_tone_wav',
            status TEXT NOT NULL DEFAULT 'validated',
            fallback_reason TEXT,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            estimated_usd REAL NOT NULL DEFAULT 0.0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(actor_id, idempotency_key)
        );
        """,
    ),
)


def _migration_checksum(sql: str) -> str:
    normalized = "\n".join(line.strip() for line in sql.strip().splitlines() if line.strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _ensure_column(con: sqlite3.Connection, table: str, column: str, ddl_type: str) -> None:
    cols = {row[1] for row in con.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def apply_migrations(con: sqlite3.Connection) -> list[int]:
    """Apply pending migrations idempotently and verify applied migration checksums."""
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    applied_rows = con.execute(
        "SELECT version, name, checksum FROM schema_migrations ORDER BY version"
    ).fetchall()
    applied = {row[0]: (row[1], row[2]) for row in applied_rows}
    newly_applied: list[int] = []

    for m in MIGRATIONS:
        csum = _migration_checksum(m.up_sql)
        if m.version in applied:
            existing_name, existing_csum = applied[m.version]
            if existing_name != m.name or existing_csum != csum:
                raise RuntimeError(
                    f"Migration {m.version} ({m.name}) checksum mismatch against applied DB"
                )
            continue
        con.executescript(m.up_sql)
        # Ensure columns exist when upgrading a legacy pre-T003 SQLite file
        if m.version == 1:
            _ensure_column(
                con,
                "runs",
                "edition_id",
                "TEXT NOT NULL DEFAULT 'ben-kia-canh-cua-ed1'",
            )
            _ensure_column(con, "runs", "state_checksum", "TEXT NOT NULL DEFAULT ''")
            _ensure_column(con, "events", "event_hash", "TEXT NOT NULL DEFAULT ''")
        con.execute(
            "INSERT INTO schema_migrations(version, name, checksum) VALUES(?, ?, ?)",
            (m.version, m.name, csum),
        )
        newly_applied.append(m.version)

    return newly_applied


def postgres_target_ddl() -> str:
    """Return the canonical PostgreSQL production DDL with Row-Level Security (RLS) policies."""
    return """
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'listener',
    display_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS device_sessions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id),
    device_name TEXT NOT NULL,
    refresh_token_hash TEXT NOT NULL,
    access_jti TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS editions (
    id TEXT PRIMARY KEY,
    work_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    content_sha256 CHAR(64) NOT NULL,
    story_json JSONB NOT NULL,
    published_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS runs (
    id UUID PRIMARY KEY,
    story_id TEXT NOT NULL,
    edition_id TEXT NOT NULL REFERENCES editions(id),
    user_id TEXT NOT NULL,
    scene_id TEXT NOT NULL,
    flags_json JSONB NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    state_checksum CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS events (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs(id),
    idem_key TEXT NOT NULL,
    from_scene TEXT NOT NULL,
    to_scene TEXT NOT NULL,
    choice_id TEXT NOT NULL,
    response_json JSONB NOT NULL,
    event_hash CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, idem_key)
);

ALTER TABLE runs ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_runs ON runs
    USING (user_id = current_setting('app.current_user_id', true));

ALTER TABLE events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_events ON events
    USING (
        run_id IN (
            SELECT id FROM runs WHERE user_id = current_setting('app.current_user_id', true)
        )
    );
""".strip()
