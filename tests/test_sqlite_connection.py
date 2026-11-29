"""Every catalogue connection enforces the same SQLite pragmas."""

import sqlite3

import pytest

from fairmorph_engine.core.sqlite_connection import connect, connect_read_only

FULL = 2


def _pragmas(db: sqlite3.Connection) -> tuple[int, int]:
    return (
        db.execute("PRAGMA foreign_keys").fetchone()[0],
        db.execute("PRAGMA synchronous").fetchone()[0],
    )


def test_read_write_connection_sets_pragmas(tmp_path):
    with connect(tmp_path / "catalog.sqlite") as db:
        assert _pragmas(db) == (1, FULL)


def test_read_only_connection_sets_pragmas(tmp_path):
    path = tmp_path / "catalog.sqlite"
    with connect(path) as db:
        db.execute("CREATE TABLE t (x INTEGER)")
    with connect_read_only(path) as db:
        assert _pragmas(db) == (1, FULL)


def test_read_only_connection_refuses_writes(tmp_path):
    path = tmp_path / "catalog.sqlite"
    with connect(path) as db:
        db.execute("CREATE TABLE t (x INTEGER)")
    with pytest.raises(sqlite3.OperationalError), connect_read_only(path) as db:
        db.execute("INSERT INTO t VALUES (1)")


def test_read_only_connection_never_creates_a_catalogue(tmp_path):
    with pytest.raises(FileNotFoundError):
        connect_read_only(tmp_path / "catalog.sqlite")
    assert list(tmp_path.iterdir()) == []


def test_foreign_keys_are_enforced(tmp_path):
    with connect(tmp_path / "catalog.sqlite") as db:
        db.executescript(
            "CREATE TABLE parent (id TEXT PRIMARY KEY);"
            "CREATE TABLE child (parent_id TEXT NOT NULL REFERENCES parent(id));"
        )
    with pytest.raises(sqlite3.IntegrityError), connect(tmp_path / "catalog.sqlite") as db:
        db.execute("INSERT INTO child VALUES ('missing')")
