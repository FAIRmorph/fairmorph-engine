"""Darwin Core Archive with EML from a verified RUN, and the RUN view for people."""

import csv
import io
import json
import zipfile

import pytest
from lxml import etree
from typer.testing import CliRunner

from fairmorph_engine.cli import app
from fairmorph_engine.core.dwca_export import EML_XSD, export_dwca
from fairmorph_engine.core.export import verify_project
from fairmorph_engine.core.project import import_resource, initialize_project
from fairmorph_engine.core.project_execution import execute_project_run, select_project_rules
from fairmorph_engine.core.project_metadata import (
    approve_dataset_metadata,
    stage_dataset_metadata,
)
from fairmorph_engine.core.rules import confirm, field_revision, register_rules
from fairmorph_engine.core.run_view import show_run

PERSON = {"given_name": "Ada", "surname": "Example", "organization": "Synthetic Institute"}
MAPPING = {
    "dwca": {
        "core": {
            "row_type": "Event",
            "table": "event_table",
            "id": "event_id",
            "terms": {"eventID": "event_id", "eventDate": "date", "locality": "site"},
        },
        "extensions": [
            {
                "row_type": "Occurrence",
                "table": "occurrences",
                "id": "event_id",
                "terms": {
                    "occurrenceID": "occurrence_id",
                    "individualCount": "count",
                    "lifeStage": "stage",
                },
            }
        ],
    }
}


def _field(name, **extra):
    return {
        "resource": "counts",
        "name": name,
        "type": "integer",
        "description": f"Synthetic count of {name}",
        "fairmorph": {"status": "defined", "counting_unit": "individual"},
        **extra,
    }


def _rules(events_id, counts_id, mappings=MAPPING):
    rules = {
        "schema_version": "fairmorph.rules/1",
        "resources": {
            "events": {"resource_id": events_id, "format": "csv"},
            "counts": {"resource_id": counts_id, "format": "csv"},
        },
        "fields": [
            _field("adults", constraints={"minimum": 0, "maximum": 2}),
            _field("juveniles", constraints={"minimum": 0}),
        ],
        "steps": [
            {
                "id": "events",
                "operator": "table.select/1",
                "inputs": ["events"],
                "output": "event_table",
                "parameters": {"columns": ["event_id", "date", "site"]},
                "purpose": "Keep the event columns.",
                "uses": [],
            },
            {
                "id": "long",
                "operator": "table.unpivot/1",
                "inputs": ["counts"],
                "output": "long",
                "parameters": {
                    "identifiers": ["event_id"],
                    "columns": ["adults", "juveniles"],
                    "variable": "stage",
                    "value": "count",
                },
                "purpose": "One record per event and life stage.",
                "uses": ["counts/adults", "counts/juveniles"],
            },
            {
                "id": "recorded",
                "operator": "table.filter/1",
                "inputs": ["long"],
                "output": "recorded",
                "parameters": {
                    "predicate": {"column": "count", "op": "is_not_null", "value": None}
                },
                "purpose": "Leave out stages without a recorded count.",
                "uses": [],
            },
            {
                "id": "identify",
                "operator": "table.derive/1",
                "inputs": ["recorded"],
                "output": "occurrences",
                "parameters": {
                    "expressions": {
                        "occurrence_id": {
                            "concat": [
                                {"column": "event_id"},
                                {"literal": "-"},
                                {"column": "stage"},
                            ]
                        }
                    }
                },
                "purpose": "Identify each occurrence by event and life stage.",
                "uses": [],
            },
        ],
        "outputs": ["event_table", "occurrences"],
    }
    if mappings is not None:
        rules["mappings"] = mappings
    return rules


def _metadata(project, **document):
    drafts = project / "configurations" / "drafts"
    drafts.mkdir(parents=True, exist_ok=True)
    (drafts / "dataset-metadata.json").write_text(
        json.dumps(
            {
                "schema_version": "fairmorph.dataset-metadata/1",
                "title": "Synthetic survey counts",
                "parent_revision_sha256": None,
                **document,
            }
        ),
        encoding="utf-8",
    )
    sha = stage_dataset_metadata(project)["revision_sha256"]
    (drafts / "dataset-metadata-approval.json").write_text(
        json.dumps(
            {
                "schema_version": "fairmorph.dataset-metadata-approval/1",
                "decision": "approve",
                "revision_sha256": sha,
                "confirmed_by": "curator",
            }
        ),
        encoding="utf-8",
    )
    approved = approve_dataset_metadata(project)
    assert approved["metadata"]["title"] == "Synthetic survey counts"
    return sha


