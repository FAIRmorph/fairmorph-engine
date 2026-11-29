"""Read source tables and apply confirmed field definitions before any step.

For each defined field of a CSV resource the original cell text is read as is:

- a cell equal to one of the field's missing-value tokens is missing (no change);
- a cell equal to a converted token (``fairmorph.conversions``) is read as the
  value of the conversion, for example an empty cell as ``0``; this is a change
  and the audit records each such cell with the field revision as its rule;
- any other cell is converted to the field's Table Schema type; a cell that cannot
  be converted is *rejected*: the table holds it as missing and the audit records
  the original text;
- converted values outside a constraint are kept and recorded as *findings*.

The field counts state how many cells were read, missing, changed by a
conversion, valid (and, for numbers, how many of them are zero in the source),
rejected and findings.

Columns without a field definition are read as text, unchanged: no type is
inferred and nothing is checked. An empty cell is missing, as by the Table Schema
default.
"""

import csv
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import polars as pl

from fairmorph_engine.core.rules import field_key, field_revision
from fairmorph_engine.core.steps import LINEAGE_PREFIX, lineage_column

_DTYPES = {
    "string": pl.String,
    "integer": pl.Int64,
    "number": pl.Float64,
    "boolean": pl.Boolean,
    "date": pl.Date,
}
_TRUE = ("true", "True", "TRUE", "1")
_FALSE = ("false", "False", "FALSE", "0")
_INTEGER = re.compile(r"[+-]?\d+")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _convert(field_type: str, raw: str):
    """Return (value, ok) for one cell text under a Table Schema type."""
    if field_type == "string":
        return raw, True
    if field_type == "integer":
        return (int(raw), True) if _INTEGER.fullmatch(raw) else (None, False)
    if field_type == "number":
        try:
            number = Decimal(raw)
        except InvalidOperation:
            return None, False
        if raw != raw.strip() or not number.is_finite():
            return None, False
        return float(number), True
    if field_type == "boolean":
        if raw in _TRUE:
            return True, True
        if raw in _FALSE:
            return False, True
        return None, False
    if field_type == "date":
        if not _DATE.fullmatch(raw):
            return None, False
        try:
            return date.fromisoformat(raw), True
        except ValueError:
            return None, False
    raise ValueError(f"Unsupported field type: {field_type}")


def _bound(field_type: str, value):
    if field_type == "date" and isinstance(value, str):
        converted, ok = _convert("date", value)
        if not ok:
            raise ValueError(f"Invalid date limit: {value}")
        return converted
    return value


