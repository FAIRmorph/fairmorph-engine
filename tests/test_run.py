"""A RUN through project selection, CLI and verification."""

import json

import polars as pl
import pytest
from typer.testing import CliRunner

from fairmorph_engine.cli import app
from fairmorph_engine.core.export import verified_run, verify_project
from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.project_execution import execute_project_run, select_project_rules
from fairmorph_engine.core.rules import register_rules
from tests.rules_helper import as_rules, register_confirmed


def configuration(resource_id):
    return {
        "schema_version": "fairmorph.rules/1",
        "resources": {"survey": {"resource_id": resource_id, "format": "csv"}},
        "steps": [
            {
                "id": "select",
                "operator": "table.select/1",
                "inputs": ["survey"],
                "output": "result",
                "parameters": {"columns": ["event", "count"]},
            }
        ],
        "outputs": ["result"],
    }


def test_generic_dag_end_to_end_without_runtime_config(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "survey.csv"
    source.write_text("event,count\ne1,0\ne2,7\n", encoding="utf-8")
    resource = import_resource(project, source, "survey")
    config = configuration(resource["resource_id"])
    checksum = register_confirmed(project, config)
    select_project_rules(project, checksum)
    result = CliRunner().invoke(app, ["run", "--project", str(project)])
    assert result.exit_code == 0, result.output
    run_id = json.loads(result.output.strip().splitlines()[-1])["data"]["run_id"]
    run_dir, manifest = verified_run(project, run_id)
    assert manifest["transformation_version"] == "fairmorph.rules/1"
    # "count" has no field definition, so it passes through as unchanged text.
    assert pl.read_parquet(run_dir / "outputs" / "result.parquet")["count"].to_list() == ["0", "7"]
    assert verify_project(project)["completed_runs"] == 1
    assert (
        json.loads((run_dir / "inputs.snapshot.json").read_text())["sources"][0]["sha256"]
        == resource["sha256"]
    )


def test_run_rejects_source_tampering_before_run(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "survey.csv"
    source.write_text("event,count\ne1,1\n", encoding="utf-8")
    resource = import_resource(project, source, "survey")
    sha = register_confirmed(project, configuration(resource["resource_id"]))
    select_project_rules(project, sha)
    (project / resource["object_path"]).write_text("event,count\ne1,999\n")
    with pytest.raises(ValueError, match="modified"):
        execute_project_run(project)
    assert not list((project / "runs").iterdir())


def test_run_rejects_configuration_tampering_and_unregistered_source(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    with pytest.raises(ValueError, match="Resource not imported"):
        select_project_rules(project, register_confirmed(project, configuration("nonexistent")))
    source = tmp_path / "survey.csv"
    source.write_text("event,count\ne1,1\n", encoding="utf-8")
    resource = import_resource(project, source, "survey")
    sha = register_confirmed(project, configuration(resource["resource_id"]))
    select_project_rules(project, sha)
    path = project / "configurations" / "rules" / f"{sha}.json"
    path.write_text(path.read_text().replace("result", "altered"), encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        execute_project_run(project)


def test_rules_reject_undeclared_outputs(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    config = configuration("resource-placeholder")
    config["outputs"] = ["missing"]
    with pytest.raises(ValueError, match="produced"):
        register_rules(project, as_rules(config))


@pytest.mark.parametrize("content", ["event,count\ne1,1\ne2\n", "event,count\ne1,1,extra\n"])
def test_run_rejects_malformed_csv_rows(tmp_path, content):
    """A short row must not silently become missing values."""
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "survey.csv"
    source.write_text(content, encoding="utf-8")
    resource = import_resource(project, source, "survey")
    sha = register_confirmed(project, configuration(resource["resource_id"]))
    with pytest.raises(ValueError, match="Malformed CSV row"):
        select_project_rules(project, sha)
    assert not list((project / "runs").iterdir())


def test_audit_follows_its_contracts_and_the_run_writes_no_second_summary(tmp_path):
    import re
    from pathlib import Path

    from jsonschema import Draft202012Validator

    contracts = Path(__file__).resolve().parents[1] / "src" / "fairmorph_engine" / "contracts"
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "survey.csv"
    source.write_text("event,count\ne1,0\ne2,\ne3,x\ne4,250\n", encoding="utf-8")
    resource = import_resource(project, source, "survey")
    config = configuration(resource["resource_id"])
    config["fields"] = [
        {
            "resource": "survey",
            "name": "count",
            "type": "integer",
            "description": "Individuals counted",
            "constraints": {"minimum": 0, "maximum": 200},
            "fairmorph": {
                "status": "defined",
                "counting_unit": "individual",
                "conversions": {"": {"value": 0, "meaning": "Empty means none present"}},
            },
            "missingValues": ["NA"],
        }
    ]
    select_project_rules(project, register_confirmed(project, config))
    run_dir, manifest = verified_run(project, execute_project_run(project)["run_id"])

    assert not (run_dir / "reports").exists()
    assert [item["path"] for item in manifest["artifacts"]] == [
        "outputs/result.parquet",
        "audit/values.parquet",
        "audit/summary.json",
        "inputs.snapshot.json",
        "configuration.snapshot.json",
    ]
    summary = json.loads((run_dir / "audit" / "summary.json").read_text(encoding="utf-8"))
    schema = json.loads((contracts / "run-summary.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(summary)
    assert summary["counts"] == {"changed": 1, "rejected": 1, "finding": 1}

    table_schema = json.loads((contracts / "run-values.schema.json").read_text(encoding="utf-8"))
    assert table_schema["title"] == summary["values_schema"]
    values = pl.read_parquet(run_dir / "audit" / "values.parquet")
    types = {"string": pl.String, "integer": pl.Int64}
    assert values.schema == {f["name"]: types[f["type"]] for f in table_schema["fields"]}
    for field in table_schema["fields"]:
        constraints = field.get("constraints", {})
        for value in values.get_column(field["name"]).to_list():
            if value is None:
                assert not constraints.get("required"), field["name"]
                continue
            if "enum" in constraints:
                assert value in constraints["enum"]
            if "pattern" in constraints:
                assert re.fullmatch(constraints["pattern"], value), (field["name"], value)
            if "minimum" in constraints:
                assert value >= constraints["minimum"]
