"""Fault injection at RUN publication and recovery boundaries."""

import json
import sqlite3

import pytest

from fairmorph_engine.core import pipeline_run
from fairmorph_engine.core.export import verify_project
from fairmorph_engine.core.run_recovery import reconcile_runs
from tests.rules_helper import register_confirmed


def _prepare(tmp_path):
    # Use the public project and import API, not a dataset fixture or test shim.
    from fairmorph_engine.core.project import import_resource, initialize_project

    project = tmp_path / "generic.fairmorph"
    initialize_project(project, "Independent survey")
    source = tmp_path / "observations.csv"
    source.write_bytes(b"station,juvenile,adult\na,0,2\nb,,3\n")
    resource = import_resource(project, source, "measurements")
    config = {
        "schema_version": "fairmorph.pipeline/1",
        "resources": {"survey": {"resource_id": resource["resource_id"], "format": "csv"}},
        "steps": [
            {
                "id": "long",
                "operator": "table.unpivot/1",
                "inputs": ["survey"],
                "output": "observations",
                "parameters": {
                    "identifiers": ["station"],
                    "columns": ["juvenile", "adult"],
                    "variable": "stage",
                    "value": "count",
                },
            }
        ],
        "outputs": ["observations"],
    }
    sha = pipeline_run.register_pipeline(project, config)["pipeline_sha256"]
    return project, sha


def _catalog_ids(project):
    with sqlite3.connect(project / "catalog" / "catalog.sqlite") as db:
        return {row[0] for row in db.execute("SELECT run_id FROM runs")}


def _index_ids(project):
    return json.loads((project / "project.json").read_text(encoding="utf-8"))["run_ids"]


@pytest.mark.parametrize("boundary", ["publish_directory", "publish_index"])
def test_io_fault_rolls_back_publication_and_preserves_pending(tmp_path, monkeypatch, boundary):
    project, sha = _prepare(tmp_path)
    original = pipeline_run.os.replace

    def interrupted(source, target):
        source_name = source.name
        if boundary == "publish_directory" and source_name.startswith(".pending-"):
            raise OSError("injected directory publication failure")
        if boundary == "publish_index" and source_name.startswith(".project."):
            raise OSError("injected project index publication failure")
        return original(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(pipeline_run.os, "replace", interrupted)
        with pytest.raises(OSError, match="injected"):
            pipeline_run.execute_pipeline_run(project, sha)

    assert _index_ids(project) == []
    assert _catalog_ids(project) == set()
    assert not [p for p in (project / "runs").iterdir() if not p.name.startswith(".pending-")]
    assert len(list((project / "runs").glob(".pending-*/FAILED"))) == 1
    assert reconcile_runs(project)["recovered"] == []
    assert verify_project(project)["completed_runs"] == 0


def test_failed_output_write_is_not_published(tmp_path, monkeypatch):
    """A failure while writing outputs keeps pending diagnostics and no completed RUN."""
    project, sha = _prepare(tmp_path)

    def failing_write(self, path, *args, **kwargs):
        raise OSError("disk failure")

    monkeypatch.setattr(pipeline_run.pl.DataFrame, "write_parquet", failing_write)
    with pytest.raises(OSError, match="disk failure"):
        pipeline_run.execute_pipeline_run(project, sha)
    assert len(list((project / "runs").glob(".pending-*/FAILED"))) == 1
    assert _index_ids(project) == []
    assert _catalog_ids(project) == set()


@pytest.mark.parametrize("boundary", ["directory_only", "index_only", "catalog_only"])
def test_crash_boundary_reconciles_all_indexes(tmp_path, boundary):
    project, sha = _prepare(tmp_path)
    run_id = pipeline_run.execute_pipeline_run(project, sha)["run_id"]

    # Simulate process termination after publishing the immutable RUN directory,
    # but before one or both independent indexes became durable.
    if boundary in ("directory_only", "catalog_only"):
        with sqlite3.connect(project / "catalog" / "catalog.sqlite") as db:
            db.execute("DELETE FROM runs WHERE run_id=?", (run_id,))
    if boundary in ("directory_only", "index_only"):
        path = project / "project.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        index["run_ids"] = []
        path.write_text(json.dumps(index), encoding="utf-8")

    result = reconcile_runs(project)
    assert result["recovered"] == [run_id]
    assert _catalog_ids(project) == {run_id}
    assert _index_ids(project) == [run_id]
    assert verify_project(project)["completed_runs"] == 1
    assert reconcile_runs(project)["recovered"] == []


def test_recovery_index_replace_failure_rolls_back_catalog(tmp_path, monkeypatch):
    project, sha = _prepare(tmp_path)
    run_id = pipeline_run.execute_pipeline_run(project, sha)["run_id"]
    with sqlite3.connect(project / "catalog" / "catalog.sqlite") as db:
        db.execute("DELETE FROM runs WHERE run_id=?", (run_id,))
    index_path = project / "project.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["run_ids"] = []
    index_path.write_text(json.dumps(index), encoding="utf-8")

    from fairmorph_engine.core import run_recovery

    original = run_recovery.os.replace

    def fail_recovery(source, target):
        if source.name.endswith(".recovery"):
            raise OSError("injected recovery index failure")
        return original(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(run_recovery.os, "replace", fail_recovery)
        with pytest.raises(OSError, match="injected"):
            reconcile_runs(project)

    assert _catalog_ids(project) == set()
    assert _index_ids(project) == []
    assert reconcile_runs(project)["recovered"] == [run_id]
    assert verify_project(project)["completed_runs"] == 1


def test_recovery_rejects_missing_indexed_run_without_deleting_reference(tmp_path):
    project, sha = _prepare(tmp_path)
    run_id = pipeline_run.execute_pipeline_run(project, sha)["run_id"]
    (project / "runs" / run_id / "manifest.json").unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        reconcile_runs(project)
    assert _catalog_ids(project) == {run_id}
    assert _index_ids(project) == [run_id]


def test_reconcile_fails_closed_on_corrupt_published_run(tmp_path):
    project, sha = _prepare(tmp_path)
    run_id = pipeline_run.execute_pipeline_run(project, sha)["run_id"]
    (project / "runs" / run_id / "outputs" / "observations.parquet").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Checksum|modified RUN artifact"):
        reconcile_runs(project)
    assert _catalog_ids(project) == {run_id}


def test_reconcile_preserves_failed_staging(tmp_path):
    project, _ = _prepare(tmp_path)
    pending = project / "runs" / ".pending-example"
    pending.mkdir()
    (pending / "FAILED").write_text("diagnostics", encoding="utf-8")
    result = reconcile_runs(project)
    assert result["pending"] == [".pending-example"]
    assert (pending / "FAILED").read_text(encoding="utf-8") == "diagnostics"
