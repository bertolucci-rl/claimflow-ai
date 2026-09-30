"""Atomic authorization consumption, final record and member-year reservation."""

from dataclasses import replace

from app.decision.gate import check_chain
from app.domain.context import ClaimScope
from app.domain.receipts import DecisionAuthorization, FinalDecision
from app.domain.types import (
    AuthorizationStatus,
    DecisionReadiness,
    NotReady,
    StaleArtifact,
    UntrustedArtifact,
)
from app.domain.values import fingerprint
from app.state.repository import Repository
from app.verification.service import service_date


class DecisionWriter:
    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    def write(self, scope: ClaimScope, authorization: DecisionAuthorization) -> FinalDecision:
        if type(authorization) is not DecisionAuthorization:
            raise UntrustedArtifact("An explicit DecisionAuthorization is required")
        repo = self._repository
        with repo.lock:
            state = repo._claim(scope)
            key = authorization.header.receipt_id
            if (
                repo._db.receipts.get(key) is not authorization
                or authorization.header.scope != scope
            ):
                raise UntrustedArtifact("Unknown or foreign decision authorization")
            lifecycle = repo._db.authorization_status.get(key)
            if lifecycle == AuthorizationStatus.CONSUMED:
                if state.decision is not None and state.decision.authorization_id == key:
                    repo.check_loaded(state)
                    return state.decision
                raise StaleArtifact("Consumed authorization belongs to a superseded decision")
            if lifecycle != AuthorizationStatus.ISSUED or state.authorization is not authorization:
                raise StaleArtifact("Authorization is revoked or no longer current")
            if state.readiness != DecisionReadiness.READY:
                raise NotReady("Decision authorization is not ready")
            repo.check(authorization, state)
            check_chain(repo, state)
            if (
                authorization.header.issuer != "decision-gate/v1"
                or authorization.outcome_fingerprint
                != fingerprint(
                    (authorization.outcome, authorization.amount, authorization.currency)
                )
            ):
                raise UntrustedArtifact("Unauthorized decision outcome")
            if (
                state.calculation is None
                or state.policy is None
                or state.verification is None
                or state.document_verification is None
            ):
                raise NotReady("Receipt chain missing")
            expected = (
                state.document_verification.header.receipt_id,
                state.policy.header.receipt_id,
                state.verification.header.receipt_id,
                state.calculation.header.receipt_id,
            )
            if expected != (
                authorization.document_receipt_id,
                authorization.policy_receipt_id,
                authorization.verification_receipt_id,
                authorization.calculation_receipt_id,
            ):
                raise UntrustedArtifact("Authorization refers to another receipt chain")
            record = FinalDecision(
                repo._header(state, "decision-writer/v1"),
                key,
                authorization.outcome,
                authorization.amount,
                authorization.currency,
                expected,
            )
            next_state = replace(
                state, decision=record, workflow_version=state.workflow_version + 1
            )
            # One immutable database root is published after every check and allocation.
            database = replace(
                repo._db,
                claims={**repo._db.claims, scope.claim_id: next_state},
                receipts={**repo._db.receipts, record.header.receipt_id: record},
                authorization_status={
                    **repo._db.authorization_status,
                    key: AuthorizationStatus.CONSUMED,
                },
            )
            if authorization.amount is not None:
                database = repo.with_reservation(
                    database, scope, service_date(state).year, authorization.amount
                )
            repo._publish(database)
            return record
