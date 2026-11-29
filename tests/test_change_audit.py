"""Value-level audit: changed, rejected and out-of-limit values with source locations."""

import hashlib
import json

import polars as pl
import pytest

from fairmorph_engine.core.export import verified_run
from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.project_execution import execute_project_run, select_project_rules
from fairmorph_engine.core.rules import ApprovalRequired, confirm, register_rules
from tests.rules_helper import as_rules


def _project(tmp_path, files):
    project = tmp_path / "project"
    initialize_project(project)
    resources, objects = {}, {}
    for name, data in files.items():
        path = tmp_path / f"{name}.csv"
        path.write_text(data, encoding="utf-8")
        imported = import_resource(project, path, name)
        resources[name] = {"resource_id": imported["resource_id"], "format": "csv"}
        objects[name] = imported["sha256"]
    return project, resources, objects


def _run(tmp_path, files, steps, output, fields=()):
    project, resources, objects = _project(tmp_path, files)
    config = as_rules(
        {"resources": resources, "steps": steps, "outputs": [output], "fields": list(fields)}
    )
    sha = register_rules(project, config)["rules_sha256"]
    confirm(project, sha, "test-curator")
    select_project_rules(project, sha)
    manifest = execute_project_run(project)
    directory, _ = verified_run(project, manifest["run_id"])
    return project, directory, manifest, objects


def _step(id, operator, inputs, output, parameters):
    return {
        "id": id,
        "operator": operator,
        "inputs": inputs,
        "output": output,
        "parameters": parameters,
    }


def _summary(run):
    return json.loads((run / "audit" / "summary.json").read_text(encoding="utf-8"))


def _values(run):
    return pl.read_parquet(run / "audit" / "values.parquet")


def _fill_empty(column):
    return {
        column: {
            "when": {
                "condition": {"column": column, "op": "is_null", "value": None},
                "then": {"literal": 0},
                "otherwise": {"column": column},
            }
        }
    }


def _count_field(name, **constraints):
    return {
        "resource": "survey",
        "name": name,
        "type": "integer",
        "description": "Individuals counted",
        "missingValues": [""],
        **({"constraints": constraints} if constraints else {}),
        "fairmorph": {"status": "defined", "counting_unit": "individual"},
    }


def test_no_cell_audit_for_unchanged_values_through_filter_join_unpivot(tmp_path):
    project, run, manifest, _ = _run(
        tmp_path,
        {
            "survey": "key,keep,count\na,1,0\nb,0,4\nc,1,7\n",
            "lookup": "key,label\na,Alpha\nb,Beta\nc,Gamma\n",
        },
        [
            _step(
                "filter",
                "table.filter/1",
                ["survey"],
                "selected",
                {"predicate": {"column": "keep", "op": "eq", "value": 1}},
            ),
            _step(
                "join",
                "table.join/1",
                ["selected", "lookup"],
                "joined",
                {"keys": ["key"], "cardinality": "m:1", "require_match": True},
            ),
            _step(
                "unpivot",
                "table.unpivot/1",
                ["joined"],
                "long",
                {
                    "columns": ["count"],
                    "identifiers": ["key", "label"],
                    "variable": "name",
                    "value": "value",
                },
            ),
        ],
        "long",
        fields=[_count_field("keep"), _count_field("count")],
    )
    result = pl.read_parquet(run / "outputs" / "long.parquet")
    assert result.columns == ["key", "label", "name", "value"]
    assert result["value"].to_list() == [0, 7]
    assert _values(run).height == 0
    summary = _summary(run)
    assert summary["counts"] == {"changed": 0, "rejected": 0, "finding": 0}
    assert [s["output_rows"] for s in summary["steps"]] == [2, 2, 2]
    assert [s["input_rows"] for s in summary["steps"]] == [[3], [2, 3], [2]]
    assert [s["records_left_out"] for s in summary["steps"]] == [1, 0, 0]
    assert verified_run(project, manifest["run_id"])[1] == manifest


