"""Project-selected execution entry point; Data Package descriptors remain data-only.

The project must explicitly pin one registered pipeline revision (SHA-256). Nothing
is inferred from catalog ordering, and no caller-supplied runtime config is used.
"""

import json
import os
import uuid
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


def _project_descriptor(project: Path) -> tuple[Path, dict]:
    path = project / "project.json"
    if project.is_symlink() or not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular FAIRmorph project descriptor")
    value = json.loads(path.read_text(encoding="utf-8"))
    schema_path = Path(__file__).resolve().parents[1] / "contracts" / "project.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(value)
    return path, value


def execute_project_run(project: Path, emit=lambda *_a, **_k: None) -> dict:
    """Run only the explicitly selected project pipeline as an immutable RUN/2."""
    _, descriptor = _project_descriptor(project)
    pipeline_sha256 = descriptor.get("active_pipeline_sha256")
    if not pipeline_sha256:
        raise ValueError("Project has no selected pipeline; use select-pipeline first")
    from fairmorph_engine.core.pipeline_run import execute_pipeline_run

    return execute_pipeline_run(project, pipeline_sha256, emit)


def select_project_pipeline(project: Path, pipeline_sha256: str) -> dict:
    """Select an immutable declarative DAG, without inferring catalog ordering."""
    from fairmorph_engine.core.pipeline_run import load_pipeline, resolve_resources

    config = load_pipeline(project, pipeline_sha256)
    if "entities" in config:
        from fairmorph_engine.core.entity_projection import require_confirmation

        require_confirmation(project, pipeline_sha256)
    resolve_resources(project, config)
    path, descriptor = _project_descriptor(project)
    descriptor["active_pipeline_sha256"] = pipeline_sha256
    temporary = path.with_name(f".project.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(
            json.dumps(descriptor, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return {"project_id": descriptor["project_id"], "active_pipeline_sha256": pipeline_sha256}
