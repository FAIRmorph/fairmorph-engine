"""Version-pinned field semantics registry.

A technical import can exist without field definitions. Each definition revision
is append-only; review is a separate event and never an implicit default.
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from fairmorph_engine.core.sqlite_connection import connect


def canonical_bytes(document: dict) -> bytes:
    """PoC canonical UTF-8 serialization, not yet an external RFC 8785 claim."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def digest(document: dict) -> str:
    return hashlib.sha256(canonical_bytes(document)).hexdigest()


def _catalog(project: Path) -> sqlite3.Connection:
    if not (project / "project.json").is_file():
        raise ValueError("Project must be initialized before registry use")
    db = project / "catalog" / "catalog.sqlite"
    if not db.is_file():
        raise ValueError("Project SQLite catalog missing")
    connection = connect(db)
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS source_fields (
          source_field_id TEXT PRIMARY KEY,
          resource_id TEXT NOT NULL REFERENCES source_resources(resource_id),
          field_locator TEXT NOT NULL,
          UNIQUE (resource_id, field_locator)
        );
        CREATE TABLE IF NOT EXISTS field_definition_revisions (
          revision_id TEXT PRIMARY KEY,
          source_field_id TEXT NOT NULL REFERENCES source_fields(source_field_id),
          parent_revision_id TEXT REFERENCES field_definition_revisions(revision_id),
          content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL,
          created_at TEXT NOT NULL,
          UNIQUE (source_field_id, content_sha256)
        );
        CREATE TABLE IF NOT EXISTS field_definition_reviews (
          review_id TEXT PRIMARY KEY,
          revision_id TEXT NOT NULL REFERENCES field_definition_revisions(revision_id),
          decision TEXT NOT NULL CHECK(decision IN ('approved', 'rejected')),
          reviewer TEXT NOT NULL, reviewed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS current_field_definitions (
          source_field_id TEXT PRIMARY KEY REFERENCES source_fields(source_field_id),
          revision_id TEXT NOT NULL REFERENCES field_definition_revisions(revision_id)
        );
        """
    )
    return connection


def _ensure_revision(db: sqlite3.Connection, revision_id: str) -> tuple[str, dict]:
    row = db.execute(
        "SELECT source_field_id, content_json, content_sha256 FROM field_definition_revisions "
        "WHERE revision_id=?",
        (revision_id,),
    ).fetchone()
    if row is None:
        raise ValueError("Unknown field definition revision")
    doc = json.loads(row[1])
    if digest(doc) != row[2]:
        raise ValueError("Corrupted field definition revision")
    return row[0], doc


def _field_schema() -> dict:
    source = Path(__file__).resolve().parents[1] / "contracts" / "SourceFieldDefinition.schema.json"
    return json.loads(source.read_text(encoding="utf-8"))


def define_field(
    project: Path,
    resource_id: str,
    locator: str,
    definition: dict,
    parent_revision_id: str | None = None,
) -> dict:
    """Persist an immutable, schema-validated v0.12 field semantic draft."""
    if not locator or not isinstance(definition, dict):
        raise ValueError("Field locator and definition are required")
    if definition.get("review_status", "unreviewed") != "unreviewed":
        raise ValueError("Confirmation must be recorded as a separate revision-bound event")
    field_id = "field-" + hashlib.sha256(f"{resource_id}\0{locator}".encode()).hexdigest()
    project_id = json.loads((project / "project.json").read_text(encoding="utf-8"))["project_id"]
    field_locator = {"kind": "column", "path": locator}
    content = {
        "contract_version": "1.0.0",
        "dataset_id": project_id,
        "source_resource_id": resource_id,
        "source_field_id": field_id,
        "field_locator": field_locator,
        "semantic_status": "unresolved",
        "review_status": "unreviewed",
        "definition_source": "unknown",
        "description": None,
        "value_semantics": {"missing_values": [], "zero_meaning": "unknown"},
        **definition,
    }
    schema = _field_schema()
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(content)
    if content["source_field_id"] != field_id or content["source_resource_id"] != resource_id:
        raise ValueError("Source identity must not be overridden")
    if content["dataset_id"] != project_id or content["field_locator"] != field_locator:
        raise ValueError("Field locator and dataset identity must not be overridden")
    checksum = digest(content)
    revision_id = "definition-" + checksum
    now = datetime.now(UTC).isoformat()
    with _catalog(project) as db:
        if (
            db.execute(
                "SELECT 1 FROM source_resources WHERE resource_id=?", (resource_id,)
            ).fetchone()
            is None
        ):
            raise ValueError("Field must belong to an imported resource")
        previous = db.execute(
            "SELECT revision_id FROM current_field_definitions WHERE source_field_id=?", (field_id,)
        ).fetchone()
        if previous and previous[0] != revision_id and parent_revision_id != previous[0]:
            raise ValueError("New definition must name current parent revision")
        if parent_revision_id and not previous:
            raise ValueError("Cannot specify a parent for the first revision")
        db.execute(
            "INSERT OR IGNORE INTO source_fields VALUES (?, ?, ?)", (field_id, resource_id, locator)
        )
        db.execute(
            "INSERT OR IGNORE INTO field_definition_revisions VALUES (?, ?, ?, ?, ?, ?)",
            (
                revision_id,
                field_id,
                parent_revision_id,
                canonical_bytes(content).decode(),
                checksum,
                now,
            ),
        )
        db.execute(
            "INSERT INTO current_field_definitions VALUES (?, ?) ON CONFLICT(source_field_id) "
            "DO UPDATE SET revision_id=excluded.revision_id",
            (field_id, revision_id),
        )
    return {
        "source_field_id": field_id,
        "revision_id": revision_id,
        "content_sha256": checksum,
        "status": content["semantic_status"],
    }


def review_field(project: Path, revision_id: str, reviewer: str, decision: str) -> dict:
    """Append a review; approval requires useful semantics and an explicit reviewer."""
    if decision not in ("approved", "rejected") or not reviewer.strip():
        raise ValueError("A reviewer and an explicit review decision are required")
    with _catalog(project) as db:
        _, definition = _ensure_revision(db, revision_id)
        if decision == "approved":
            if (
                not isinstance(definition.get("description"), str)
                or not definition["description"].strip()
            ):
                raise ValueError("A substantive description is required for approval")
            if definition["semantic_status"] != "defined":
                raise ValueError("Unresolved value semantics cannot be approved")
        prior = db.execute(
            "SELECT decision FROM field_definition_reviews WHERE revision_id=? ORDER BY reviewed_at DESC",
            (revision_id,),
        ).fetchone()
        if prior is not None:
            raise ValueError(
                "Revision already reviewed; create a new revision for a changed decision"
            )
        review_id = str(uuid.uuid4())
        timestamp = datetime.now(UTC).isoformat()
        db.execute(
            "INSERT INTO field_definition_reviews VALUES (?, ?, ?, ?, ?)",
            (review_id, revision_id, decision, reviewer, timestamp),
        )
    return {
        "review_id": review_id,
        "revision_id": revision_id,
        "decision": decision,
        "reviewer": reviewer,
        "reviewed_at": timestamp,
    }