def test_logs_only_derived_values_that_actually_change(tmp_path):
    project, run, manifest, objects = _run(
        tmp_path,
        {"survey": "id,count\na,0\nb,7\nc,\n"},
        [
            _step(
                "normalize",
                "table.derive/1",
                ["survey"],
                "normalized",
                {
                    "expressions": {
                        "count": {
                            "when": {
                                "condition": {"column": "count", "op": "gt", "value": 0},
                                "then": {"literal": 0},
                                "otherwise": {"column": "count"},
                            }
                        }
                    }
                },
            )
        ],
        "normalized",
        fields=[_count_field("count")],
    )
    assert pl.read_parquet(run / "outputs" / "normalized.parquet")["count"].to_list() == [
        0,
        0,
        None,
    ]
    events = _values(run)
    assert events.select("kind", "rule", "source_object", "source_row", "source_column").rows() == [
        ("changed", "step:normalize", objects["survey"], 3, "count")
    ]
    assert json.loads(events["before_json"][0]) == {"type": "integer", "value": 7}
    assert json.loads(events["after_json"][0]) == {"type": "integer", "value": 0}
    step = _summary(run)["steps"][0]
    assert step["derived_fields"] == [
        {"field": "count", "baseline": "count", "read": 3, "changed": 1, "unchanged": 2}
    ]
    assert verified_run(project, manifest["run_id"])[1] == manifest


def test_empty_to_zero_after_unpivot_is_located_in_the_source_file(tmp_path):
    project, run, manifest, objects = _run(
        tmp_path,
        {"survey": "event,adults,pups\ne1,2,0\ne2,3,\ne3,,1\n"},
        [
            _step(
                "long",
                "table.unpivot/1",
                ["survey"],
                "long",
                {
                    "columns": ["adults", "pups"],
                    "identifiers": ["event"],
                    "variable": "stage",
                    "value": "count",
                },
            ),
            _step(
                "fill", "table.derive/1", ["long"], "filled", {"expressions": _fill_empty("count")}
            ),
        ],
        "filled",
        fields=[_count_field("adults"), _count_field("pups")],
    )
    events = _values(run)
    assert events.select("kind", "source_object", "source_row", "source_column").rows() == [
        ("changed", objects["survey"], 4, "adults"),
        ("changed", objects["survey"], 3, "pups"),
    ]
    assert {json.loads(value)["type"] for value in events["before_json"]} == {"missing"}
    # The explicit zero in e1/pups is not a change and has no entry.
    assert pl.read_parquet(run / "outputs" / "filled.parquet")["count"].to_list() == [
        2,
        3,
        0,
        0,
        0,
        1,
    ]
    assert verified_run(project, manifest["run_id"])[1] == manifest


def test_field_type_and_limits_produce_rejections_and_findings_without_changes(tmp_path):
    _, run, _, objects = _run(
        tmp_path,
        {"survey": "id,count\na,0\nb,x\nc,-1\nd,\ne,193\n"},
        [_step("keep", "table.select/1", ["survey"], "result", {"columns": ["id", "count"]})],
        "result",
        fields=[_count_field("count", minimum=0)],
    )
    events = _values(run)
    assert events.select("kind", "source_row", "message").rows() == [
        ("rejected", 3, "not a valid integer"),
        ("finding", 4, "below minimum 0"),
    ]
    assert json.loads(events["before_json"][0]) == {"type": "string", "value": "x"}
    assert pl.read_parquet(run / "outputs" / "result.parquet")["count"].to_list() == [
        0,
        None,
        -1,
        None,
        193,
    ]
    field = _summary(run)["fields"][0]
    assert {k: field[k] for k in ("read", "missing", "valid", "rejected", "findings")} == {
        "read": 5,
        "missing": 1,
        "valid": 3,
        "rejected": 1,
        "findings": 1,
    }
    assert field["confirmed"] is True
    assert all(event == objects["survey"] for event in events["source_object"])


def test_unconfirmed_field_blocks_run_with_approval_required(tmp_path):
    project, resources, _ = _project(tmp_path, {"survey": "id,count\na,1\n"})
    config = as_rules(
        {
            "resources": resources,
            "fields": [_count_field("count")],
            "steps": [
                {
                    **_step("keep", "table.select/1", ["survey"], "result", {"columns": ["id"]}),
                    "uses": ["survey/count"],
                }
            ],
            "outputs": ["result"],
        }
    )
    sha = register_rules(project, config)["rules_sha256"]
    select_project_rules(project, sha)
    with pytest.raises(ApprovalRequired, match="rule set, survey/count"):
        execute_project_run(project)
    confirm(project, sha, "curator", ["survey/count"])
    with pytest.raises(ApprovalRequired, match="rule set"):
        execute_project_run(project)
    confirm(project, sha, "curator")
    assert execute_project_run(project)["configuration_sha256"] == sha
    assert not list((project / "runs").glob(".pending-*"))


