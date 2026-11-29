"""Field commands: facts about a source column and one new rule file revision per answer."""

import json

import polars as pl
import pytest
from typer.testing import CliRunner

from fairmorph_engine.cli import app
from fairmorph_engine.core.field_commands import inspect_field, revise_field
from fairmorph_engine.core.pipeline_run import register_pipeline
from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.project_execution import execute_project_run, select_project_rules
from fairmorph_engine.core.rules import ApprovalRequired, approval_status, confirm, rules_path

COUNTS = "count_id,pup_count,note\nc1,0,a\nc2,3,b\nc3,,c\nc4,0,d\nc5,12,e\nc6,,f\nc7,0.0,g\n"


def _project(tmp_path):
    project = tmp_path / "survey.fairmorph"
    initialize_project(project)
    source = tmp_path / "counts.csv"
    source.write_text(COUNTS, encoding="utf-8")
    resource_id = import_resource(project, source, "counts")["resource_id"]
    return project, resource_id


def _rules(resource_id):
    return {
        "schema_version": "fairmorph.rules/1",
        "title": "Synthetic counts",
        "resources": {"counts": {"resource_id": resource_id, "format": "csv"}},
        "fields": [
            {
                "resource": "counts",
                "name": "count_id",
                "type": "string",
                "description": "Count record identifier",
                "fairmorph": {"status": "defined"},
            },
            # The open question: prepared, not yet answered.
            {
                "resource": "counts",
                "name": "pup_count",
                "type": "string",
                "fairmorph": {"status": "unresolved"},
            },
        ],
        "steps": [
            {
                "id": "keep_pups",
                "operator": "table.select/1",
                "inputs": ["counts"],
                "output": "pups",
                "parameters": {"columns": ["count_id", "pup_count"]},
                "purpose": "Keep the count identifier and the pup count.",
                "uses": ["counts/count_id", "counts/pup_count"],
            }
        ],
        "outputs": ["pups"],
    }


def _pup_count(**extra):
    return {
        "resource": "counts",
        "name": "pup_count",
        "type": "integer",
        "description": "Number of pups counted",
        "constraints": {"minimum": 0},
        "missingValues": [""],
        "fairmorph": {
            "status": "defined",
            "counting_unit": "individual",
            "zero_meaning": "absence",
            "missing_meanings": {"": "no count recorded"},
        },
        **extra,
    }


def test_inspect_reports_facts_without_suggesting_an_answer(tmp_path):
    project, resource_id = _project(tmp_path)
    sha = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    before = sorted(p.name for p in (project / "configurations" / "rules").iterdir())

    facts = inspect_field(project, sha, "counts/pup_count")

    assert (facts["cells"], facts["empty"], facts["zero"], facts["distinct_values"]) == (7, 2, 3, 4)
    assert facts["samples"][0] == {"value": "0", "count": 2}
    assert {s["value"] for s in facts["samples"]} == {"0", "3", "12", "0.0"}
    assert facts["definition"]["fairmorph"]["status"] == "unresolved"
    assert facts["revision"] and facts["confirmation"] is None
    assert not {"type", "suggestion", "constraints"} & set(facts)
    assert sorted(p.name for p in (project / "configurations" / "rules").iterdir()) == before
    with pytest.raises(ValueError, match="not in the source header"):
        inspect_field(project, sha, "counts/missing_column")
    with pytest.raises(ValueError, match="no resource"):
        inspect_field(project, sha, "events/pup_count")
    with pytest.raises(ValueError, match="<resource>/<column>"):
        inspect_field(project, sha, "pup_count")


