"""SQLite snapshot backend with explicit transaction/CAS and bounded lock waiting."""

import hashlib
import sqlite3
from pathlib import Path
from typing import Protocol

from app.domain.failures import CorruptRecord, PersistenceUnavailable, TransactionConflict


class SnapshotBackend(Protocol):
    def begin(self) -> None: ...
    def load(self) -> tuple[int, str] | None: ...
    def save(self, payload: str, expected_version: int) -> int: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class SQLiteBackend:
    def __init__(self, path: Path, timeout: float = 5.0) -> None:
        try:
            connection = sqlite3.connect(
                path, timeout=timeout, isolation_level=None, check_same_thread=False
            )
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS domain_root (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL)"
            )
        except sqlite3.Error as error:
            connection.close()
            raise PersistenceUnavailable() from error
        self.connection = connection

    def begin(self) -> None:
        try:
            self.connection.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if "locked" in str(error) or "busy" in str(error):
                raise TransactionConflict() from error
            raise PersistenceUnavailable() from error
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error

    def load(self) -> tuple[int, str] | None:
        try:
            row = self.connection.execute(
                "SELECT version,payload,digest FROM domain_root WHERE id=1"
            ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error
        if row is None:
            return None
        version, payload, digest = row
        if (
            type(version) is not int
            or version < 1
            or not isinstance(payload, str)
            or hashlib.sha256(payload.encode()).hexdigest() != digest
        ):
            raise CorruptRecord()
        return version, payload

    def save(self, payload: str, expected_version: int) -> int:
        digest = hashlib.sha256(payload.encode()).hexdigest()
        try:
            if expected_version == 0:
                self.connection.execute(
                    "INSERT INTO domain_root VALUES(1,1,?,?)", (payload, digest)
                )
            else:
                cursor = self.connection.execute(
                    "UPDATE domain_root SET version=version+1,payload=?,digest=? WHERE id=1 AND version=?",
                    (payload, digest, expected_version),
                )
                if cursor.rowcount != 1:
                    raise TransactionConflict()
        except sqlite3.IntegrityError as error:
            raise TransactionConflict() from error
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error
        return expected_version + 1

    def commit(self) -> None:
        try:
            self.connection.execute("COMMIT")
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error

    def rollback(self) -> None:
        self.connection.rollback()

    def close(self) -> None:
        self.connection.close()
