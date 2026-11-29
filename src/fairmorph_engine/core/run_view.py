"""Read a verified RUN for people: its decisions, counts and individual audit entries.

``show_run`` verifies the RUN first, then returns what a result and audit view
needs: the RUN manifest facts, the confirmations it relied on, the audit summary
per field and step, the individual audit entries with their source file, row and
column, and the exports made from it. It changes nothing.
"""

import json
from pathlib import Path

import polars as pl

from fairmorph_engine.core.export import validate_contract, verified_run

DEFAULT_LIMIT = 1000


def _source_names(project: Path) -> dict[str, list[str]]:
    """Original file names per source object, from the import records."""
    names: dict[str, set[str]] = {}
    imports = project / "imports"
    if imports.is_dir():
        for entry in sorted(imports.iterdir()):
            record_file = entry / "manifest.json"
            if entry.is_symlink() or not record_file.is_file():
                continue
            record = json.loads(record_file.read_text(encoding="utf-8"))
            validate_contract("import", record)
            names.setdefault(record["sha256"], set()).add(record["original_name"])
    return {sha: sorted(values) for sha, values in names.items()}


def _exports(project: Path, run_id: str) -> list[dict]:
    found = []
    root = project / "exports"
    if not root.is_dir():
        return found
    for entry in sorted(root.iterdir()):
        record_file = entry / "export-manifest.json"
        if entry.name.startswith(".") or entry.is_symlink() or not record_file.is_file():
            continue
        record = json.loads(record_file.read_text(encoding="utf-8"))
        validate_contract("export", record)
        if record["source_run_id"] == run_id:
            found.append(
                {
                    "export_id": record["export_id"],
                    "profile_id": record["profile_id"],
                    "created_at": record["created_at"],
                    "artifacts": [item["path"] for item in record["artifacts"]],
                }
            )
    return found


def show_run(project: Path, run_id: str, limit: int = DEFAULT_LIMIT) -> dict:
    """Return the verified RUN with its confirmations, audit summary and audit entries."""
    if limit < 0:
        raise ValueError("The entry limit must not be negative")
    run_dir, manifest = verified_run(project, run_id)
    snapshot = json.loads((run_dir / "inputs.snapshot.json").read_text(encoding="utf-8"))
    summary = json.loads((run_dir / "audit" / "summary.json").read_text(encoding="utf-8"))
    config = json.loads((run_dir / "configuration.snapshot.json").read_text(encoding="utf-8"))
    names = _source_names(project)
    sources = [
        {**pin, "original_names": names.get(pin["sha256"], [])} for pin in summary["sources"]
    ]
    values = pl.read_parquet(run_dir / "audit" / "values.parquet")
    entries = []
    for row in values.head(limit).iter_rows(named=True):
        before, after = row.pop("before_json"), row.pop("after_json")
        entries.append({**row, "before": json.loads(before), "after": json.loads(after)})
    definitions = {f"{field['resource']}/{field['name']}": field for field in config["fields"]}
    return {
        "run_id": run_id,
        "started_at": manifest["started_at"],
        "engine_version": manifest["engine_version"],
        "rules_sha256": manifest["configuration_sha256"],
        "verified": True,
        "approval": snapshot["approval"],
        "dataset_metadata": snapshot.get("dataset_metadata_snapshot"),
        "sources": sources,
        "fields": [
            {**field, "definition": definitions.get(field["key"])} for field in summary["fields"]
        ],
        "steps": summary["steps"],
        "outputs": summary["outputs"],
        "counts": summary["counts"],
        "has_dwca_mapping": "dwca" in config.get("mappings", {}),
        "entries": entries,
        "entries_total": values.height,
        "exports": _exports(project, run_id),
    }
