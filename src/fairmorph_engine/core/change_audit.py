"""Value-level audit of a RUN with source locations in original-file terms.

Every value a step changes is recorded with the source object, source row and
source column it came from, the step and the rule file revision, and the values
before and after. Values passed through unchanged get no entry; they are
reproducible from the pinned originals and the rule file (spec 2.11).

Each table carries ``__fm_row__<resource>`` columns with the source row of every
record. The audit additionally tracks, per table and column, which source column
a value comes from. After ``table.unpivot/1`` the source column of a value is the
row's entry in the variable column.
"""

import json
import math
from pathlib import Path

import polars as pl

from fairmorph_engine.core.field_values import json_value
from fairmorph_engine.core.steps import LINEAGE_PREFIX, lineage_column

VALUES_VERSION = "fairmorph.run-values/1"
_VALUES_CONTRACT = Path(__file__).resolve().parents[1] / "contracts" / "run-values.schema.json"
_POLARS_TYPES = {"string": pl.String, "integer": pl.Int64}


def _value_schema() -> dict:
    """Columns of ``audit/values.parquet``, read from its Table Schema contract."""
    contract = json.loads(_VALUES_CONTRACT.read_text(encoding="utf-8"))
    if contract["title"] != VALUES_VERSION:
        raise ValueError("Unexpected audit values contract")
    return {field["name"]: _POLARS_TYPES[field["type"]] for field in contract["fields"]}


VALUE_SCHEMA = _value_schema()


def _value_sources(expression: dict) -> set[str]:
    """Find source *values*, not predicates, used to compute an expression."""
    op, value = next(iter(expression.items()))
    if op == "column":
        return {value}
    if op == "literal":
        return set()
    if op == "concat":
        return set().union(*(_value_sources(part) for part in value))
    if op == "when":
        return _value_sources(value["then"]) | _value_sources(value["otherwise"])
    raise ValueError(f"Unsupported audited expression: {op}")


def _equal(left, right) -> bool:
    """Compare value and Python type; missing is never equal to zero."""
    if left is None or right is None:
        return left is right
    if type(left) is not type(right):
        return False
    if isinstance(left, float) and math.isnan(left) and math.isnan(right):
        return True
    return bool(left == right)


def _data_columns(frame: pl.DataFrame) -> list[str]:
    return [name for name in frame.columns if not name.startswith(LINEAGE_PREFIX)]


