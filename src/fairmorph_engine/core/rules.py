"""Rule files: field definitions, limits and declarative steps in one revision.

A rule file (``fairmorph.rules/1``) is the authoritative record of the decisions a
RUN depends on. It is stored content-addressed under ``configurations/rules/`` and
never changes. The catalogue indexes rule files and holds the append-only
confirmations; it keeps no second copy of the definitions.

Revisions:

- the rule file revision is the SHA-256 of the canonical file;
- a field revision is the SHA-256 of one canonical field definition;
- the rule set revision is the SHA-256 of the file without fields, title and
  parent, i.e. the resource bindings, steps, outputs and export mappings.

A confirmation names a person, a time and either one field revision or one rule
set revision. Confirmations therefore carry over to later rule files that contain
the same revision.
"""

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator

from fairmorph_engine.core.canonical import digest
from fairmorph_engine.core.sqlite_connection import connect

SCHEMA_VERSION = "fairmorph.rules/1"
_SCHEMA = Path(__file__).resolve().parents[1] / "contracts" / "rules.schema.json"
_SHA = re.compile(r"[0-9a-f]{64}")
_RULE_SET_EXCLUDED = ("fields", "title", "parent_sha256")
_ORDERED_TYPES = ("integer", "number", "date")


class ApprovalRequired(ValueError):
    """A RUN depends on a decision that has not been confirmed."""


def sha256(document) -> str:
    return digest(document)


def field_key(field: dict) -> str:
    return f"{field['resource']}/{field['name']}"


def field_revision(field: dict) -> str:
    return sha256(field)


def rule_set_revision(config: dict) -> str:
    return sha256({k: v for k, v in config.items() if k not in _RULE_SET_EXCLUDED})


def rules_path(project: Path, sha: str) -> Path:
    if not _SHA.fullmatch(sha):
        raise ValueError("Invalid rule file SHA-256")
    return project / "configurations" / "rules" / f"{sha}.json"


