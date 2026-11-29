"""SQLite connections that close when their ``with`` block ends.

``sqlite3.Connection.__exit__`` only commits or rolls back; it never closes
the connection. Code written as ``with sqlite3.connect(...) as db:`` therefore
leaks one file descriptor per call until garbage collection runs, which can
exhaust the process's open-file limit (``OSError: [Errno 24]``).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class ClosingConnection(sqlite3.Connection):
    """Commit/rollback like ``sqlite3.Connection``, then close."""

    def __exit__(self, exc_type, exc_value, traceback):  # type: ignore[override]
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect(database: Any, **kwargs: Any) -> sqlite3.Connection:
    """Open a catalogue connection that is closed on leaving its ``with`` block.

    SQLite pragmas apply per connection, so every connection enforces foreign
    keys and waits for durable writes (``synchronous=FULL``).
    """
    kwargs.setdefault("factory", ClosingConnection)
    connection = sqlite3.connect(database, **kwargs)
    try:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
    except BaseException:
        connection.close()
        raise
    return connection


def connect_read_only(path: Path) -> sqlite3.Connection:
    """Open an existing catalogue for reading only.

    The path goes to SQLite as a file name, never inside a ``file:`` URI: in a
    URI ``?``, ``#`` and ``%`` are syntax, so a folder named ``survey #2`` or a
    Windows path with the ``\\\\?\\`` prefix would open a different, new and empty
    database. ``query_only`` refuses every write on this connection.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Catalogue missing: {path}")
    connection = connect(path)
    try:
        connection.execute("PRAGMA query_only=ON")
    except BaseException:
        connection.close()
        raise
    return connection