def json_value(value) -> str:
    """Encode one audited value with its kind; missing stays distinct from zero."""
    if value is None:
        encoded = {"type": "missing"}
    elif isinstance(value, bool):
        encoded = {"type": "boolean", "value": value}
    elif isinstance(value, int):
        encoded = {"type": "integer", "value": value}
    elif isinstance(value, float):
        encoded = {"type": "number", "value": value}
    elif isinstance(value, date):
        encoded = {"type": "date", "value": value.isoformat()}
    else:
        encoded = {"type": "string", "value": str(value)}
    return json.dumps(encoded, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def read_csv_columns(path: Path, wanted: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    """Check the CSV structure and return the header and the raw text of wanted columns."""
    raw = {name: [] for name in wanted}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader)
        except StopIteration as error:
            raise ValueError("CSV source has no header row") from error
        if len(header) != len(set(header)):
            raise ValueError("CSV header contains duplicate column names")
        if any(name.startswith(LINEAGE_PREFIX) for name in header):
            raise ValueError(f"CSV column names must not start with {LINEAGE_PREFIX}")
        missing = set(wanted) - set(header)
        if missing:
            raise ValueError(f"Defined fields not in the source header: {sorted(missing)}")
        positions = {name: header.index(name) for name in wanted}
        for row in reader:
            if not row and len(header) == 1:
                row = [""]  # in a one-column file an empty line is one empty cell
            if len(row) != len(header):
                raise ValueError(f"Malformed CSV row at line {reader.line_num}")
            for name, position in positions.items():
                raw[name].append(row[position])
    return header, raw


def read_source(name: str, path: Path, fmt: str, fields: list[dict], object_sha: str):
    """Read one bound resource with lineage, typed fields, audit entries and field counts."""
    if fmt != "csv":
        frame = pl.read_parquet(path)
        return (
            frame.with_columns(
                pl.int_range(1, frame.height + 1, dtype=pl.Int64).alias(lineage_column(name))
            ),
            [],
            [],
        )
    defined = [field for field in fields if field["resource"] == name]
    _, raw = read_csv_columns(path, [field["name"] for field in defined])
    # Every column is read as text, nothing is inferred (spec 5.4 (2)); defined
    # columns then take their values from the original cells.
    frame = pl.read_csv(path, infer_schema=False)
    entries, summaries = [], []
    columns = []
    for field in defined:
        values, field_entries, summary = _check_field(field, raw[field["name"]], object_sha)
        columns.append(pl.Series(field["name"], values, dtype=_DTYPES[field["type"]]))
        entries += field_entries
        summaries.append(summary)
    if columns:
        frame = frame.with_columns(columns)
    # Row 1 is the header; the first record is row 2.
    frame = frame.with_columns(
        pl.int_range(2, frame.height + 2, dtype=pl.Int64).alias(lineage_column(name))
    )
    return frame, entries, summaries


def _check_field(field: dict, cells: list[str], object_sha: str):
    key = field_key(field)
    revision = field_revision(field)
    field_type = field["type"]
    missing_tokens = set(field.get("missingValues", [""]))
    conversions = field["fairmorph"].get("conversions", {})
    constraints = field.get("constraints", {})
    values, entries = [], []
    counts = Counter()

    def entry(kind, row, before, after, message):
        entries.append(
            {
                "kind": kind,
                "rule": f"field:{key}",
                "rule_revision": revision,
                "source_object": object_sha,
                "source_row": row,
                "source_column": field["name"],
                "before_json": json_value(before),
                "after_json": json_value(after),
                "message": message,
            }
        )

    for index, text in enumerate(cells):
        row = index + 2
        counts["read"] += 1
        if text in missing_tokens:
            counts["missing"] += 1
            values.append(None)
            if constraints.get("required"):
                counts["findings"] += 1
                entry("finding", row, text, text, "required value is missing")
            continue
        if text in conversions:
            value = conversions[text]["value"]
            value = float(value) if field_type == "number" else value
            counts["changed"] += 1
            entry("changed", row, text, value, f"conversion of {json.dumps(text)}")
            checked = str(value)
        else:
            value, ok = _convert(field_type, text)
            if not ok:
                counts["rejected"] += 1
                values.append(None)
                entry("rejected", row, text, None, f"not a valid {field_type}")
                continue
            counts["valid"] += 1
            if field_type in ("integer", "number") and value == 0:
                counts["zeros"] += 1
            checked = text
        values.append(value)
        problems = []
        if "minimum" in constraints and value < _bound(field_type, constraints["minimum"]):
            problems.append(f"below minimum {constraints['minimum']}")
        if "maximum" in constraints and value > _bound(field_type, constraints["maximum"]):
            problems.append(f"above maximum {constraints['maximum']}")
        if "enum" in constraints:
            allowed = [
                _convert(field_type, item)[0] if isinstance(item, str) else item
                for item in constraints["enum"]
            ]
            if value not in allowed:
                problems.append("not an allowed value")
        if "pattern" in constraints and not re.fullmatch(constraints["pattern"], checked):
            problems.append(f"does not match pattern {constraints['pattern']}")
        for problem in problems:
            counts["findings"] += 1
            entry("finding", row, value, value, problem)
    if constraints.get("unique"):
        seen = Counter(value for value in values if value is not None)
        for index, value in enumerate(values):
            if value is not None and seen[value] > 1:
                counts["findings"] += 1
                entry("finding", index + 2, value, value, "value is not unique")
    summary = {
        "key": key,
        "revision": revision,
        "type": field_type,
        "read": counts["read"],
        "missing": counts["missing"],
        "changed": counts["changed"],
        "valid": counts["valid"],
        **({"zeros": counts["zeros"]} if field_type in ("integer", "number") else {}),
        "rejected": counts["rejected"],
        "findings": counts["findings"],
    }
    return values, entries, summary
