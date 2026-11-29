"""Field definitions: technical import without semantics, append-only revisions."""

import sqlite3

import pytest

from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.registry import define_field, review_field


def _resource(tmp_path):
    project = tmp_path / "p.fairmorph"
    initialize_project(project)
    source = tmp_path / "counts.csv"
    source.write_text("count\n0\n3\n", encoding="utf-8")
    return project, import_resource(project, source, "table")


def test_unresolved_field_is_stored_but_cannot_be_approved(tmp_path):
    project, resource = _resource(tmp_path)
    field = define_field(
        project,
        resource["resource_id"],
        "csv:count",
        {"description": None, "semantic_status": "unresolved", "definition_source": "unknown"},
    )
    assert field["status"] == "unresolved"
    with pytest.raises(ValueError, match="description"):
        review_field(project, field["revision_id"], "scientist", "approved")


def test_field_revisions_are_append_only(tmp_path):
    project, resource = _resource(tmp_path)
    content = {
        "description": "Number of animals counted",
        "semantic_status": "defined",
        "value_semantics": {"missing_values": [], "zero_meaning": "true_zero"},
        "definition_source": "source_documentation",
        "counting_unit": "individual",
    }
    first = define_field(project, resource["resource_id"], "csv:count", content)
    review_field(project, first["revision_id"], "publisher", "approved")
    second = define_field(
        project,
        resource["resource_id"],
        "csv:count",
        {**content, "description": "Number of surveyed individuals"},
        parent_revision_id=first["revision_id"],
    )
    assert second["revision_id"] != first["revision_id"]
    assert second["source_field_id"] == first["source_field_id"]
    with sqlite3.connect(project / "catalog" / "catalog.sqlite") as db:
        rows = db.execute(
            "SELECT revision_id, parent_revision_id FROM field_definition_revisions "
            "ORDER BY created_at"
        ).fetchall()
    assert rows == [(first["revision_id"], None), (second["revision_id"], first["revision_id"])]