def test_field_confirmation_carries_over_to_a_new_rule_file(tmp_path):
    project, resources, _ = _project(tmp_path, {"survey": "id,count\na,1\n"})
    base = as_rules(
        {
            "resources": resources,
            "fields": [_count_field("count")],
            "steps": [_step("keep", "table.select/1", ["survey"], "result", {"columns": ["id"]})],
            "outputs": ["result"],
        }
    )
    first = register_rules(project, base)["rules_sha256"]
    confirm(project, first, "curator")
    changed = {**base, "parent_sha256": first, "title": "Revised"}
    second = register_rules(project, changed)["rules_sha256"]
    select_project_rules(project, second)
    assert execute_project_run(project)["configuration_sha256"] == second
    revised = {**changed, "fields": [{**_count_field("count"), "description": "Adults counted"}]}
    third = register_rules(project, revised)["rules_sha256"]
    select_project_rules(project, third)
    # The changed field is not used by a step, so it does not block the RUN.
    run = project / "runs" / execute_project_run(project)["run_id"]
    assert _summary(run)["fields"][0]["confirmed"] is False


def test_multi_source_derived_values_are_counted_without_baseline(tmp_path):
    _, run, _, _ = _run(
        tmp_path,
        {"survey": "id,site\na,North\nb,South\n"},
        [
            _step(
                "display",
                "table.derive/1",
                ["survey"],
                "named",
                {
                    "expressions": {
                        "description": {
                            "concat": [
                                {"column": "id"},
                                {"literal": ":"},
                                {"column": "site"},
                            ]
                        }
                    }
                },
            )
        ],
        "named",
    )
    assert _values(run).height == 0
    assert _summary(run)["steps"][0]["derived_fields"] == [
        {"field": "description", "baseline": None, "read": 2}
    ]


def test_distinct_removal_is_counted_without_doubling_cell_evidence(tmp_path):
    _, run, _, _ = _run(
        tmp_path,
        {"survey": "key,count\na,0\na,8\nb,9\n"},
        [
            _step(
                "unique",
                "table.distinct/1",
                ["survey"],
                "result",
                {"keys": ["key"]},
            )
        ],
        "result",
        fields=[_count_field("count")],
    )
    assert pl.read_parquet(run / "outputs" / "result.parquet")["count"].to_list() == [
        0,
        9,
    ]
    step = _summary(run)["steps"][0]
    assert step["input_rows"] == [3]
    assert step["output_rows"] == 2
    assert step["records_left_out"] == 1
    assert step["values_changed"] == 0
    assert _values(run).height == 0


def test_forged_audit_entries_are_rejected_even_with_replaced_manifest_hash(tmp_path):
    project, run, manifest, _ = _run(
        tmp_path,
        {"survey": "id,count\na,0\nb,7\n"},
        [
            _step(
                "zero",
                "table.derive/1",
                ["survey"],
                "result",
                {"expressions": {"count": {"literal": 0}}},
            )
        ],
        "result",
    )
    path = run / "audit" / "values.parquet"
    changed = pl.read_parquet(path)
    changed.with_columns(pl.lit(999, dtype=pl.Int64).alias("source_row")).write_parquet(path)
    with pytest.raises(ValueError, match="Missing or modified RUN artifact|Checksum mismatch"):
        verified_run(project, manifest["run_id"])

    document = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    for artifact in document["artifacts"]:
        if artifact["path"] == "audit/values.parquet":
            artifact["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            artifact["bytes"] = path.stat().st_size
    (run / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="value audit mismatch"):
        verified_run(project, manifest["run_id"])


def test_unconfirmed_field_definitions_are_not_applied(tmp_path):
    project, resources, _ = _project(tmp_path, {"survey": "id,count\na,x\n"})
    config = as_rules(
        {
            "resources": resources,
            "fields": [_count_field("count")],
            "steps": [
                _step("keep", "table.select/1", ["survey"], "result", {"columns": ["count"]})
            ],
            "outputs": ["result"],
        }
    )
    sha = register_rules(project, config)["rules_sha256"]
    confirm(project, sha, "curator", None)
    # Rule set confirmed as a whole confirms the field too; register a draft field instead.
    draft = {**config, "fields": [{**_count_field("count"), "description": "Draft only"}]}
    draft_sha = register_rules(project, draft)["rules_sha256"]
    select_project_rules(project, draft_sha)
    run = project / "runs" / execute_project_run(project)["run_id"]
    assert pl.read_parquet(run / "outputs" / "result.parquet")["count"].to_list() == ["x"]
    assert _values(run).height == 0
    assert _summary(run)["fields"][0] == {
        "key": "survey/count",
        "revision": _summary(run)["fields"][0]["revision"],
        "used_by": [],
        "confirmed": False,
    }
