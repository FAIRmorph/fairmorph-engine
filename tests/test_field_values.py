"""Field definitions: Table Schema types, missing values and limits on original cells."""

import pytest

from fairmorph_engine.core.field_values import read_source
from fairmorph_engine.core.rules import validate_rules


def _field(name, field_type, **extra):
    return {
        "resource": "t",
        "name": name,
        "type": field_type,
        "description": "Test field",
        **extra,
        "fairmorph": {"status": "defined"},
    }


def _read(tmp_path, text, *fields):
    path = tmp_path / "t.csv"
    path.write_text(text, encoding="utf-8")
    return read_source("t", path, "csv", list(fields), "0" * 64)


def _kinds(entries):
    return [(e["kind"], e["source_row"], e["message"]) for e in entries]


@pytest.mark.parametrize(
    ("field_type", "cells", "values", "rejected_rows"),
    [
        ("integer", ["007", "+3", "1.0", "x"], [7, 3, None, None], [4, 5]),
        ("number", ["1.5", "2", "NaN", " 1"], [1.5, 2.0, None, None], [4, 5]),
        ("boolean", ["true", "0", "yes", "FALSE"], [True, False, None, False], [4]),
        ("string", ["007", " a ", "x", "-"], ["007", " a ", "x", "-"], []),
    ],
)
def test_types_convert_or_reject_original_cells(tmp_path, field_type, cells, values, rejected_rows):
    text = "v\n" + "\n".join(f'"{cell}"' for cell in cells) + "\n"
    frame, entries, summary = _read(tmp_path, text, _field("v", field_type))
    assert frame["v"].to_list() == values
    assert [e["source_row"] for e in entries if e["kind"] == "rejected"] == rejected_rows
    assert summary[0]["rejected"] == len(rejected_rows)


def test_missing_tokens_are_missing_not_rejected(tmp_path):
    frame, entries, summary = _read(
        tmp_path, "v\n1\nNA\n\n", _field("v", "integer", missingValues=["", "NA"])
    )
    assert frame["v"].to_list() == [1, None, None]
    assert entries == []
    assert summary[0]["missing"] == 2


def test_empty_cell_is_a_value_when_not_declared_missing(tmp_path):
    frame, entries, _ = _read(tmp_path, 'v\na\n""\n', _field("v", "string", missingValues=[]))
    assert frame["v"].to_list() == ["a", ""]
    assert entries == []


def test_limits_are_findings_and_never_change_values(tmp_path):
    field = _field(
        "v",
        "integer",
        constraints={"minimum": 0, "maximum": 10, "enum": [0, 1, 20], "unique": True},
    )
    frame, entries, summary = _read(tmp_path, "v\n1\n20\n1\n-1\n", field)
    assert frame["v"].to_list() == [1, 20, 1, -1]
    assert _kinds(entries) == [
        ("finding", 3, "above maximum 10"),
        ("finding", 5, "below minimum 0"),
        ("finding", 5, "not an allowed value"),
        ("finding", 2, "value is not unique"),
        ("finding", 4, "value is not unique"),
    ]
    assert summary[0]["findings"] == 5


def test_required_pattern_and_date_limits(tmp_path):
    fields = [
        _field("code", "string", constraints={"pattern": "[A-Z]{2}", "required": True}),
        _field("day", "date", constraints={"minimum": "2020-01-01"}),
    ]
    _, entries, _ = _read(
        tmp_path, "code,day\nAB,2021-05-01\nab,2019-12-31\n,2020-02-30\n", *fields
    )
    assert _kinds(entries) == [
        ("finding", 3, "does not match pattern [A-Z]{2}"),
        ("finding", 4, "required value is missing"),
        ("finding", 3, "below minimum 2020-01-01"),
        ("rejected", 4, "not a valid date"),
    ]


def test_columns_without_definition_are_read_as_unchanged_text(tmp_path):
    frame, entries, summaries = _read(
        tmp_path, "code,share,v\n007,1.50,1\n,2.0,2\n", _field("v", "integer")
    )
    assert frame.get_column("code").to_list() == ["007", None]
    assert frame.get_column("share").to_list() == ["1.50", "2.0"]
    assert frame.get_column("v").to_list() == [1, 2]
    assert entries == []
    assert [summary["key"] for summary in summaries] == ["t/v"]


def test_defined_field_must_exist_in_header(tmp_path):
    with pytest.raises(ValueError, match="not in the source header"):
        _read(tmp_path, "a\n1\n", _field("v", "integer"))


