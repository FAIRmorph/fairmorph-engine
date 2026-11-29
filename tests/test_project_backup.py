"""A copy of a project folder is a complete backup (spec 4.6 (4)).

The copy verifies on its own, without the original. After a restore, project
verification detects a missing or changed source object, RUN artefact, export
artefact, rule file, import record and catalogue reference.
"""

import json
import shutil
import sqlite3

import pytest
from typer.testing import CliRunner

from fairmorph_engine.cli import app
from fairmorph_engine.core.export import verify_project
from tests.test_cli_run_export_e2e import _result, _run


@pytest.fixture
def backup(tmp_path):
    """A project with one RUN and one export, copied to another folder; the original is gone."""
    work = tmp_path / "work"
    work.mkdir()
    runner, project, run_id = _run(work)
    _result(runner.invoke(app, ["export-package", "--project", str(project), "--run-id", run_id]))
    copy = tmp_path / "restored" / "project"
    shutil.copytree(project, copy, symlinks=True)
    shutil.rmtree(tmp_path / "work")
    return copy, run_id


def _source_object(project):
    return next(path for path in (project / "objects" / "sha256").rglob("*") if path.is_file())


def _export(project):
    return next(path for path in (project / "exports").iterdir() if path.is_dir())


def _catalogue(project, statement):
    database = sqlite3.connect(project / "catalog" / "catalog.sqlite")
    try:
        assert database.execute(statement).rowcount == 1
        database.commit()
    finally:
        database.close()


def test_copied_project_verifies_without_the_original(backup):
    project, _ = backup
    verified = verify_project(project)
    assert verified["status"] == "verified"
    assert verified["source_objects"] == 1
    assert verified["completed_runs"] == 1
    assert verified["exports"] == 1


def _remove_object(project, run_id):
    _source_object(project).unlink()


def _change_object(project, run_id):
    with _source_object(project).open("ab") as stream:
        stream.write(b"C,1,1\n")


def _remove_run_artefact(project, run_id):
    (project / "runs" / run_id / "audit" / "values.parquet").unlink()


def _change_run_artefact(project, run_id):
    path = project / "runs" / run_id / "audit" / "summary.json"
    summary = json.loads(path.read_text(encoding="utf-8"))
    summary["counts"]["changed"] += 1
    path.write_text(json.dumps(summary), encoding="utf-8")


def _change_export_artefact(project, run_id):
    with (_export(project) / "package" / "observations.csv").open("a", encoding="utf-8") as stream:
        stream.write("C,adult,1,C-adult\n")


def _remove_rule_file(project, run_id):
    next((project / "configurations" / "rules").glob("*.json")).unlink()


def _change_import_record(project, run_id):
    path = next((project / "imports").rglob("manifest.json"))
    record = json.loads(path.read_text(encoding="utf-8"))
    record["sha256"] = "0" * 64
    path.write_text(json.dumps(record), encoding="utf-8")


def _remove_run_from_catalogue(project, run_id):
    _catalogue(project, f"DELETE FROM runs WHERE run_id = '{run_id}'")


def _remove_source_from_catalogue(project, run_id):
    _catalogue(project, "DELETE FROM source_resources")


def _remove_confirmation_from_catalogue(project, run_id):
    _catalogue(
        project,
        "DELETE FROM confirmations WHERE confirmation_id = "
        "(SELECT confirmation_id FROM confirmations WHERE kind = 'rule_set')",
    )


@pytest.mark.parametrize(
    "damage",
    [
        _remove_object,
        _change_object,
        _remove_run_artefact,
        _change_run_artefact,
        _change_export_artefact,
        _remove_rule_file,
        _change_import_record,
        _remove_run_from_catalogue,
        _remove_source_from_catalogue,
        _remove_confirmation_from_catalogue,
    ],
)
def test_verification_detects_damage_after_restore(backup, damage):
    project, run_id = backup
    damage(project, run_id)
    with pytest.raises(ValueError):
        verify_project(project)


def test_verify_project_command_fails_on_a_damaged_copy(backup):
    project, run_id = backup
    _remove_object(project, run_id)
    response = CliRunner().invoke(app, ["verify-project", "--project", str(project)])
    assert response.exit_code == 1
    result = json.loads(response.stdout.strip().splitlines()[-1])
    assert result["event"] == "result" and result["status"] == "error"
