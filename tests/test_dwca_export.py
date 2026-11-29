"""Darwin Core Archive with EML from a verified RUN, and the RUN view for people."""

import csv
import io
import json
import zipfile

import pytest
from lxml import etree
from typer.testing import CliRunner

from fairmorph_engine import __version__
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


FIELDS = [
    _field("adults", constraints={"minimum": 0, "maximum": 2}),
    _field("juveniles", constraints={"minimum": 0}),
]


def _rules(events_id, counts_id, mappings=MAPPING, fields=FIELDS):
    rules = {
        "schema_version": "fairmorph.rules/1",
        "resources": {
            "events": {"resource_id": events_id, "format": "csv"},
            "counts": {"resource_id": counts_id, "format": "csv"},
        },
        "fields": json.loads(json.dumps(fields)),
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


def _project(
    tmp_path, mappings=MAPPING, counts="event_id,adults,juveniles\nE1,3,0\nE2,2,\n", fields=FIELDS
):
    project = tmp_path / "project"
    initialize_project(project)
    events = tmp_path / "events.csv"
    events.write_text("event_id,date,site\nE2,2026-01-12,B\nE1,2026-01-05,A\n", "utf-8")
    counts_file = tmp_path / "counts.csv"
    counts_file.write_text(counts, "utf-8")
    events_id = import_resource(project, events, "events")["resource_id"]
    counts_id = import_resource(project, counts_file, "counts")["resource_id"]
    config = _rules(events_id, counts_id, mappings, fields)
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
    assert software[0].findtext("version") == __version__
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


def test_export_pins_the_dataset_description_and_verification_checks_it(tmp_path):
    project, run_id, _ = _project(tmp_path)
    sha = _metadata(project, creators=[PERSON], contacts=[PERSON])
    run_snapshot = (project / "runs" / run_id / "inputs.snapshot.json").read_bytes()
    result = export_dwca(project, run_id, lambda *_a, **_k: None)
    assert result["dataset_metadata_revision_sha256"] == sha
    # The description is an input of the export; the RUN does not change.
    assert (project / "runs" / run_id / "inputs.snapshot.json").read_bytes() == run_snapshot
    assert verify_project(project)["exports"] == 1
    (project / "configurations" / "dataset-metadata" / f"{sha}.json").write_text("{}", "utf-8")
    with pytest.raises(ValueError, match="changed or missing"):
        verify_project(project)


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


def _meaning(name, zero_meaning, **fairmorph):
    field = next(f for f in FIELDS if f["name"] == name)
    return {**field, "fairmorph": {**field["fairmorph"], "zero_meaning": zero_meaning, **fairmorph}}


def test_occurrence_status_comes_from_the_confirmed_meaning_of_zero(tmp_path):
    fields = [_meaning("adults", "measured_value"), _meaning("juveniles", "absence")]
    counts = "event_id,adults,juveniles\nE1,3,0\nE2,2,4\n"
    project, run_id, _ = _project(tmp_path, counts=counts, fields=fields)
    origins = json.loads((project / "runs" / run_id / "audit" / "summary.json").read_text("utf-8"))[
        "column_origins"
    ]
    assert origins["occurrences"]["count"] == {
        "source_by": "stage",
        "sources": {"adults": "counts/adults", "juveniles": "counts/juveniles"},
    }
    assert origins["occurrences"]["event_id"] == {"source": "counts/event_id"}
    assert origins["occurrences"]["occurrence_id"] is None
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    result = export_dwca(project, run_id, lambda *_a, **_k: None)
    members = _archive(result)
    # Only values from the field whose confirmed meaning of zero is absence get a status.
    assert _rows(members["occurrence.csv"]) == [
        ["id", "individualCount", "lifeStage", "occurrenceID", "occurrenceStatus"],
        ["E1", "3", "adults", "E1-adults", ""],
        ["E1", "0", "juveniles", "E1-juveniles", "absent"],
        ["E2", "2", "adults", "E2-adults", ""],
        ["E2", "4", "juveniles", "E2-juveniles", "present"],
    ]
    assert result["derived_terms"] == [
        {
            "row_type": "Occurrence",
            "column": "count",
            "term": "occurrenceStatus",
            "from_term": "individualCount",
            "fields": ["counts/juveniles"],
            "other_fields": ["counts/adults"],
            "absent": 1,
            "present": 1,
            "not_set": 2,
        }
    ]
    methods = " ".join(etree.fromstring(members["eml.xml"]).xpath("//methods//para/text()"))
    assert "occurrenceStatus is set from individualCount for values from counts/juveniles" in (
        methods
    )
    assert "Values from counts/adults have no occurrenceStatus" in methods


def test_no_status_without_a_confirmed_absence_meaning(tmp_path):
    project, run_id, _ = _project(tmp_path)
    _metadata(project, creators=[PERSON], contacts=[PERSON])
    result = export_dwca(project, run_id, lambda *_a, **_k: None)
    header = _rows(_archive(result)["occurrence.csv"])[0]
    assert "occurrenceStatus" not in header
    assert result["derived_terms"][0]["absent"] == 0
    assert result["derived_terms"][0]["other_fields"] == ["counts/adults", "counts/juveniles"]


def test_changed_empty_cell_answer_gives_a_new_audited_run(tmp_path):
    """Changing the empty-cell answer converts exactly those cells; the first RUN stays."""
    from fairmorph_engine.core.field_commands import revise_field
    from fairmorph_engine.core.project_execution import execute_project_run
    from fairmorph_engine.core.run_view import list_runs

    fields = [_meaning("adults", "absence"), _meaning("juveniles", "absence")]
    project, first, config = _project(tmp_path, fields=fields)
    first_files = {
        path.relative_to(project / "runs" / first): path.read_bytes()
        for path in (project / "runs" / first).rglob("*")
        if path.is_file()
    }
    old_sha = json.loads((project / "project.json").read_text("utf-8"))["active_rules_sha256"]
    answer = _meaning(
        "juveniles", "absence", conversions={"": {"value": 0, "meaning": "No juveniles present"}}
    )
    answer["missingValues"] = []
    revised = revise_field(project, old_sha, answer)
    assert revised["field"]["confirmation"] is None
    confirm(project, revised["rules_sha256"], "curator", ["counts/juveniles"])
    select_project_rules(project, revised["rules_sha256"])
    second = execute_project_run(project)["run_id"]

    view = show_run(project, second)
    changed = [entry for entry in view["entries"] if entry["kind"] == "changed"]
    assert [(e["source_row"], e["source_column"], e["rule"]) for e in changed] == [
        (3, "juveniles", "field:counts/juveniles")
    ]
    assert (changed[0]["before"], changed[0]["after"]) == (
        {"type": "string", "value": ""},
        {"type": "integer", "value": 0},
    )
    assert changed[0]["rule_revision"] == revised["field"]["revision"]
    juveniles = next(f for f in view["fields"] if f["key"] == "counts/juveniles")
    assert (juveniles["changed"], juveniles["missing"], juveniles["zeros"]) == (1, 0, 1)

    _metadata(project, creators=[PERSON], contacts=[PERSON])
    members = _archive(export_dwca(project, second, lambda *_a, **_k: None))
    assert ["E2", "0", "juveniles", "E2-juveniles", "absent"] in _rows(members["occurrence.csv"])
    methods = " ".join(etree.fromstring(members["eml.xml"]).xpath("//methods//para/text()"))
    assert 'a cell holding "" is read as 0 (No juveniles present)' in methods
    assert "1 were changed by the conversion" in methods

    # The first RUN is unchanged, still verifies, and keeps its earlier answer.
    assert show_run(project, first)["verified"] is True
    assert {
        path.relative_to(project / "runs" / first): path.read_bytes()
        for path in (project / "runs" / first).rglob("*")
        if path.is_file()
    } == first_files
    runs = list_runs(project)["runs"]
    assert [run["run_id"] for run in runs] == [first, second]
    assert [run["rules_sha256"] for run in runs] == [old_sha, revised["rules_sha256"]]
    revisions = [next(f for f in run["fields"] if f["key"] == "counts/juveniles") for run in runs]
    assert revisions[0]["revision"] != revisions[1]["revision"]
    assert revisions[1]["revision"] == revised["field"]["revision"]
    assert [(r["changed"], r["missing"]) for r in revisions] == [(0, 1), (1, 0)]
    assert runs[0]["rule_set_revision"] == runs[1]["rule_set_revision"]
    assert all(run["intact"] for run in runs)


def test_list_runs_reports_a_damaged_run_without_failing(tmp_path):
    from fairmorph_engine.core.run_view import list_runs

    project, run_id, _ = _project(tmp_path)
    (project / "runs" / run_id / "audit" / "summary.json").write_text("{}", "utf-8")
    runs = list_runs(project)["runs"]
    assert runs[0]["intact"] is False
    assert "summary.json" in runs[0]["problem"]
    response = CliRunner().invoke(app, ["list-runs", "--project", str(project)])
    assert response.exit_code == 0, response.stdout
    assert json.loads(response.stdout)["data"]["runs"][0]["run_id"] == run_id