def _project(tmp_path, mappings=MAPPING, counts="event_id,adults,juveniles\nE1,3,0\nE2,2,\n"):
    project = tmp_path / "project"
    initialize_project(project)
    events = tmp_path / "events.csv"
    events.write_text("event_id,date,site\nE2,2026-01-12,B\nE1,2026-01-05,A\n", "utf-8")
    counts_file = tmp_path / "counts.csv"
    counts_file.write_text(counts, "utf-8")
    events_id = import_resource(project, events, "events")["resource_id"]
    counts_id = import_resource(project, counts_file, "counts")["resource_id"]
    config = _rules(events_id, counts_id, mappings)
    sha = register_rules(project, config)["rules_sha256"]
    confirm(project, sha, "curator")
    select_project_rules(project, sha)
    run_id = execute_project_run(project)["run_id"]
    return project, run_id, config


def _archive(result):
    with zipfile.ZipFile(result["archive_path"]) as package:
        return {name: package.read(name) for name in package.namelist()}


def _rows(data: bytes):
    return list(csv.reader(io.StringIO(data.decode("utf-8"))))


def test_archive_holds_mapped_tables_meta_xml_and_valid_eml(tmp_path):
    project, run_id, config = _project(tmp_path)
    _metadata(
        project,
        abstract="Synthetic counts for testing.",
        license="https://creativecommons.org/publicdomain/zero/1.0/legalcode",
        creators=[PERSON],
        contacts=[PERSON],
    )
    result = export_dwca(project, run_id, lambda *_a, **_k: None)
    members = _archive(result)
    assert sorted(members) == ["eml.xml", "event.csv", "meta.xml", "occurrence.csv"]
    assert _rows(members["event.csv"]) == [
        ["eventID", "eventDate", "locality"],
        ["E1", "2026-01-05", "A"],
        ["E2", "2026-01-12", "B"],
    ]
    # Empty cells are left out by the confirmed filter step, zeros are kept.
    assert _rows(members["occurrence.csv"]) == [
        ["id", "individualCount", "lifeStage", "occurrenceID"],
        ["E1", "3", "adults", "E1-adults"],
        ["E1", "0", "juveniles", "E1-juveniles"],
        ["E2", "2", "adults", "E2-adults"],
    ]
    meta = etree.fromstring(members["meta.xml"])
    ns = {"d": "http://rs.tdwg.org/dwc/text/"}
    assert meta.get("metadata") == "eml.xml"
    assert meta.xpath("./d:extension/d:coreid/@index", namespaces=ns) == ["0"]
    assert meta.xpath("./d:extension/d:field/@index", namespaces=ns) == ["1", "2", "3"]

    eml = etree.fromstring(members["eml.xml"])
    etree.XMLSchema(etree.parse(str(EML_XSD))).assertValid(eml)
    assert eml.findtext("dataset/title") == "Synthetic survey counts"
    assert eml.findtext("dataset/licensed/identifier") == "CC0-1.0"
    methods = " ".join(eml.xpath("//methods//para/text()"))
    juveniles = next(f for f in config["fields"] if f["name"] == "juveniles")
    assert f"RUN {run_id}" in methods
    assert f"answer revision {field_revision(juveniles)}" in methods
    assert "1 were read as values (1 of them zero, kept as zero)" in methods
    assert "1 held a missing value and were kept as missing" in methods
    assert "Leave out stages without a recorded count." in methods
    assert "0 changed values, 0 rejected values and 1 findings" in methods
    assert "curator" not in members["eml.xml"].decode("utf-8")
    software = eml.xpath("//methods/methodStep/software")
    assert len(software) == 1
    assert software[0].findtext("title") == "FAIRmorph Engine"
    assert software[0].findtext("version") == "0.1.0"
    assert software[0].findtext("licenseURL") == "https://www.apache.org/licenses/LICENSE-2.0"

    verified = verify_project(project)
    assert verified["exports"] == 1
    record = json.loads(
        (project / "exports" / result["export_id"] / "export-manifest.json").read_text("utf-8")
    )
    assert record["profile_id"] == "darwin-core-archive"
    assert record["dataset_metadata_revision_sha256"] == result["dataset_metadata_revision_sha256"]


