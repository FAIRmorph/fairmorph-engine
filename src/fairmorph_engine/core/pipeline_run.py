"""Project-pinned rule file to an immutable RUN/2 with a value-level audit.

A RUN reads the bound source objects, applies the confirmed field definitions,
executes the declarative steps and publishes outputs and audit atomically:

- ``audit/values.parquet``: every changed value, rejected value and finding with
  its source location (spec 2.11, 5.4);
- ``audit/summary.json``: counts per field and per step, the published outputs.
"""

import json
import os
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
from jsonschema import Draft202012Validator, FormatChecker

from fairmorph_engine.core import rules as rule_files
from fairmorph_engine.core.change_audit import ChangeAudit, values_frame
from fairmorph_engine.core.field_values import read_source
from fairmorph_engine.core.pipeline import LINEAGE_PREFIX, execute_pipeline
from fairmorph_engine.core.project import digest
from fairmorph_engine.core.sqlite_connection import connect

TRANSFORMATION_VERSION = rule_files.SCHEMA_VERSION
INPUTS_VERSION = "fairmorph.rules.inputs/1"


def _write_json(path: Path, value: dict) -> None:
    """Write a new JSON artefact; never overwrite an existing one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        json.dump(value, target, sort_keys=True, indent=2, ensure_ascii=False)
        target.write("\n")


def _validate_contract(name: str, document: dict) -> None:
    target = Path(__file__).resolve().parents[1] / "contracts" / f"{name}.schema.json"
    schema = json.loads(target.read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(document)


def validate_pipeline(config):
    """Validate a rule file including optional entity projections and profile bindings."""
    rule_files.validate_rules(config)
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import validate_entities

        validate_entities(config)
    from fairmorph_engine.core.domain_profiles import validate_profile_bindings

    validate_profile_bindings(config)
    if "entities" in config and set(config["outputs"]) & {
        kind.lower() for kind in config["entities"]
    }:
        raise ValueError("Entity output names are reserved for approved projections")


def register_pipeline(project, config):
    validate_pipeline(config)
    if "profile_bindings" in config:
        from fairmorph_engine.core.domain_profiles import resolve_profiles

        resolve_profiles(project, config)
    return rule_files.register_rules(project, config)


def load_pipeline(project, sha):
    config = rule_files.load_rules(project, sha)
    validate_pipeline(config)
    if "profile_bindings" in config:
        from fairmorph_engine.core.domain_profiles import resolve_profiles

        resolve_profiles(project, config)
    return config


def _confirmed_fields(config, approval):
    """Only confirmed field revisions are applied to the data (spec 5.4)."""
    confirmed = {f["key"] for f in approval["fields"] if f["confirmation"] is not None}
    return [f for f in config["fields"] if rule_files.field_key(f) in confirmed]


def load_sources(project, config, fields):
    """Read every bound source object with lineage, the given typed fields and field audit."""
    frames, pins, entries, summaries = {}, [], [], []
    catalog = project / "catalog" / "catalog.sqlite"
    if not catalog.is_file() or catalog.is_symlink():
        raise ValueError("Catalog missing")
    bound = []
    with connect(f"file:{catalog.resolve()}?mode=ro", uri=True) as db:
        for name, binding in sorted(config["resources"].items()):
            row = db.execute(
                "SELECT object_sha256 FROM source_resources WHERE resource_id=?",
                (binding["resource_id"],),
            ).fetchone()
            if row is None:
                raise ValueError("Resource not imported")
            bound.append((name, binding, row[0]))
    for name, binding, sha in bound:
        if len(sha) != 64 or set(sha) - set("0123456789abcdef"):
            raise ValueError("Invalid resource hash")
        relative = f"objects/sha256/{sha[:2]}/{sha}"
        path = project / relative
        if not path.is_file() or path.is_symlink() or digest(path) != sha:
            raise ValueError("Immutable source missing or modified")
        frame, field_entries, field_summaries = read_source(
            name, path, binding["format"], fields, sha
        )
        frames[name] = frame
        entries += field_entries
        summaries += field_summaries
        pins.append(
            {
                "name": name,
                "resource_id": binding["resource_id"],
                "sha256": sha,
                "object_path": relative,
                "format": binding["format"],
            }
        )
    return frames, pins, entries, summaries


def strip_lineage(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.select([c for c in frame.columns if not c.startswith(LINEAGE_PREFIX)])


def resolve_resources(project, config):
    """Return the bound source tables, typed by their confirmed fields, and their pins."""
    approval = rule_files.approval_status(project, rule_files.sha256(config), config)
    frames, pins, _, _ = load_sources(project, config, _confirmed_fields(config, approval))
    return {name: strip_lineage(frame) for name, frame in frames.items()}, pins


def _evaluate(project, sha, config, approval):
    frames, pins, field_entries, field_summaries = load_sources(
        project, config, _confirmed_fields(config, approval)
    )
    audit = ChangeAudit(sha, frames, {pin["name"]: pin["sha256"] for pin in pins})
    tables = execute_pipeline({"steps": config["steps"]}, frames, on_step=audit.observe)
    clean = {name: strip_lineage(frame) for name, frame in tables.items()}
    values = values_frame(field_entries + audit.entries)
    return clean, pins, values, field_summaries, audit.steps


def _summary(sha, approval, pins, field_summaries, steps, values, metrics):
    counts = {summary["key"]: summary for summary in field_summaries}
    fields = [
        {
            "key": field["key"],
            "revision": field["revision"],
            "used_by": field["used_by"],
            "confirmed": field["confirmation"] is not None,
            **{
                k: v
                for k, v in counts.get(field["key"], {}).items()
                if k not in ("key", "revision")
            },
        }
        for field in approval["fields"]
    ]
    kinds = Counter(values.get_column("kind").to_list())
    return {
        "rules_sha256": sha,
        "rule_set_revision": approval["rule_set"]["revision"],
        "sources": pins,
        "fields": fields,
        "steps": steps,
        "outputs": metrics,
        "counts": {kind: kinds.get(kind, 0) for kind in ("changed", "rejected", "finding")},
    }


def execute_pipeline_run(project, sha, emit=lambda *_a, **_k: None):
    config = load_pipeline(project, sha)
    approval = rule_files.require_approval(project, sha, config)
    confirmation = None
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import require_confirmation

        confirmation = require_confirmation(project, sha)
    tables, pins, values, field_summaries, steps = _evaluate(project, sha, config, approval)
    entity_frames = {}
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import (
            project_entities,
            verify_projection_evidence,
        )

        verify_projection_evidence(project, config, tables, confirmation)
        entity_frames = project_entities(config, tables)
    metadata = None
    if "profile_bindings" in config:
        from fairmorph_engine.core.domain_profiles import (
            resolve_profiles,
            validate_entity_profiles,
        )
        from fairmorph_engine.core.metadata_revisions import metadata_snapshot

        resolved = resolve_profiles(project, config)
        validate_entity_profiles(resolved, entity_frames)
        metadata = metadata_snapshot(project, sha, entity_frames=entity_frames)
    relations = None
    if entity_frames:
        from fairmorph_engine.core.relation_assertions import relation_snapshot

        relations = relation_snapshot(project, sha, entity_frames=entity_frames)
    started = datetime.now(UTC).isoformat()
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    staging = project / "runs" / f".pending-{run_id}"
    staging.mkdir(parents=True, exist_ok=False)
    try:
        (staging / "outputs").mkdir()
        (staging / "audit").mkdir()
        (staging / "reports").mkdir()
        metrics = []
        for name in config["outputs"]:
            frame = tables[name]
            frame.write_parquet(staging / "outputs" / f"{name}.parquet")
            metrics.append({"name": name, "rows": frame.height, "columns": frame.columns})
        for kind, frame in entity_frames.items():
            frame.write_parquet(staging / "outputs" / f"{kind.lower()}.parquet")
            metrics.append({"name": kind.lower(), "rows": frame.height, "columns": frame.columns})
        values.write_parquet(staging / "audit" / "values.parquet")
        summary = _summary(sha, approval, pins, field_summaries, steps, values, metrics)
        _write_json(staging / "audit" / "summary.json", summary)
        snapshot = {
            "schema_version": INPUTS_VERSION,
            "configuration_sha256": sha,
            "sources": pins,
            "approval": approval,
        }
        if confirmation is not None:
            snapshot["projection_confirmation"] = confirmation
            snapshot["relations_snapshot"] = relations
        if metadata is not None:
            snapshot["profile_bindings"] = config["profile_bindings"]
            snapshot["metadata_snapshot"] = metadata
        from fairmorph_engine.core.project_metadata import dataset_metadata_snapshot

        dataset_metadata = dataset_metadata_snapshot(project)
        if dataset_metadata is not None:
            snapshot["dataset_metadata_snapshot"] = dataset_metadata
        _write_json(staging / "inputs.snapshot.json", snapshot)
        _write_json(staging / "configuration.snapshot.json", config)
        _write_json(
            staging / "reports" / "quality.json",
            {"outputs": metrics, "counts": summary["counts"]},
        )
        paths = [
            *(f"outputs/{n}.parquet" for n in config["outputs"]),
            *(f"outputs/{k.lower()}.parquet" for k in entity_frames),
            "audit/values.parquet",
            "audit/summary.json",
            "reports/quality.json",
            "inputs.snapshot.json",
            "configuration.snapshot.json",
        ]
        artifacts = [
            {"path": p, "bytes": (staging / p).stat().st_size, "sha256": digest(staging / p)}
            for p in paths
        ]
        manifest = {
            "schema_version": "fairmorph.poc.run/2",
            "run_id": run_id,
            "status": "completed",
            "started_at": started,
            "engine_version": "0.1.0",
            "transformation_version": TRANSFORMATION_VERSION,
            "configuration_sha256": sha,
            "input_snapshot_sha256": digest(staging / "inputs.snapshot.json"),
            "artifacts": artifacts,
        }
        _validate_contract("run-v2", manifest)
        _write_json(staging / "manifest.json", manifest)
        project_file = project / "project.json"
        original = project_file.read_bytes()
        index = json.loads(original)
        index["run_ids"].append(run_id)
        temp = project_file.with_name(f".project.{uuid.uuid4().hex}.tmp")
        published = False
        indexed = False
        try:
            temp.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            with connect(project / "catalog" / "catalog.sqlite") as db:
                db.execute(
                    "INSERT INTO runs VALUES (?, ?, ?)",
                    (run_id, f"runs/{run_id}/manifest.json", "completed"),
                )
                os.replace(staging, project / "runs" / run_id)
                published = True
                os.replace(temp, project_file)
                indexed = True
        except Exception:
            if indexed:
                restore = project_file.with_name(f".project.{uuid.uuid4().hex}.restore")
                restore.write_bytes(original)
                os.replace(restore, project_file)
            if published:
                os.replace(project / "runs" / run_id, staging)
            raise
        finally:
            temp.unlink(missing_ok=True)
        emit(
            "result",
            status="success",
            data={"run_id": run_id, "outputs": metrics, "counts": summary["counts"]},
        )
        return manifest
    except Exception:
        if staging.is_dir():
            (staging / "FAILED").write_text("Run incomplete\n", encoding="utf-8")
        raise


def _verify_approval(project, sha, config, approval):
    """The recorded confirmations must exist and match the pinned revisions."""
    expected = rule_files.approval_status(project, sha, config)
    if (
        approval["rules_sha256"] != sha
        or approval["rule_set"]["revision"] != (expected["rule_set"]["revision"])
    ):
        raise ValueError("RUN approval does not match the rule file")
    if [(f["key"], f["revision"], f["used_by"]) for f in approval["fields"]] != [
        (f["key"], f["revision"], f["used_by"]) for f in expected["fields"]
    ]:
        raise ValueError("RUN approval does not match the field revisions")
    recorded = [("rule_set", approval["rule_set"])] + [
        ("field", field) for field in approval["fields"]
    ]
    for kind, item in recorded:
        if item["confirmation"] is not None and not rule_files.confirmation_exists(
            project, item["confirmation"], kind, item["revision"]
        ):
            raise ValueError("RUN refers to a confirmation that is not in the catalogue")


def verify_pipeline_run(project, run_dir, manifest):
    sha = manifest["configuration_sha256"]
    config = load_pipeline(project, sha)
    saved = json.loads((run_dir / "configuration.snapshot.json").read_text(encoding="utf-8"))
    if saved != config:
        raise ValueError("RUN configuration mismatch")
    snapshot = json.loads((run_dir / "inputs.snapshot.json").read_text(encoding="utf-8"))
    approval = snapshot.get("approval")
    if not isinstance(approval, dict):
        raise ValueError("RUN input snapshot lacks its approval record")
    _verify_approval(project, sha, config, approval)
    tables, pins, values, field_summaries, steps = _evaluate(project, sha, config, approval)
    confirmation = None
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import require_confirmation

        confirmation = require_confirmation(project, sha)
    expected_snapshot = {
        "schema_version": INPUTS_VERSION,
        "configuration_sha256": sha,
        "sources": pins,
        "approval": approval,
    }
    if confirmation is not None:
        expected_snapshot["projection_confirmation"] = confirmation
        expected_snapshot["relations_snapshot"] = snapshot.get("relations_snapshot")
    if "profile_bindings" in config:
        expected_snapshot["profile_bindings"] = config["profile_bindings"]
        expected_snapshot["metadata_snapshot"] = snapshot.get("metadata_snapshot")
    if "dataset_metadata_snapshot" in snapshot:
        from fairmorph_engine.core.project_metadata import dataset_metadata_snapshot

        saved_dataset = snapshot["dataset_metadata_snapshot"]
        if (
            not isinstance(saved_dataset, dict)
            or dataset_metadata_snapshot(project, saved_dataset.get("revision_sha256"))
            != saved_dataset
        ):
            raise ValueError("Historical RUN dataset metadata revision mismatch")
        expected_snapshot["dataset_metadata_snapshot"] = saved_dataset
    if snapshot != expected_snapshot:
        raise ValueError("RUN source pins mismatch")
    reconstructed = {name: tables[name] for name in config["outputs"]}
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import (
            project_entities,
            verify_projection_evidence,
        )

        verify_projection_evidence(project, config, tables, confirmation, historical=True)
        entity_frames = project_entities(config, tables)
        reconstructed.update({kind.lower(): frame for kind, frame in entity_frames.items()})
        from fairmorph_engine.core.relation_assertions import relation_snapshot

        saved_relations = snapshot["relations_snapshot"]
        if (
            not isinstance(saved_relations, dict)
            or relation_snapshot(
                project,
                sha,
                through_sequence=saved_relations["through_sequence"],
                entity_frames=entity_frames,
            )
            != saved_relations
        ):
            raise ValueError("Historical RUN relation snapshot mismatch")
        if "profile_bindings" in config:
            from fairmorph_engine.core.domain_profiles import (
                resolve_profiles,
                validate_entity_profiles,
            )
            from fairmorph_engine.core.metadata_revisions import metadata_snapshot

            validate_entity_profiles(resolve_profiles(project, config), entity_frames)
            saved_metadata = snapshot["metadata_snapshot"]
            if (
                not isinstance(saved_metadata, dict)
                or metadata_snapshot(
                    project,
                    sha,
                    through_sequence=saved_metadata["through_sequence"],
                    entity_frames=entity_frames,
                )
                != saved_metadata
            ):
                raise ValueError("Historical RUN metadata snapshot mismatch")
    for name, frame in reconstructed.items():
        if not frame.equals(pl.read_parquet(run_dir / "outputs" / f"{name}.parquet")):
            raise ValueError("RUN output differs from pinned rule file input")
    if not values.equals(pl.read_parquet(run_dir / "audit" / "values.parquet")):
        raise ValueError("RUN value audit mismatch")
    metrics = [
        {"name": name, "rows": frame.height, "columns": frame.columns}
        for name, frame in reconstructed.items()
    ]
    summary = _summary(sha, approval, pins, field_summaries, steps, values, metrics)
    saved_summary = json.loads((run_dir / "audit" / "summary.json").read_text(encoding="utf-8"))
    if saved_summary != json.loads(json.dumps(summary)):
        raise ValueError("RUN audit summary mismatch")