def validate_rules(config: dict) -> None:
    """Validate the contract and the references between resources, fields and steps."""
    if not isinstance(config, dict):
        raise ValueError("Rule file must be a JSON object")
    schema = json.loads(_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(config)
    keys = set()
    for field in config["fields"]:
        key = field_key(field)
        if key in keys:
            raise ValueError(f"Field {key} is defined twice")
        keys.add(key)
        if field["resource"] not in config["resources"]:
            raise ValueError(f"Field {key} refers to an unbound resource")
        if config["resources"][field["resource"]]["format"] != "csv":
            raise ValueError(f"Field {key}: field definitions are supported for CSV resources")
        extension = field["fairmorph"]
        if extension["status"] == "defined" and not field.get("description"):
            raise ValueError(f"Field {key} is defined but has no description")
        constraints = field.get("constraints", {})
        if {"minimum", "maximum"} & set(constraints) and field["type"] not in _ORDERED_TYPES:
            raise ValueError(f"Field {key}: minimum and maximum need an ordered type")
        missing = field.get("missingValues", [""])
        if set(extension.get("missing_meanings", {})) - set(missing):
            raise ValueError(f"Field {key}: a missing-value meaning has no missing-value token")
        conversions = extension.get("conversions", {})
        if conversions:
            if field["type"] not in ("integer", "number"):
                raise ValueError(f"Field {key}: conversions are supported for number fields")
            if set(conversions) & set(missing):
                raise ValueError(f"Field {key}: a token is both missing and converted")
            for token, conversion in conversions.items():
                value = conversion["value"]
                if field["type"] == "integer" and not isinstance(value, int):
                    raise ValueError(f"Field {key}: token {token!r} converts to a non-integer")
    for step in config["steps"]:
        unknown = set(step["uses"]) - keys
        if unknown:
            raise ValueError(f"Step {step['id']} uses undefined fields: {sorted(unknown)}")
    outputs = config["outputs"]
    if not set(outputs).issubset({step["output"] for step in config["steps"]}):
        raise ValueError("Published outputs must be produced by steps")
    dwca = config.get("mappings", {}).get("dwca")
    if dwca is not None:
        tables = [dwca["core"], *dwca.get("extensions", [])]
        row_types = [table["row_type"] for table in tables]
        if len(row_types) != len(set(row_types)):
            raise ValueError("Darwin Core mapping: each row type may appear once")
        for table in tables:
            if table["table"] not in outputs:
                raise ValueError(
                    f"Darwin Core mapping: {table['row_type']} refers to {table['table']}, "
                    "which is not a published output"
                )
            columns = list(table["terms"].values())
            if len(columns) != len(set(columns)):
                raise ValueError(
                    f"Darwin Core mapping: {table['row_type']} maps one column to several terms"
                )


def register_rules(project: Path, config: dict) -> dict:
    """Store a validated rule file content-addressed and index it."""
    if not (project / "project.json").is_file() or (project / "project.json").is_symlink():
        raise ValueError("Initialize project before registering a rule file")
    validate_rules(config)
    sha = sha256(config)
    path = rules_path(project, sha)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("Configuration symlink forbidden")
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != config:
            raise ValueError("Configuration collision")
    else:
        with path.open("x", encoding="utf-8") as target:
            json.dump(config, target, sort_keys=True, indent=2, ensure_ascii=False)
            target.write("\n")
    with _catalog(project) as db:
        db.execute(
            "INSERT OR IGNORE INTO rule_files VALUES (?, ?, ?)",
            (sha, config.get("parent_sha256"), datetime.now(UTC).isoformat()),
        )
    return {"rules_sha256": sha}


def load_rules(project: Path, sha: str) -> dict:
    path = rules_path(project, sha)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Pinned rule file missing")
    config = json.loads(path.read_text(encoding="utf-8"))
    validate_rules(config)
    if sha256(config) != sha:
        raise ValueError("Rule file checksum mismatch")
    return config


def _catalog(project: Path):
    catalog = project / "catalog" / "catalog.sqlite"
    if not catalog.is_file() or catalog.is_symlink():
        raise ValueError("Project catalog missing")
    db = connect(catalog)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS rule_files (
          rules_sha256 TEXT PRIMARY KEY,
          parent_sha256 TEXT,
          registered_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS confirmations (
          confirmation_id TEXT PRIMARY KEY,
          kind TEXT NOT NULL CHECK(kind IN ('field', 'rule_set')),
          revision TEXT NOT NULL,
          field_key TEXT,
          rules_sha256 TEXT NOT NULL REFERENCES rule_files(rules_sha256),
          confirmed_by TEXT NOT NULL,
          confirmed_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS confirmations_by_revision ON confirmations(kind, revision);
        """
    )
    return db


def confirm(project: Path, sha: str, confirmed_by: str, field_keys: list[str] | None = None):
    """Record a confirmation of selected fields, or of the rule set and all defined fields."""
    if not isinstance(confirmed_by, str) or not confirmed_by.strip():
        raise ValueError("A confirmation needs the name of the confirming person")
    config = load_rules(project, sha)
    fields = {field_key(field): field for field in config["fields"]}
    if field_keys is None:
        selected = [
            key for key, field in fields.items() if field["fairmorph"]["status"] == "defined"
        ]
        rows = [("rule_set", rule_set_revision(config), None)]
    else:
        if not field_keys or set(field_keys) - set(fields):
            raise ValueError(f"Unknown fields: {sorted(set(field_keys) - set(fields))}")
        selected = list(dict.fromkeys(field_keys))
        rows = []
    for key in selected:
        if fields[key]["fairmorph"]["status"] != "defined":
            raise ValueError(f"Field {key} is unresolved and cannot be confirmed")
        rows.append(("field", field_revision(fields[key]), key))
    now = datetime.now(UTC).isoformat()
    with _catalog(project) as db:
        if db.execute("SELECT 1 FROM rule_files WHERE rules_sha256=?", (sha,)).fetchone() is None:
            raise ValueError("Rule file is not registered")
        for kind, revision, key in rows:
            db.execute(
                "INSERT INTO confirmations VALUES (?, ?, ?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, kind, revision, key, sha, confirmed_by.strip(), now),
            )
    return approval_status(project, sha)


def _latest_confirmation(db, kind: str, revision: str) -> dict | None:
    row = db.execute(
        "SELECT confirmation_id, confirmed_by, confirmed_at FROM confirmations "
        "WHERE kind=? AND revision=? ORDER BY confirmed_at, confirmation_id LIMIT 1",
        (kind, revision),
    ).fetchone()
    if row is None:
        return None
    return {"confirmation_id": row[0], "confirmed_by": row[1], "confirmed_at": row[2]}


def approval_status(project: Path, sha: str, config: dict | None = None) -> dict:
    """Report which revisions of a rule file are confirmed and which steps use each field."""
    config = config if config is not None else load_rules(project, sha)
    used_by: dict[str, list[str]] = {}
    for step in config["steps"]:
        for key in step["uses"]:
            used_by.setdefault(key, []).append(step["id"])
    with _catalog(project) as db:
        rule_set = rule_set_revision(config)
        status = {
            "rules_sha256": sha,
            "rule_set": {
                "revision": rule_set,
                "confirmation": _latest_confirmation(db, "rule_set", rule_set),
            },
            "fields": [],
        }
        for field in config["fields"]:
            key = field_key(field)
            revision = field_revision(field)
            status["fields"].append(
                {
                    "key": key,
                    "revision": revision,
                    "status": field["fairmorph"]["status"],
                    "used_by": used_by.get(key, []),
                    "confirmation": _latest_confirmation(db, "field", revision),
                }
            )
    return status


def require_approval(project: Path, sha: str, config: dict) -> dict:
    """Return the confirmations a RUN relies on, or stop with *approval required*."""
    status = approval_status(project, sha, config)
    missing = []
    if status["rule_set"]["confirmation"] is None:
        missing.append("rule set")
    missing += [
        field["key"]
        for field in status["fields"]
        if field["used_by"] and field["confirmation"] is None
    ]
    if missing:
        raise ApprovalRequired("Approval required: " + ", ".join(missing))
    return status


def confirmation_exists(project: Path, confirmation: dict, kind: str, revision: str) -> bool:
    with _catalog(project) as db:
        row = db.execute(
            "SELECT confirmed_by, confirmed_at FROM confirmations "
            "WHERE confirmation_id=? AND kind=? AND revision=?",
            (confirmation["confirmation_id"], kind, revision),
        ).fetchone()
    return row == (confirmation["confirmed_by"], confirmation["confirmed_at"])
