"""Immutable edition versioning, deep branching graph validator, passive routes, and run forks.

Implements T009 (`CAT-03`, `INT-08`, `INT-09`, `INT-11`, `INT-13`, `INT-17`, `INT-18`):
- Deep state-space graph validator catching dangling targets, unreachable nodes, terminal-less
  cycles/deadlocks, and unsatisfiable preconditions.
- Fixed vs interactive edition metadata (`edition_mode`, `graph_schema_version`, `ai_derivative_allowed`).
- Passive authored default progression (`INT-09`) for hands-free listening.
- Non-destructive versioned run rewind / what-if fork (`INT-13`, `INT-17`) preserving prior runs.
- Explicit run edition migration with strict compatibility validation.
"""
from __future__ import annotations

import hashlib
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from audioverse.content import ContentError, validate_story
from audioverse.engine import default_choice_id, options, transition
from audioverse.storage import (
    RunNotFound,
    _connect,
    _resolve_edition_story,
    _run_output,
    choose,
    compute_event_hash,
    compute_state_checksum,
)

CURRENT_GRAPH_SCHEMA_VERSION = 1
CURRENT_EVENT_SCHEMA_VERSION = 1


class VersioningError(RuntimeError):
    """Typed graph validation, fork, or edition migration failure."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 422,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


@dataclass(frozen=True)
class GraphValidationReport:
    valid: bool
    graph_schema_version: int
    scene_count: int
    reachable_scenes: tuple[str, ...]
    unreachable_scenes: tuple[str, ...]
    endings: tuple[str, ...]
    dead_end_cycles: tuple[str, ...]
    unsatisfiable_choices: tuple[str, ...]
    meaningful_consequence_edges: int
    passive_default_path: tuple[str, ...]
    errors: tuple[str, ...]


def validate_branching_graph(
    story: dict[str, Any],
    *,
    max_states: int = 4096,
) -> GraphValidationReport:
    """Exhaustively analyze a branching story graph for structural, reachability, and cycle defects."""
    try:
        validate_story(story)
    except ContentError as exc:
        raise VersioningError("GRAPH_SCHEMA_INVALID", str(exc), status_code=422) from None

    scenes: dict[str, Any] = story["scenes"]
    start = story["start_scene"]
    graph_ver = int(story.get("graph_schema_version", CURRENT_GRAPH_SCHEMA_VERSION))

    # 1. State-space BFS: node = (scene_id, frozenset(active_flags))
    State = tuple[str, frozenset[str]]
    start_state: State = (start, frozenset())
    visited: set[State] = {start_state}
    queue: deque[State] = deque([start_state])
    forward_edges: dict[State, list[State]] = {}
    reverse_edges: dict[State, list[State]] = {}
    reached_scenes: set[str] = {start}
    satisfied_choices: set[str] = set()
    terminal_states: set[State] = set()
    terminal_scenes: set[str] = set()

    while queue and len(visited) <= max_states:
        cur = queue.popleft()
        sid, flag_set = cur
        flags_dict = {f: True for f in flag_set}
        opts = options(story, sid, flags_dict)
        if not opts:
            if len(scenes[sid].get("choices", [])) == 0:
                terminal_states.add(cur)
                terminal_scenes.add(sid)
            forward_edges[cur] = []
            continue

        next_states: list[State] = []
        for opt in opts:
            cid = opt["id"]
            satisfied_choices.add(cid)
            tr = transition(story, sid, cid, flags_dict)
            nxt: State = (tr.target, frozenset(k for k, v in tr.flags.items() if v))
            next_states.append(nxt)
            reverse_edges.setdefault(nxt, []).append(cur)
            reached_scenes.add(tr.target)
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
        forward_edges[cur] = next_states

    # 2. Reverse BFS from terminal ending states to detect dead-end cycles / locked non-ending scenes
    can_reach_ending: set[State] = set(terminal_states)
    rev_q: deque[State] = deque(terminal_states)
    while rev_q:
        st = rev_q.popleft()
        for prev in reverse_edges.get(st, []):
            if prev not in can_reach_ending:
                can_reach_ending.add(prev)
                rev_q.append(prev)

    dead_end_scenes = sorted({st[0] for st in visited if st not in can_reach_ending})
    unreachable = sorted(set(scenes.keys()) - reached_scenes)

    all_choice_ids = {
        c["id"] for sc in scenes.values() for c in sc.get("choices", [])
    }
    unsatisfiable = sorted(all_choice_ids - satisfied_choices)

    # 3. Meaningful branch consequences (`INT-11`): choices setting flags actually consumed by requires/notes
    referenced_flags: set[str] = set()
    for sc in scenes.values():
        for ch in sc.get("choices", []):
            referenced_flags.update(ch.get("requires", []))
        for note in sc.get("conditional_notes", []):
            referenced_flags.update(note.get("requires", []))

    meaningful_edges = 0
    for sc in scenes.values():
        choices = sc.get("choices", [])
        targets = {c["target"] for c in choices}
        for ch in choices:
            if (set(ch.get("set_flags", [])) & referenced_flags) or len(targets) > 1:
                meaningful_edges += 1

    # 4. Passive authored default route (`INT-09`)
    passive_path: list[str] = [start]
    p_flags: dict[str, bool] = {}
    p_seen: set[State] = {(start, frozenset())}
    p_cur = start
    passive_loop = False
    while True:
        cid = default_choice_id(story, p_cur, p_flags)
        if cid is None:
            break
        tr = transition(story, p_cur, cid, p_flags)
        p_cur = tr.target
        p_flags = tr.flags
        passive_path.append(p_cur)
        st_key = (p_cur, frozenset(k for k, v in p_flags.items() if v))
        if st_key in p_seen:
            passive_loop = True
            break
        p_seen.add(st_key)

    errors: list[str] = []
    if unreachable:
        errors.append(f"UNREACHABLE_SCENES: {', '.join(unreachable)}")
    if not terminal_scenes:
        errors.append("NO_REACHABLE_ENDINGS: story has no terminal ending scene")
    if dead_end_scenes:
        errors.append(f"DEAD_END_OR_CYCLE_SCENES: {', '.join(dead_end_scenes)}")
    if unsatisfiable:
        errors.append(f"UNSATISFIABLE_CHOICES: {', '.join(unsatisfiable)}")
    if passive_loop or p_cur not in terminal_scenes:
        errors.append("PASSIVE_DEFAULT_ROUTE_NON_TERMINAL: passive default path does not reach an ending")

    return GraphValidationReport(
        valid=len(errors) == 0,
        graph_schema_version=graph_ver,
        scene_count=len(scenes),
        reachable_scenes=tuple(sorted(reached_scenes)),
        unreachable_scenes=tuple(unreachable),
        endings=tuple(sorted(terminal_scenes)),
        dead_end_cycles=tuple(dead_end_scenes),
        unsatisfiable_choices=tuple(unsatisfiable),
        meaningful_consequence_edges=meaningful_edges,
        passive_default_path=tuple(passive_path),
        errors=tuple(errors),
    )


def register_versioned_edition(
    db_path: Path,
    story: dict[str, Any],
    *,
    edition_id: str,
    version: int,
    graph_schema_version: int = CURRENT_GRAPH_SCHEMA_VERSION,
    edition_mode: Literal["fixed", "interactive"] = "interactive",
    ai_derivative_allowed: bool | None = None,
) -> dict[str, Any]:
    """Register an immutable edition with distinct fixed/interactive mode and schema version (`CAT-03`)."""
    report = validate_branching_graph(story)
    if not report.valid:
        raise VersioningError(
            "EDITION_GRAPH_INVALID",
            "; ".join(report.errors),
            status_code=422,
            details={"errors": list(report.errors)},
        )
    allow_ai = (
        (edition_mode == "interactive")
        if ai_derivative_allowed is None
        else ai_derivative_allowed
    )
    if edition_mode == "fixed" and allow_ai:
        raise VersioningError(
            "FIXED_EDITION_AI_FORBIDDEN",
            "Fixed library edition cannot enable interactive AI derivative generation",
            status_code=422,
        )
    story_copy = dict(story)
    story_copy["edition_id"] = edition_id
    story_copy["graph_schema_version"] = graph_schema_version
    serialized = json.dumps(story_copy, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    with _connect(db_path) as con:
        existing = con.execute(
            "SELECT content_sha256 FROM editions WHERE id=?", (edition_id,)
        ).fetchone()
        if existing is not None and existing["content_sha256"] != digest:
            raise VersioningError(
                "EDITION_IMMUTABLE_CONFLICT",
                f"Edition '{edition_id}' already exists with a different content hash",
                status_code=409,
            )
        con.execute(
            """
            INSERT INTO editions(
                id, work_id, version, content_sha256, story_json,
                graph_schema_version, edition_mode, ai_derivative_allowed
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO NOTHING
            """,
            (
                edition_id,
                story["id"],
                version,
                digest,
                serialized,
                graph_schema_version,
                edition_mode,
                int(allow_ai),
            ),
        )
    return {
        "edition_id": edition_id,
        "work_id": story["id"],
        "version": version,
        "graph_schema_version": graph_schema_version,
        "edition_mode": edition_mode,
        "ai_derivative_allowed": allow_ai,
        "content_sha256": digest,
    }


def list_work_editions(db_path: Path, work_id: str) -> list[dict[str, Any]]:
    with _connect(db_path) as con:
        rows = con.execute(
            """
            SELECT id, work_id, version, content_sha256, graph_schema_version,
                   edition_mode, ai_derivative_allowed, published_at
            FROM editions
            WHERE work_id=?
            ORDER BY version ASC, id ASC
            """,
            (work_id,),
        ).fetchall()
    return [
        {
            "edition_id": r["id"],
            "work_id": r["work_id"],
            "version": int(r["version"]),
            "content_sha256": r["content_sha256"],
            "graph_schema_version": int(r["graph_schema_version"]),
            "edition_mode": r["edition_mode"],
            "ai_derivative_allowed": bool(r["ai_derivative_allowed"]),
            "published_at": r["published_at"],
        }
        for r in rows
    ]


def apply_passive_next(
    db_path: Path,
    fallback_story: dict[str, Any],
    actor_id: str,
    run_id: str,
    *,
    expected_version: int,
    idempotency_key: str,
) -> dict[str, Any]:
    """Advance run along its passive authored default choice (`INT-09`)."""
    with _connect(db_path) as con:
        row = con.execute(
            "SELECT * FROM runs WHERE id=? AND demo_actor=?",
            (run_id, actor_id),
        ).fetchone()
        if row is None:
            raise RunNotFound()
        pinned_story = _resolve_edition_story(con, row["edition_id"], fallback_story)
        flags = json.loads(row["flags_json"])
        cid = default_choice_id(pinned_story, row["scene_id"], flags)
        if cid is None:
            raise VersioningError(
                "RUN_ALREADY_AT_ENDING",
                "Current scene is a terminal ending with no passive next choice",
                status_code=422,
            )
    return choose(
        db_path,
        pinned_story,
        actor_id,
        run_id,
        cid,
        expected_version,
        idempotency_key,
    )


def fork_run_at_version(
    db_path: Path,
    fallback_story: dict[str, Any],
    actor_id: str,
    source_run_id: str,
    *,
    target_version: int,
) -> dict[str, Any]:
    """Create a non-destructive rewind / what-if fork at `target_version` (`INT-13`, `INT-17`)."""
    if target_version < 0:
        raise VersioningError("INVALID_FORK_VERSION", "target_version must be >= 0", 422)

    new_run_id = str(uuid4())
    with _connect(db_path) as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            src = con.execute(
                "SELECT * FROM runs WHERE id=? AND demo_actor=?",
                (source_run_id, actor_id),
            ).fetchone()
            if src is None:
                raise RunNotFound()
            if target_version > int(src["version"]):
                raise VersioningError(
                    "FORK_VERSION_OUT_OF_RANGE",
                    f"target_version {target_version} exceeds source run version {src['version']}",
                    422,
                )

            ed_id = str(src["edition_id"])
            pinned_story = _resolve_edition_story(con, ed_id, fallback_story)
            src_events = con.execute(
                "SELECT * FROM events WHERE run_id=? ORDER BY id ASC LIMIT ?",
                (source_run_id, target_version),
            ).fetchall()

            scene_id = pinned_story["start_scene"]
            flags: dict[str, bool] = {}
            init_csum = compute_state_checksum(ed_id, scene_id, 0, flags)
            prev_hash = "0" * 64

            con.execute(
                """
                INSERT INTO runs(
                    id, story_id, edition_id, demo_actor, scene_id, flags_json,
                    version, state_checksum, parent_run_id, forked_from_version
                ) VALUES(?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    new_run_id,
                    src["story_id"],
                    ed_id,
                    actor_id,
                    scene_id,
                    "{}",
                    init_csum,
                    source_run_id,
                    target_version,
                ),
            )
            con.execute(
                """
                INSERT INTO story_snapshots(
                    run_id, edition_id, version, scene_id, flags_json, state_checksum, last_event_hash
                ) VALUES(?, ?, 0, ?, '{}', ?, ?)
                """,
                (new_run_id, ed_id, scene_id, init_csum, prev_hash),
            )

            version = 0
            for idx, ev in enumerate(src_events, start=1):
                tr = transition(pinned_story, scene_id, ev["choice_id"], flags)
                version = idx
                flags = tr.flags
                flags_ser = json.dumps(flags, ensure_ascii=False, sort_keys=True)
                state_csum = compute_state_checksum(ed_id, tr.target, version, flags)
                ev_hash = compute_event_hash(
                    prev_hash,
                    new_run_id,
                    scene_id,
                    tr.target,
                    ev["choice_id"],
                    version,
                    flags,
                )
                con.execute(
                    """
                    UPDATE runs
                    SET scene_id=?, flags_json=?, version=?, state_checksum=?, updated_at=CURRENT_TIMESTAMP
                    WHERE id=?
                    """,
                    (tr.target, flags_ser, version, state_csum, new_run_id),
                )
                updated_row = con.execute("SELECT * FROM runs WHERE id=?", (new_run_id,)).fetchone()
                resp = _run_output(updated_row, pinned_story)
                con.execute(
                    """
                    INSERT INTO events(
                        run_id, idem_key, from_scene, to_scene, choice_id,
                        response_json, event_hash, event_schema_version
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_run_id,
                        f"fork-{source_run_id[:8]}-v{version}",
                        scene_id,
                        tr.target,
                        ev["choice_id"],
                        json.dumps(resp, ensure_ascii=False),
                        ev_hash,
                        CURRENT_EVENT_SCHEMA_VERSION,
                    ),
                )
                con.execute(
                    """
                    INSERT INTO story_snapshots(
                        run_id, edition_id, version, scene_id, flags_json, state_checksum, last_event_hash
                    ) VALUES(?, ?, ?, ?, ?, ?, ?)
                    """,
                    (new_run_id, ed_id, version, tr.target, flags_ser, state_csum, ev_hash),
                )
                prev_hash = ev_hash
                scene_id = tr.target

            final_row = con.execute("SELECT * FROM runs WHERE id=?", (new_run_id,)).fetchone()
            con.execute("COMMIT")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise

    out = _run_output(final_row, pinned_story)
    out["parent_run_id"] = source_run_id
    out["forked_from_version"] = target_version
    return out


def migrate_run_edition(
    db_path: Path,
    actor_id: str,
    run_id: str,
    *,
    target_edition_id: str,
    scene_mapping: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Explicitly migrate a run to a compatible edition or fail closed on structural mismatch (T009)."""
    mapping = scene_mapping or {}
    with _connect(db_path) as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            run_row = con.execute(
                "SELECT * FROM runs WHERE id=? AND demo_actor=?",
                (run_id, actor_id),
            ).fetchone()
            if run_row is None:
                raise RunNotFound()

            target_ed = con.execute(
                "SELECT * FROM editions WHERE id=?",
                (target_edition_id,),
            ).fetchone()
            if target_ed is None:
                raise VersioningError("TARGET_EDITION_NOT_FOUND", "Target edition not found", 404)
            if target_ed["work_id"] != run_row["story_id"]:
                raise VersioningError(
                    "EDITION_WORK_MISMATCH",
                    "Target edition belongs to a different story work",
                    409,
                )

            target_story = json.loads(target_ed["story_json"])
            cur_scene = str(run_row["scene_id"])
            mapped_scene = mapping.get(cur_scene, cur_scene)
            if mapped_scene not in target_story["scenes"]:
                raise VersioningError(
                    "EDITION_MIGRATION_INCOMPATIBLE",
                    f"Scene '{mapped_scene}' does not exist in target edition '{target_edition_id}'",
                    409,
                )

            # Verify event-ledger replay compatibility on target edition when no scene remap is needed
            events = con.execute(
                "SELECT * FROM events WHERE run_id=? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
            if not mapping and events:
                sim_scene = target_story["start_scene"]
                sim_flags: dict[str, bool] = {}
                for ev in events:
                    try:
                        tr = transition(target_story, sim_scene, ev["choice_id"], sim_flags)
                    except Exception as exc:
                        raise VersioningError(
                            "EDITION_MIGRATION_INCOMPATIBLE",
                            f"Event choice '{ev['choice_id']}' cannot replay on target edition: {exc}",
                            409,
                        ) from None
                    sim_scene = tr.target
                    sim_flags = tr.flags
                if sim_scene != mapped_scene:
                    raise VersioningError(
                        "EDITION_MIGRATION_INCOMPATIBLE",
                        f"Replay target '{sim_scene}' differs from current scene '{mapped_scene}'",
                        409,
                    )

            flags = json.loads(run_row["flags_json"])
            new_csum = compute_state_checksum(
                target_edition_id, mapped_scene, int(run_row["version"]), flags
            )
            mig_id = f"mig-{uuid4().hex[:14]}"
            con.execute(
                """
                UPDATE runs
                SET edition_id=?, scene_id=?, state_checksum=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
                """,
                (target_edition_id, mapped_scene, new_csum, run_id),
            )
            con.execute(
                """
                INSERT INTO run_edition_migrations(
                    id, run_id, from_edition_id, to_edition_id, scene_mapping_json, migrated_by
                ) VALUES(?, ?, ?, ?, ?, ?)
                """,
                (
                    mig_id,
                    run_id,
                    run_row["edition_id"],
                    target_edition_id,
                    json.dumps(mapping, ensure_ascii=False, sort_keys=True),
                    actor_id,
                ),
            )
            updated = con.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            con.execute("COMMIT")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise

    out = _run_output(updated, target_story)
    out["migration_id"] = mig_id
    out["previous_edition_id"] = run_row["edition_id"]
    return out
