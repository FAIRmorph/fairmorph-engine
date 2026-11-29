"""Public CLI from import through a RUN to a Data Package."""

import csv
import json

from typer.testing import CliRunner

from fairmorph_engine.cli import app
from tests.rules_helper import as_rules


def _result(response):
    assert response.exit_code == 0, response.stdout
    events = [json.loads(line) for line in response.stdout.splitlines() if line.startswith("{")]
    result = next(event for event in reversed(events) if event["event"] == "result")
    assert result["status"] == "success", result
    return result["data"]


def _run(tmp_path):
    runner = CliRunner()
    project = tmp_path / "project"
    source = tmp_path / "source.csv"
    source.write_text("site,juveniles,adults\nA,0,2\nB,,3\n", encoding="utf-8")
    _result(runner.invoke(app, ["init-project", "--project", str(project)]))
    imported = _result(
        runner.invoke(
            app,
            ["import-resource", "--project", str(project), "--source", str(source)]
            + ["--role", "observations"],
        )
    )
    pipeline = {
        "schema_version": "fairmorph.pipeline/1",
        "resources": {"survey": {"resource_id": imported["resource_id"], "format": "csv"}},
        "steps": [
            {
                "id": "long",
                "operator": "table.unpivot/1",
                "inputs": ["survey"],
                "output": "long",
                "parameters": {
                    "identifiers": ["site"],
                    "columns": ["juveniles", "adults"],
                    "variable": "stage",
                    "value": "count",
                },
            },
            {
                "id": "recorded",
                "operator": "table.filter/1",
                "inputs": ["long"],
                "output": "recorded",
                "parameters": {
                    "predicate": {"column": "count", "op": "is_not_null", "value": None}
                },
            },
            {
                "id": "identify",
                "operator": "table.derive/1",
                "inputs": ["recorded"],
                "output": "observations",
                "parameters": {
                    "expressions": {
                        "record_id": {
                            "concat": [
                                {"column": "site"},
                                {"literal": "-"},
                                {"column": "stage"},
                            ]
                        }
                    }
                },
            },
        ],
        "outputs": ["observations"],
    }
    definition = tmp_path / "pipeline.json"
    definition.write_text(json.dumps(as_rules(pipeline)), encoding="utf-8")
    registered = _result(
        runner.invoke(
            app,
            ["register-rules", "--project", str(project), "--definition", str(definition)],
        )
    )
    _result(
        runner.invoke(
            app,
            ["confirm-rules", "--project", str(project)]
            + ["--rules-sha256", registered["rules_sha256"], "--confirmed-by", "curator"],
        )
    )
    _result(
        runner.invoke(
            app,
            ["select-rules", "--project", str(project)]
            + ["--rules-sha256", registered["rules_sha256"]],
        )
    )
    run = _result(runner.invoke(app, ["run", "--project", str(project)]))
    return runner, project, run["run_id"]


def test_data_package_export_from_pipeline_run(tmp_path):
    runner, project, run_id = _run(tmp_path)
    exported = _result(
        runner.invoke(app, ["export-package", "--project", str(project), "--run-id", run_id])
    )
    package = project / "exports" / exported["export_id"] / "package"
    descriptor = json.loads((package / "datapackage.json").read_text(encoding="utf-8"))
    assert descriptor["$schema"] == "https://datapackage.org/profiles/2.0/datapackage.json"
    assert [resource["name"] for resource in descriptor["resources"]] == ["observations"]
    fields = descriptor["resources"][0]["schema"]["fields"]
    assert fields == [
        {"name": "site", "type": "string"},
        {"name": "stage", "type": "string"},
        {"name": "count", "type": "integer"},
        {"name": "record_id", "type": "string"},
    ]
    with (package / "observations.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["count"] for row in rows] == ["0", "2", "3"]
    assert sorted(path.name for path in package.iterdir()) == [
        "datapackage.json",
        "observations.csv",
    ]
    verified = _result(runner.invoke(app, ["verify-project", "--project", str(project)]))
    assert verified["completed_runs"] == 1
