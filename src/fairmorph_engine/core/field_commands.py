"""Field commands: facts about a source column, and one new rule file revision per answer.

``inspect_field`` reports what a source column holds – cells, empty cells, cells
holding zero and sample values – so that a person can answer the questions about
the field. It offers no suggested answer and changes nothing.

``revise_field`` records an answer: it writes a new rule file in which one field
definition is added or replaced, names the previous rule file as its parent
(``parent_sha256``) and returns the new SHA-256 (spec 5.1 (2), (4)). The rule set
revision and all other field revisions stay the same, so their confirmations
carry over; the changed field needs a new confirmation (spec 5.3 (2)).
"""

import copy
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fairmorph_engine.core import rules as rule_files
from fairmorph_engine.core.field_values import read_csv_columns
from fairmorph_engine.core.pipeline_run import bound_objects

SAMPLES = 10


def _split_key(key: str) -> tuple[str, str]:
    resource, separator, name = key.partition("/")
    if not separator or not resource or not name:
        raise ValueError("A field is named <resource>/<column>")
    return resource, name


def _is_zero(text: str) -> bool:
    try:
        number = Decimal(text.strip())
    except InvalidOperation:
        return False
    return number.is_finite() and number == 0


def inspect_field(project: Path, sha: str, key: str) -> dict:
    """Facts about one source column of a rule file's resource binding; read-only."""
    config = rule_files.load_rules(project, sha)
    resource, name = _split_key(key)
    if resource not in config["resources"]:
        raise ValueError(f"Rule file has no resource {resource}")
    if config["resources"][resource]["format"] != "csv":
        raise ValueError("Field facts are supported for CSV resources")
    objects = {item[0]: item for item in bound_objects(project, config)}
    _, _, object_sha, relative = objects[resource]
    _, raw = read_csv_columns(project / relative, [name])
    cells = raw[name]
    present = Counter(cell for cell in cells if cell != "")
    approval = rule_files.approval_status(project, sha, config)
    status = next((field for field in approval["fields"] if field["key"] == key), None)
    definition = next((f for f in config["fields"] if rule_files.field_key(f) == key), None)
    return {
        "rules_sha256": sha,
        "field": key,
        "source_object": object_sha,
        "cells": len(cells),
        "empty": len(cells) - sum(present.values()),
        "zero": sum(count for value, count in present.items() if _is_zero(value)),
        "distinct_values": len(present),
        "samples": [
            {"value": value, "count": count} for value, count in present.most_common(SAMPLES)
        ],
        "definition": definition,
        "revision": status["revision"] if status else None,
        "confirmation": status["confirmation"] if status else None,
    }


def revise_field(project: Path, parent_sha: str, definition: dict) -> dict:
    """Write a new rule file revision with one added or replaced field definition."""
    if not isinstance(definition, dict) or not {"resource", "name"} <= set(definition):
        raise ValueError("A field definition is a JSON object with resource and name")
    parent = rule_files.load_rules(project, parent_sha)
    key = rule_files.field_key(definition)
    config = copy.deepcopy(parent)
    fields = config["fields"]
    index = next((i for i, f in enumerate(fields) if rule_files.field_key(f) == key), None)
    if index is None:
        fields.append(definition)
    elif fields[index] == definition:
        raise ValueError(f"Field {key} is unchanged; no new revision")
    else:
        fields[index] = definition
    config["parent_sha256"] = parent_sha
    sha = rule_files.register_rules(project, config)["rules_sha256"]
    approval = rule_files.approval_status(project, sha, config)
    field = next(field for field in approval["fields"] if field["key"] == key)
    return {
        "rules_sha256": sha,
        "parent_sha256": parent_sha,
        "field": {
            "key": key,
            "revision": field["revision"],
            "status": field["status"],
            "confirmation": field["confirmation"],
        },
        "rule_set": approval["rule_set"],
    }