def test_an_answer_is_a_new_revision_and_only_the_changed_field_needs_confirmation(tmp_path):
    project, resource_id = _project(tmp_path)
    first = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    confirm(project, first, "A. Researcher")
    first_bytes = rules_path(project, first).read_bytes()

    revised = revise_field(project, first, _pup_count())
    second = revised["rules_sha256"]

    assert second != first and revised["parent_sha256"] == first
    assert revised["field"]["key"] == "counts/pup_count"
    assert revised["field"]["confirmation"] is None
    assert revised["rule_set"]["confirmation"]["confirmed_by"] == "A. Researcher"
    assert rules_path(project, first).read_bytes() == first_bytes
    stored = json.loads(rules_path(project, second).read_text(encoding="utf-8"))
    assert stored["parent_sha256"] == first and stored["title"] == "Synthetic counts"
    status = {f["key"]: f for f in approval_status(project, second)["fields"]}
    assert status["counts/count_id"]["confirmation"]["confirmed_by"] == "A. Researcher"

    select_project_rules(project, second)
    with pytest.raises(ApprovalRequired, match="counts/pup_count"):
        execute_project_run(project)
    confirm(project, second, "A. Researcher", ["counts/pup_count"])
    run = execute_project_run(project)
    frame = pl.read_parquet(project / "runs" / run["run_id"] / "outputs" / "pups.parquet")
    assert frame["pup_count"].to_list() == [0, 3, None, 0, 12, None, None]
    summary = json.loads(
        (project / "runs" / run["run_id"] / "audit" / "summary.json").read_text(encoding="utf-8")
    )
    pups = next(f for f in summary["fields"] if f["key"] == "counts/pup_count")
    assert (pups["missing"], pups["rejected"], pups["findings"]) == (2, 1, 0)


def test_changing_the_answer_again_keeps_the_earlier_revision(tmp_path):
    project, resource_id = _project(tmp_path)
    first = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    second = revise_field(project, first, _pup_count())["rules_sha256"]
    confirm(project, second, "A. Researcher")
    other = _pup_count(missingValues=[])
    other["fairmorph"] = {**other["fairmorph"], "missing_meanings": {}}
    third = revise_field(project, second, other)

    assert third["parent_sha256"] == second
    assert third["field"]["confirmation"] is None
    old = {f["key"]: f for f in approval_status(project, second)["fields"]}
    assert old["counts/pup_count"]["confirmation"]["confirmed_by"] == "A. Researcher"
    with pytest.raises(ValueError, match="unchanged"):
        revise_field(project, second, _pup_count())


def test_an_unresolved_answer_cannot_be_confirmed_and_blocks_the_run(tmp_path):
    project, resource_id = _project(tmp_path)
    first = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    confirm(project, first, "A. Researcher")
    open_answer = _pup_count()
    open_answer["fairmorph"] = {"status": "unresolved"}
    second = revise_field(project, first, open_answer)["rules_sha256"]

    with pytest.raises(ValueError, match="unresolved"):
        confirm(project, second, "A. Researcher", ["counts/pup_count"])
    select_project_rules(project, second)
    with pytest.raises(ApprovalRequired, match="counts/pup_count"):
        execute_project_run(project)


def test_invalid_answers_write_no_revision(tmp_path):
    project, resource_id = _project(tmp_path)
    first = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    before = sorted(p.name for p in (project / "configurations" / "rules").iterdir())
    for invalid in (
        {"name": "pup_count"},
        _pup_count(resource="events"),
        _pup_count(type="string"),
        {**_pup_count(), "description": None},
        {**_pup_count(), "fairmorph": {**_pup_count()["fairmorph"], "zero_meaning": "true_zero"}},
    ):
        with pytest.raises(Exception):  # noqa: B017 - contract or reference error
            revise_field(project, first, invalid)
    assert sorted(p.name for p in (project / "configurations" / "rules").iterdir()) == before


def test_cli_inspect_and_revise_field(tmp_path):
    project, resource_id = _project(tmp_path)
    first = register_pipeline(project, _rules(resource_id))["rules_sha256"]
    runner = CliRunner()
    inspected = runner.invoke(
        app,
        [
            "inspect-field",
            "--project",
            str(project),
            "--rules-sha256",
            first,
            "--field",
            "counts/pup_count",
        ],
    )
    assert inspected.exit_code == 0, inspected.output
    facts = json.loads(inspected.output)["data"]
    assert (facts["empty"], facts["zero"]) == (2, 3)

    answer = tmp_path / "pup_count.json"
    answer.write_text(json.dumps(_pup_count()), encoding="utf-8")
    revised = runner.invoke(
        app,
        [
            "revise-field",
            "--project",
            str(project),
            "--rules-sha256",
            first,
            "--definition",
            str(answer),
        ],
    )
    assert revised.exit_code == 0, revised.output
    assert json.loads(revised.output)["data"]["parent_sha256"] == first

    handshake = json.loads(runner.invoke(app, ["handshake"]).output)["data"]["commands"]
    assert {"inspect-field", "revise-field"} <= set(handshake)
