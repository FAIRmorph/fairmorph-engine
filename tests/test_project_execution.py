"""Project-driven entry point: explicit selection, no external config and no guessing."""

import json

import pytest
from typer.testing import CliRunner

from fairmorph_engine.cli import app
from fairmorph_engine.core.pipeline_run import register_pipeline
from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.project_execution import execute_project_run, select_project_pipeline


def _pipeline(resource_id):
    return {
        "schema_version": "fairmorph.pipeline/1",
        "resources": {"survey": {"resource_id": resource_id, "format": "csv"}},
        "steps": [
            {
                "id": "select",
                "operator": "table.select/1",
                "inputs": ["survey"],
                "output": "result",
                "parameters": {"columns": ["event"]},
            }
        ],
        "outputs": ["result"],
    }


def test_unselected_project_refuses_to_run(tmp_path, monkeypatch):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    monkeypatch.setattr(
        "fairmorph_engine.core.pipeline_run.execute_pipeline_run",
        lambda *_args, **_kwargs: pytest.fail("Unselected project must not execute"),
    )
    with pytest.raises(ValueError, match="no selected pipeline"):
        execute_project_run(project)
    result = CliRunner().invoke(app, ["run-pipeline", "--project", str(project)])
    assert result.exit_code == 1
    assert '"status": "error"' in result.output
    assert "active_pipeline_sha256" not in json.loads((project / "project.json").read_text())


def test_selection_is_validated_and_atomic(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    original = (project / "project.json").read_bytes()
    with pytest.raises(ValueError, match="SHA-256"):
        select_project_pipeline(project, "../unsafe")
    with pytest.raises(ValueError, match="missing"):
        select_project_pipeline(project, "a" * 64)
    unresolved = register_pipeline(project, _pipeline("not-imported"))["pipeline_sha256"]
    with pytest.raises(ValueError, match="Resource not imported"):
        select_project_pipeline(project, unresolved)
    assert (project / "project.json").read_bytes() == original


def test_selected_pipeline_runs_without_runtime_config(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "survey.csv"
    source.write_text("event,count\ne1,0\n", encoding="utf-8")
    resource = import_resource(project, source, "survey")
    sha = register_pipeline(project, _pipeline(resource["resource_id"]))["pipeline_sha256"]
    selected = select_project_pipeline(project, sha)
    assert selected["active_pipeline_sha256"] == sha
    assert json.loads((project / "project.json").read_text())["active_pipeline_sha256"] == sha
    manifest = execute_project_run(project)
    assert manifest["configuration_sha256"] == sha
    result = CliRunner().invoke(app, ["run-pipeline", "--project", str(project)])
    assert result.exit_code == 0, result.output
    assert json.loads((project / "project.json").read_text())["run_ids"][0] == manifest["run_id"]
