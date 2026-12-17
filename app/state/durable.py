"""Durable adapter preserving P2 service locks and receipt identity checks."""

from contextlib import AbstractContextManager
from pathlib import Path
from threading import RLock
from types import TracebackType

from app.domain.context import ClaimScope
from app.domain.failures import CorruptRecord
from app.domain.receipts import DecisionAuthorization
from app.domain.types import SafetyError, StaleArtifact
from app.policy.models import PolicyCorpus
from app.state.models import ClaimState
from app.state.repository import Database, Repository
from app.state.serialization import dumps, loads
from app.state.sqlite_backend import SnapshotBackend, SQLiteBackend


class _Transaction(AbstractContextManager[object]):
    def __init__(self, repository: "DurableRepository", backend: SnapshotBackend) -> None:
        self.repo, self.backend = repository, backend
        self.mutex = RLock()
        self.depth = 0
        self.original: Database | None = None
        self.failed = False

    def __enter__(self) -> object:
        self.mutex.acquire()
        began = False
        try:
            if self.depth == 0:
                self.backend.begin()
                began = True
                stored = self.backend.load()
                if stored is None and self.repo.storage_version:
                    raise CorruptRecord()
                if stored is not None and stored[0] != self.repo.storage_version:
                    if stored[0] < self.repo.storage_version:
                        raise CorruptRecord()
                    original = self.repo._db
                    self.repo._db = loads(stored[1], previous=original)
                    try:
                        for state in self.repo._db.claims.values():
                            self.repo.check_loaded(state)
                    except BaseException:
                        self.repo._db = original
                        raise
                    self.repo.storage_version = stored[0]
                self.original = self.repo._db
                self.failed = False
            self.depth += 1
            return self
        except BaseException:
            try:
                if began:
                    self.backend.rollback()
            finally:
                self.mutex.release()
            raise

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.failed = self.failed or exc_type is not None
        self.depth -= 1
        try:
            if self.depth == 0:
                assert self.original is not None
                if self.failed:
                    self.repo._db = self.original
                    self.backend.rollback()
                    if exc_type is None:
                        raise SafetyError("Nested transaction was aborted")
                else:
                    version = self.repo.storage_version
                    try:
                        if self.repo._db is not self.original or version == 0:
                            version = self.backend.save(dumps(self.repo._db), version)
                        self.backend.commit()
                        self.repo.storage_version = version
                    except BaseException:
                        self.repo._db = self.original
                        self.backend.rollback()
                        raise
        finally:
            self.mutex.release()


class DurableRepository(Repository):
    def __init__(self, corpus: PolicyCorpus, backend: SnapshotBackend) -> None:
        super().__init__(corpus)
        self.backend = backend
        self.storage_version = 0
        self._transaction = _Transaction(self, backend)
        self.lock = self._transaction
        with self.lock:
            if self._db.corpus != corpus:
                raise StaleArtifact(
                    "Stored corpus differs from trusted startup corpus; activate deliberately"
                )

    @classmethod
    def sqlite(cls, path: Path, corpus: PolicyCorpus, timeout: float = 5.0) -> "DurableRepository":
        backend = SQLiteBackend(path, timeout)
        try:
            return cls(corpus, backend)
        except BaseException:
            backend.close()
            raise

    def authorization(self, scope: ClaimScope, receipt_id: str) -> DecisionAuthorization:
        """Scoped lookup reconstructs a capability; caller-supplied receipt objects do not."""
        with self.lock:
            state = self._claim(scope)
            self.check_loaded(state)
            receipt = state.authorization
            if receipt is None or receipt.header.receipt_id != receipt_id:
                raise StaleArtifact("Authorization is not current for this claim")
            return receipt

    def resume_checkpoint(self, scope: ClaimScope, checkpoint_id: str) -> ClaimState:
        with self.lock:
            point = self._db.checkpoints.get(checkpoint_id)
            if point is None or point.scope != scope:
                raise StaleArtifact("Checkpoint is unavailable for this claim")
            state = self.resume(scope, point)
            self.check_loaded(state)
            return state

    def close(self) -> None:
        with self._transaction.mutex:
            self.backend.close()