def _rule_file(field):
    return {
        "schema_version": "fairmorph.rules/1",
        "resources": {"t": {"resource_id": "r", "format": "csv"}},
        "fields": [field],
        "steps": [
            {
                "id": "s",
                "operator": "table.select/1",
                "inputs": ["t"],
                "output": "o",
                "parameters": {"columns": ["v"]},
                "purpose": "keep v",
                "uses": ["t/v"],
            }
        ],
        "outputs": ["o"],
    }


@pytest.mark.parametrize(
    ("field", "error"),
    [
        ({**_field("v", "string"), "constraints": {"minimum": 0}}, "ordered type"),
        ({**_field("v", "integer"), "description": None}, "description|None"),
        (
            {
                **_field("v", "integer", missingValues=[""]),
                "fairmorph": {"status": "defined", "missing_meanings": {"NA": "not counted"}},
            },
            "missing-value meaning",
        ),
    ],
)
def test_rule_file_rejects_inconsistent_field_definitions(field, error):
    with pytest.raises(Exception, match=error):
        validate_rules(_rule_file(field))


@pytest.mark.parametrize("key", ["entities", "profile_bindings"])
def test_rule_file_has_no_entity_projection(key):
    """Field definitions exist only in rule files; there is no second mapping mechanism."""
    with pytest.raises(Exception, match="Additional properties"):
        validate_rules({**_rule_file(_field("v", "integer")), key: {}})


def test_blank_line_is_malformed_with_several_columns(tmp_path):
    with pytest.raises(ValueError, match="Malformed CSV row at line 3"):
        _read(tmp_path, "a,b\n1,2\n\n3,4\n", _field("a", "integer"))


def _counted(**fairmorph):
    return {
        "resource": "t",
        "name": "v",
        "type": "integer",
        "description": "Test count",
        "missingValues": ["NA"],
        "constraints": {"maximum": 5},
        "fairmorph": {"status": "defined", **fairmorph},
    }


def test_a_converted_token_is_a_recorded_change(tmp_path):
    field = _counted(conversions={"": {"value": 0, "meaning": "none present"}})
    frame, entries, summary = _read(tmp_path, "v\n3\n\nNA\n0\n", field)
    assert frame["v"].to_list() == [3, 0, None, 0]
    assert entries == [
        {
            "kind": "changed",
            "rule": "field:t/v",
            "rule_revision": entries[0]["rule_revision"],
            "source_object": "0" * 64,
            "source_row": 3,
            "source_column": "v",
            "before_json": '{"type":"string","value":""}',
            "after_json": '{"type":"integer","value":0}',
            "message": 'conversion of ""',
        }
    ]
    counts = {k: summary[0][k] for k in ("read", "missing", "changed", "valid", "zeros")}
    assert counts == {"read": 4, "missing": 1, "changed": 1, "valid": 2, "zeros": 1}


def test_converted_values_are_checked_against_limits(tmp_path):
    field = _counted(conversions={"": {"value": 9, "meaning": "test"}})
    _, entries, summary = _read(tmp_path, "v\n\n", field)
    assert _kinds(entries) == [
        ("changed", 2, 'conversion of ""'),
        ("finding", 2, "above maximum 5"),
    ]
    assert summary[0]["findings"] == 1


def test_without_conversion_an_empty_cell_stays_missing(tmp_path):
    field = _counted()
    field["missingValues"] = [""]
    frame, entries, summary = _read(tmp_path, "v\n\n0\n", field)
    assert frame["v"].to_list() == [None, 0]
    assert entries == []
    assert (summary[0]["missing"], summary[0]["changed"]) == (1, 0)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"missingValues": [""]}, "both missing and converted"),
        ({"type": "string", "constraints": {}}, "supported for number fields"),
        ({"conversion": {"value": 0.5, "meaning": "half"}}, "non-integer"),
    ],
)
def test_conversions_are_validated(change, message):
    field = _counted(conversions={"": change.pop("conversion", {"value": 0, "meaning": "x"})})
    field.update(change)
    rules = {
        "schema_version": "fairmorph.rules/1",
        "resources": {"t": {"resource_id": "r", "format": "csv"}},
        "fields": [field],
        "steps": [
            {
                "id": "s",
                "operator": "table.select/1",
                "inputs": ["t"],
                "output": "o",
                "parameters": {"columns": ["v"]},
                "purpose": "Keep v.",
                "uses": ["t/v"],
            }
        ],
        "outputs": ["o"],
    }
    with pytest.raises(ValueError, match=message):
        validate_rules(rules)