def test_two_exports_of_one_run_have_identical_archives(tmp_path):
    project, run_id, _ = _project(tmp_path)
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    first = export_dwca(project, run_id, lambda *_a, **_k: None)
    second = export_dwca(project, run_id, lambda *_a, **_k: None)
    assert first["export_id"] != second["export_id"]
    assert first["archive_sha256"] == second["archive_sha256"]


def test_export_needs_a_mapping_and_approved_people(tmp_path):
    project, run_id, _ = _project(tmp_path, mappings=None)
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    with pytest.raises(ValueError, match="no Darwin Core mapping"):
        export_dwca(project, run_id, lambda *_a, **_k: None)

    project, run_id, _ = _project(tmp_path / "other")
    with pytest.raises(ValueError, match="No approved dataset metadata"):
        export_dwca(project, run_id, lambda *_a, **_k: None)
    _metadata(project, creators=[PERSON])
    with pytest.raises(ValueError, match="one creator and one contact"):
        export_dwca(project, run_id, lambda *_a, **_k: None)
    assert not any((project / "exports").iterdir())


def test_extension_records_must_refer_to_core_records(tmp_path):
    counts = "event_id,adults,juveniles\nE1,1,0\nE9,1,0\n"
    project, run_id, _ = _project(tmp_path, counts=counts)
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    with pytest.raises(ValueError, match="unknown core records"):
        export_dwca(project, run_id, lambda *_a, **_k: None)


def test_mapping_must_name_published_outputs():
    from fairmorph_engine.core.rules import validate_rules

    mapping = json.loads(json.dumps(MAPPING))
    mapping["dwca"]["extensions"][0]["table"] = "recorded"
    with pytest.raises(ValueError, match="not a published output"):
        validate_rules(_rules("a", "b", mapping))
    mapping["dwca"]["extensions"][0]["row_type"] = "Event"
    with pytest.raises(ValueError, match="each row type may appear once"):
        validate_rules(_rules("a", "b", mapping))


def test_mapping_is_part_of_the_rule_set_revision():
    from fairmorph_engine.core.rules import rule_set_revision

    assert rule_set_revision(_rules("a", "b")) != rule_set_revision(_rules("a", "b", None))


def test_show_run_lists_counts_and_located_entries(tmp_path):
    project, run_id, _ = _project(tmp_path)
    view = show_run(project, run_id)
    assert view["verified"] is True
    assert view["counts"] == {"changed": 0, "rejected": 0, "finding": 1}
    juveniles = next(f for f in view["fields"] if f["key"] == "counts/juveniles")
    assert (juveniles["read"], juveniles["missing"], juveniles["zeros"]) == (2, 1, 1)
    assert juveniles["definition"]["type"] == "integer"
    assert [entry["kind"] for entry in view["entries"]] == ["finding"]
    finding = view["entries"][0]
    assert (finding["source_row"], finding["source_column"]) == (2, "adults")
    assert finding["before"] == {"type": "integer", "value": 3}
    sources = {source["name"]: source["original_names"] for source in view["sources"]}
    assert sources == {"counts": ["counts.csv"], "events": ["events.csv"]}
    assert view["has_dwca_mapping"] is True
    assert show_run(project, run_id, limit=0)["entries"] == []
    assert show_run(project, run_id, limit=0)["entries_total"] == 1


def test_cli_export_dwca_and_show_run(tmp_path):
    project, run_id, _ = _project(tmp_path)
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    runner = CliRunner()
    response = runner.invoke(app, ["export-dwca", "--project", str(project), "--run-id", run_id])
    assert response.exit_code == 0, response.stdout
    result = json.loads(response.stdout.splitlines()[-1])
    assert result["data"]["tables"] == [
        {"row_type": "Event", "file": "event.csv", "rows": 2},
        {"row_type": "Occurrence", "file": "occurrence.csv", "rows": 3},
    ]
    shown = runner.invoke(app, ["show-run", "--project", str(project), "--run-id", run_id])
    assert shown.exit_code == 0, shown.stdout
    exports = json.loads(shown.stdout)["data"]["exports"]
    assert [item["profile_id"] for item in exports] == ["darwin-core-archive"]
    handshake = json.loads(runner.invoke(app, ["handshake"]).output)["data"]["commands"]
    assert {"export-dwca", "show-run"} <= set(handshake)
