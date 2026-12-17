"""Single-process transactional test repository with one atomic root publication.

Private repository methods are capabilities for trusted core services, not API
endpoints. Arbitrary Python execution in this process is outside the threat model.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from threading import RLock
from uuid import uuid4

from app.domain.context import ClaimHistory, ClaimScope, DependencyVersion
from app.domain.receipts import Receipt, ReceiptHeader
from app.domain.types import (
    AuthorizationStatus,
    CalculationStatus,
    DecisionReadiness,
    DecisionStatus,
    FactField,
    SafetyError,
    StaleArtifact,
    UntrustedArtifact,
    VerificationStatus,
)
from app.domain.values import fingerprint
from app.policy.models import PolicyCorpus
from app.state.models import Checkpoint, ClaimState, InvalidationSet


@dataclass(frozen=True)
class Database:
    claims: dict[str, ClaimState]
    receipts: dict[str, Receipt]
    authorization_status: dict[str, AuthorizationStatus]
    histories: dict[tuple[str, int], ClaimHistory]
    reservations: dict[str, tuple[str, int, Decimal]]
    ledger_versions: dict[tuple[str, int], int]
    corpus: PolicyCorpus
    checkpoints: dict[str, Checkpoint]
    decision_statuses: dict[str, DecisionStatus] = field(default_factory=dict)
    resources: dict[str, str] = field(default_factory=dict)


class Repository:
    def __init__(
        self,
        corpus: PolicyCorpus,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        ids: Callable[[], str] = lambda: uuid4().hex,
    ) -> None:
        self.lock: AbstractContextManager[object] = RLock()
        self._clock = clock
        self._ids = ids
        self._db = Database({}, {}, {}, {}, {}, {}, corpus, {})

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Group trusted service mutations with rollback in both repository adapters."""
        with self.lock:
            original = self._db
            try:
                yield
            except BaseException:
                self._db = original
                raise

    def _publish(self, database: Database) -> None:
        statuses = dict(database.decision_statuses)
        for key, old in self._db.claims.items():
            new = database.claims.get(key)
            if old.decision is not None and (new is None or new.decision is not old.decision):
                statuses[old.decision.header.receipt_id] = DecisionStatus.SUPERSEDED
        for state in database.claims.values():
            if state.decision is not None:
                statuses[state.decision.header.receipt_id] = DecisionStatus.CURRENT
        self._db = replace(database, decision_statuses=statuses)

    def _claim(self, scope: ClaimScope) -> ClaimState:
        state = self._db.claims.get(scope.claim_id)
        if state is None or state.scope != scope:
            raise SafetyError("Claim scope is not authorized")
        return state

    def create(self, scope: ClaimScope) -> ClaimState:
        with self.lock:
            if scope.claim_id in self._db.claims:
                return self._claim(scope)
            state = ClaimState(scope)
            self._publish(replace(self._db, claims={**self._db.claims, scope.claim_id: state}))
            return state

    def read(self, scope: ClaimScope) -> ClaimState:
        with self.lock:
            state = self._claim(scope)
            self.check_loaded(state)
            return state

    def check_loaded(self, state: ClaimState) -> None:
        """Revalidate a loaded snapshot, including missed external notifications."""
        if state.decision is not None:
            record = state.decision
            if self._db.receipts.get(record.header.receipt_id) is not record:
                raise UntrustedArtifact("Decision is not a stored audit record")
            current = {d.key: d.version for d in self.dependencies(state)}
            if (
                record.header.scope != state.scope
                or record.header.based_on_revision != state.evidence_revision
                or any(
                    d.key != "ledger" and current.get(d.key) != d.version
                    for d in record.header.dependencies
                )
            ):
                raise StaleArtifact("Committed decision dependencies changed")
            # Later reservations cannot retroactively invalidate a committed allocation.
            return
        for receipt in (
            state.policy,
            state.document_verification,
            state.verification,
            state.calculation,
            state.authorization,
        ):
            if receipt is not None:
                self.check(receipt, state)

    def with_reservation(
        self, database: Database, scope: ClaimScope, year: int, amount: Decimal
    ) -> Database:
        """Pure atomic publication plan for allocation and affected pending claims."""
        if scope.claim_id in database.reservations:
            raise SafetyError("Existing reservation requires explicit reconciliation")
        key = (scope.member_id, year)
        claims = dict(database.claims)
        statuses = dict(database.authorization_status)
        for claim_id, state in claims.items():
            service = next(
                (f.value for f in state.facts if f.field == FactField.SERVICE_DATE), None
            )
            if (
                claim_id != scope.claim_id
                and state.scope.member_id == scope.member_id
                and isinstance(service, date)
                and service.year == year
                and state.decision is None
            ):
                claims[claim_id] = self._invalidated(state, state, ("ledger",))
                if state.authorization is not None:
                    statuses[state.authorization.header.receipt_id] = AuthorizationStatus.REVOKED
        return replace(
            database,
            claims=claims,
            authorization_status=statuses,
            reservations={**database.reservations, scope.claim_id: (scope.member_id, year, amount)},
            ledger_versions={
                **database.ledger_versions,
                key: database.ledger_versions.get(key, 0) + 1,
            },
        )

    def dependencies(self, state: ClaimState) -> tuple[DependencyVersion, ...]:
        values: dict[str, str] = {
            "member": fingerprint(state.member),
            "primary": fingerprint(state.primary_id),
            "corpus": fingerprint(self._db.corpus),
            "challenge": fingerprint(state.challenged_fields),
            "core": "claimflow-core-v1",
        }
        values.update({f"document:{d.document_id}": fingerprint(d) for d in state.documents})
        values.update({f"fact:{f.field}": fingerprint(f) for f in state.facts})
        service = next((f.value for f in state.facts if f.field == FactField.SERVICE_DATE), None)
        if isinstance(service, date):
            key = (state.scope.member_id, service.year)
            values["history"] = fingerprint(self._db.histories.get(key))
            values["ledger"] = str(self._db.ledger_versions.get(key, 0))
        return tuple(DependencyVersion(k, values[k]) for k in sorted(values))

    def _header(
        self,
        state: ClaimState,
        issuer: str,
        dependencies: tuple[DependencyVersion, ...] | None = None,
    ) -> ReceiptHeader:
        deps = self.dependencies(state) if dependencies is None else dependencies
        receipt_id = self._ids()
        if receipt_id in self._db.receipts:
            raise SafetyError("Receipt ID collision")
        return ReceiptHeader(
            receipt_id,
            issuer,
            state.scope,
            state.evidence_revision,
            deps,
            fingerprint((state.scope, state.evidence_revision, deps)),
            self._clock(),
        )

    def check(self, receipt: Receipt, state: ClaimState, *, exact_revision: bool = True) -> None:
        if self._db.receipts.get(receipt.header.receipt_id) is not receipt:
            raise UntrustedArtifact("Receipt was not issued by this repository")
        header = receipt.header
        if header.scope != state.scope:
            raise UntrustedArtifact("Receipt belongs to another scope")
        if exact_revision and header.based_on_revision != state.evidence_revision:
            raise StaleArtifact("Evidence revision changed")
        current = {v.key: v.version for v in self.dependencies(state)}
        if any(current.get(d.key) != d.version for d in header.dependencies):
            raise StaleArtifact("Dependency version changed")
        if header.fingerprint != fingerprint(
            (header.scope, header.based_on_revision, header.dependencies)
        ):
            raise UntrustedArtifact("Receipt fingerprint mismatch")

    def _save(self, state: ClaimState, *receipts: Receipt) -> None:
        records = dict(self._db.receipts)
        for receipt in receipts:
            if receipt.header.receipt_id in records:
                raise SafetyError("Receipt cannot be overwritten")
            records[receipt.header.receipt_id] = receipt
        self._publish(
            replace(
                self._db, claims={**self._db.claims, state.scope.claim_id: state}, receipts=records
            )
        )

    def _invalidated(
        self, previous: ClaimState, proposed: ClaimState, changed: tuple[str, ...]
    ) -> ClaimState:
        """Pure plan: preserve facts whose source dependencies did not change."""
        old_facts = tuple(
            f
            for f in proposed.facts
            if any(d.key in changed for d in f.dependencies)
            or f"fact:{f.field}" in changed
            and f in previous.facts
        )
        kept = tuple(f for f in proposed.facts if f not in old_facts)
        artifacts = (
            previous.policy,
            previous.document_verification,
            previous.verification,
            previous.calculation,
            previous.authorization,
        )
        report = InvalidationSet(
            previous.evidence_revision,
            previous.evidence_revision + 1,
            changed,
            tuple(r.header.receipt_id for r in artifacts if r is not None),
            tuple(f.fact_id for f in old_facts),
            previous.decision.header.receipt_id if previous.decision else None,
        )
        return replace(
            proposed,
            evidence_revision=report.next_revision,
            workflow_version=previous.workflow_version + 1,
            facts=kept,
            policy=None,
            document_verification=None,
            verification=None,
            calculation=None,
            authorization=None,
            decision=None,
            readiness=DecisionReadiness.BLOCKED,
            verification_status=VerificationStatus.STALE
            if previous.verification
            else VerificationStatus.NOT_CHECKED,
            calculation_status=CalculationStatus.STALE
            if previous.calculation
            else CalculationStatus.NOT_CHECKED,
            last_invalidation=report,
        )

    def _material(
        self,
        previous: ClaimState,
        proposed: ClaimState,
        changed: tuple[str, ...],
        *,
        receipts: tuple[Receipt, ...] = (),
    ) -> ClaimState:
        state = self._invalidated(previous, proposed, changed)
        statuses = dict(self._db.authorization_status)
        if previous.authorization:
            key = previous.authorization.header.receipt_id
            if statuses.get(key) == AuthorizationStatus.ISSUED:
                statuses[key] = AuthorizationStatus.REVOKED
        records = {**self._db.receipts}
        for receipt in receipts:
            if receipt.header.receipt_id in records:
                raise SafetyError("Receipt ID collision")
            records[receipt.header.receipt_id] = receipt
        self._publish(
            replace(
                self._db,
                claims={**self._db.claims, state.scope.claim_id: state},
                receipts=records,
                authorization_status=statuses,
            )
        )
        return state

    @staticmethod
    def expect(state: ClaimState, expected_revision: int) -> None:
        if type(expected_revision) is not int or expected_revision != state.evidence_revision:
            raise StaleArtifact("Expected evidence revision does not match")

    def update_corpus(self, corpus: PolicyCorpus) -> None:
        with self.lock:
            if corpus == self._db.corpus:
                return
            claims = {
                key: self._invalidated(value, value, ("corpus",))
                for key, value in self._db.claims.items()
            }
            statuses: dict[str, AuthorizationStatus] = {
                key: AuthorizationStatus.REVOKED if value == AuthorizationStatus.ISSUED else value
                for key, value in self._db.authorization_status.items()
            }
            self._publish(
                replace(self._db, corpus=corpus, claims=claims, authorization_status=statuses)
            )

    def update_history(self, history: ClaimHistory) -> None:
        with self.lock:
            key = (history.member_id, history.year)
            if self._db.histories.get(key) == history:
                return
            claims = dict(self._db.claims)
            statuses = dict(self._db.authorization_status)
            for claim_id, state in claims.items():
                if state.scope.member_id == history.member_id:
                    claims[claim_id] = self._invalidated(state, state, ("history", "ledger"))
                    if (
                        state.authorization
                        and statuses.get(state.authorization.header.receipt_id)
                        == AuthorizationStatus.ISSUED
                    ):
                        statuses[state.authorization.header.receipt_id] = (
                            AuthorizationStatus.REVOKED
                        )
            self._publish(
                replace(
                    self._db,
                    histories={**self._db.histories, key: history},
                    claims=claims,
                    authorization_status=statuses,
                )
            )

    def usage(self, state: ClaimState, year: int) -> tuple[Decimal | None, str | None]:
        history = self._db.histories.get((state.scope.member_id, year))
        if history is None or not history.complete:
            return None, None
        settled = {e.claim_id: e.reimbursed for e in history.entries if e.status == "SETTLED"}
        if state.scope.claim_id in settled:
            raise SafetyError("A settled claim cannot be silently readjudicated")
        amounts = {
            key: amount
            for key, (member, period, amount) in self._db.reservations.items()
            if member == state.scope.member_id and period == year and key != state.scope.claim_id
        }
        amounts.update(settled)
        with localcontext() as context:
            context.prec = 40
            return sum(amounts.values(), Decimal(0)), history.version

    def checkpoint(self, scope: ClaimScope) -> Checkpoint:
        with self.lock:
            state = self._claim(scope)
            point = Checkpoint(
                self._ids(), scope, state.evidence_revision, fingerprint(self.dependencies(state))
            )
            self._publish(
                replace(self._db, checkpoints={**self._db.checkpoints, point.checkpoint_id: point})
            )
            return point

    def resume(self, scope: ClaimScope, point: Checkpoint) -> ClaimState:
        with self.lock:
            state = self._claim(scope)
            if self._db.checkpoints.get(point.checkpoint_id) is not point or point.scope != scope:
                raise UntrustedArtifact("Untrusted checkpoint")
            if (
                point.evidence_revision != state.evidence_revision
                or point.fingerprint != fingerprint(self.dependencies(state))
            ):
                raise StaleArtifact("Checkpoint no longer matches dependency heads")
            return state
