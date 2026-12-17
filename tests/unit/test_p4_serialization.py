"""Corruption and transaction failures must never make partial state authoritative."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from dataclasses import replace

import pytest

from app.domain.failures import CorruptRecord, PersistenceUnavailable, TransactionConflict
from app.domain.types import StaleArtifact
from app.runtime.core import ClaimCore
from app.state.durable import DurableRepository
from app.state.serialization import dumps, loads
from app.state.sqlite_backend import SQLiteBackend
from tests.conftest import ROOT, prepare, ready


@pytest.mark.parametrize(
    "mutation", ["schema", "unknown-tag", "typed-field", "duplicate-key", "missing-proof"]
)
def test_reject_invalid_snapshot_structure(core, scope, mutation):
    prepare(core, scope)
    payload = dumps(core.repository._db)
    assert dumps(loads(payload)) == payload
    envelope = json.loads(payload)
    fields = envelope["data"]["fields"]
    if mutation == "schema":
        envelope["schema"] = "domain-snapshot/v999"
    elif mutation == "unknown-tag":
        fields["corpus"]["record"] = "unreviewed.class"
    elif mutation == "typed-field":
        fields["claims"]["map"][0][1]["fields"]["evidence_revision"] = "42"
    elif mutation == "duplicate-key":
        payload = '{"schema":"domain-snapshot/v1",' + payload[1:]
    else:
        fields["receipts"]["map"].clear()
    if mutation != "duplicate-key":
        payload = json.dumps(envelope)
    with pytest.raises(CorruptRecord):
        loads(payload)


def test_storage_digest_and_startup_corpus_are_verified(tmp_path, corpus):
    path = tmp_path / "state.sqlite"
    DurableRepository.sqlite(path, corpus).close()
    with pytest.raises(StaleArtifact, match="trusted startup corpus"):
        DurableRepository.sqlite(path, replace(corpus, version="different-corpus"))
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE domain_root SET payload='{}'")
    with pytest.raises(CorruptRecord):
        DurableRepository.sqlite(path, corpus)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("UPDATE domain_root SET digest=?", (hashlib.sha256(b"{}").hexdigest(),))
    with pytest.raises(CorruptRecord):
        DurableRepository.sqlite(path, corpus)


def test_failed_commit_rolls_back_decision_reservation_and_permit(tmp_path, corpus, scope):
    class FailCommit(SQLiteBackend):
        armed = False

        def commit(self):
            if self.armed:
                raise PersistenceUnavailable()
            super().commit()

    path = tmp_path / "state.sqlite"
    backend = FailCommit(path)
    repository = DurableRepository(corpus, backend)
    core = ClaimCore(repository)
    try:
        prepare(core, scope)
        ready(core, scope)
        permit = core.gate.authorize(scope)
        backend.armed = True
        with pytest.raises(PersistenceUnavailable):
            core.writer.write(scope, permit)
    finally:
        repository.close()
    reopened = DurableRepository.sqlite(path, corpus)
    try:
        assert reopened.read(scope).decision is None
        assert not reopened._db.reservations
        stored = reopened.authorization(scope, permit.header.receipt_id)
        assert ClaimCore(reopened).writer.write(scope, stored).amount == permit.amount
    finally:
        reopened.close()


def test_lock_timeout_recovers_after_competing_transaction(tmp_path, corpus, scope):
    path = tmp_path / "state.sqlite"
    first = DurableRepository.sqlite(path, corpus)
    second = DurableRepository.sqlite(path, corpus, timeout=0)
    try:
        with first.lock:
            first.create(scope)
            with pytest.raises(TransactionConflict):
                second.read(scope)
        assert second.read(scope) == first.read(scope)
    finally:
        first.close()
        second.close()


def test_abrupt_exit_during_sqlite_commit_recovers_last_complete_snapshot(tmp_path, corpus, scope):
    path = tmp_path / "state.sqlite"
    repository = DurableRepository.sqlite(path, corpus)
    committed = repository.create(scope)
    repository.close()
    child = """
import os
import sys
from pathlib import Path
from app.domain.context import ClaimScope
from app.policy.fixtures import load_corpus
from app.runtime.core import ClaimCore
from app.state.durable import DurableRepository
from app.state.sqlite_backend import SQLiteBackend

class ExitBeforeCommit(SQLiteBackend):
    armed = False
    def commit(self):
        if self.armed:
            os._exit(47)
        super().commit()

backend = ExitBeforeCommit(Path(sys.argv[1]))
repository = DurableRepository(load_corpus(Path("policies/normalized.json")), backend)
backend.armed = True
ClaimCore(repository).record_turn(ClaimScope(*sys.argv[2:]))
"""
    outcome = subprocess.run(
        [
            sys.executable,
            "-c",
            child,
            str(path),
            scope.principal_id,
            scope.session_id,
            scope.claim_id,
            scope.member_id,
        ],
        cwd=ROOT,
        timeout=15,
        check=False,
    )
    assert outcome.returncode == 47
    reopened = DurableRepository.sqlite(path, corpus)
    try:
        assert reopened.read(scope) == committed
        assert ClaimCore(reopened).record_turn(scope).conversation_turns == 1
    finally:
        reopened.close()