class ChangeAudit:
    """Observe the executed steps; collect changed values and per-step counts."""

    def __init__(self, rules_sha256: str, resources: dict[str, pl.DataFrame], objects: dict):
        self.rules_sha256 = rules_sha256
        self.objects = objects
        self.provenance = {
            name: {column: ("column", name, column) for column in _data_columns(frame)}
            for name, frame in resources.items()
        }
        self.steps: list[dict] = []
        self.entries: list[dict] = []

    def _origin(self, table: dict, column: str):
        return table.get(column)

    def _locate(self, origin, frame: pl.DataFrame, index: int):
        """Return (source object, source row, source column) of one cell, if known."""
        if origin is None:
            return None, None, None
        if origin[0] == "variable":
            _, variable, by_label = origin
            label = frame.get_column(variable)[index]
            origin = by_label.get(label)
            if origin is None:
                return None, None, None
        _, resource, column = origin
        lineage = lineage_column(resource)
        row = frame.get_column(lineage)[index] if lineage in frame.columns else None
        return self.objects.get(resource), row, column

    def observe(self, step: dict, inputs: list[pl.DataFrame], output: pl.DataFrame) -> None:
        operator = step["operator"]
        params = step["parameters"]
        source = self.provenance[step["inputs"][0]]
        if operator in ("table.filter/1", "table.distinct/1"):
            table = dict(source)
        elif operator == "table.select/1":
            table = {column: source.get(column) for column in params["columns"]}
        elif operator == "table.join/1":
            right = self.provenance[step["inputs"][1]]
            table = dict(source)
            for column, origin in right.items():
                if column in params["keys"]:
                    continue
                table[f"{column}_right" if column in source else column] = origin
        elif operator == "table.unpivot/1":
            table = {column: source.get(column) for column in params["identifiers"]}
            table[params["variable"]] = None
            by_label = {}
            for column in params["columns"]:
                origin = source.get(column)
                if origin is not None and origin[0] == "column":
                    by_label[column] = origin
            table[params["value"]] = ("variable", params["variable"], by_label)
        elif operator == "table.derive/1":
            table = dict(source)
        else:
            raise ValueError(f"Unsupported audited operator: {operator}")

        derived = []
        if operator == "table.derive/1":
            original = inputs[0]
            if original.height != output.height:
                raise ValueError("Derive changed row cardinality unexpectedly")
            for target, expression in params["expressions"].items():
                if target in original.columns:
                    baseline = target
                else:
                    sources = _value_sources(expression)
                    baseline = next(iter(sources)) if len(sources) == 1 else None
                table[target] = source.get(baseline) if baseline else None
                if baseline is None:
                    derived.append({"field": target, "baseline": None, "read": output.height})
                    continue
                before = original.get_column(baseline).to_list()
                after = output.get_column(target).to_list()
                changed = 0
                for index, (old, new) in enumerate(zip(before, after, strict=True)):
                    if _equal(old, new):
                        continue
                    changed += 1
                    obj, row, column = self._locate(source.get(baseline), original, index)
                    self.entries.append(
                        {
                            "kind": "changed",
                            "rule": f"step:{step['id']}",
                            "rule_revision": self.rules_sha256,
                            "source_object": obj,
                            "source_row": row,
                            "source_column": column,
                            "before_json": json_value(old),
                            "after_json": json_value(new),
                            "message": None if baseline == target else f"from {baseline}",
                        }
                    )
                derived.append(
                    {
                        "field": target,
                        "baseline": baseline,
                        "read": output.height,
                        "changed": changed,
                        "unchanged": output.height - changed,
                    }
                )
        self.provenance[step["output"]] = table
        left_out = (
            inputs[0].height - output.height
            if operator in ("table.filter/1", "table.distinct/1")
            else 0
        )
        self.steps.append(
            {
                "step_id": step["id"],
                "operator": operator,
                "purpose": step.get("purpose"),
                "uses": step.get("uses", []),
                "input_tables": step["inputs"],
                "input_rows": [frame.height for frame in inputs],
                "output_table": step["output"],
                "output_rows": output.height,
                "records_left_out": left_out,
                "values_changed": sum(item.get("changed", 0) for item in derived),
                "derived_fields": derived,
            }
        )

    def column_origins(self, tables: dict[str, pl.DataFrame], names: list[str]) -> dict:
        """Name, per published table and column, the source column its values come from.

        ``{"source": "<resource>/<column>"}`` when all values come from one source
        column; after ``table.unpivot/1`` ``{"source_by": <variable column>, "sources":
        {<label>: "<resource>/<column>"}}``, where each row's label names the source
        column of its value; ``None`` when the origin is not known.
        """
        result = {}
        for name in names:
            frame = tables[name]
            table = self.provenance.get(name, {})
            columns = {}
            for column in _data_columns(frame):
                origin = table.get(column)
                if origin is None:
                    columns[column] = None
                elif origin[0] == "column":
                    columns[column] = {"source": f"{origin[1]}/{origin[2]}"}
                elif origin[1] in frame.columns:
                    columns[column] = {
                        "source_by": origin[1],
                        "sources": {
                            label: f"{item[1]}/{item[2]}"
                            for label, item in sorted(origin[2].items())
                        },
                    }
                else:
                    columns[column] = None
            result[name] = columns
        return result


def values_frame(entries: list[dict]) -> pl.DataFrame:
    """Return audit entries in a stable order as one table."""
    return pl.DataFrame(entries, schema=VALUE_SCHEMA)
