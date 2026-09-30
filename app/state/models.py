"""Immutable claim snapshots and centralized invalidation reports."""

from dataclasses import dataclass

from app.domain.context import (
    CandidateFact,
    ClaimScope,
    DocumentEvidence,
    MemberContext,
    VerifiedFact,
)
from app.domain.receipts import (
    CalculationReceipt,
    DecisionAuthorization,
    DocumentVerificationReceipt,
    FinalDecision,
    PolicyResolutionReceipt,
    VerificationReceipt,
)
from app.domain.types import CalculationStatus, DecisionReadiness, VerificationStatus


@dataclass(frozen=True, slots=True)
class InvalidationSet:
    previous_revision: int
    next_revision: int
    changed_dependencies: tuple[str, ...]
    stale_receipt_ids: tuple[str, ...]
    stale_fact_ids: tuple[str, ...]
    superseded_decision_id: str | None


@dataclass(frozen=True, slots=True)
class ClaimState:
    scope: ClaimScope
    evidence_revision: int = 0
    workflow_version: int = 0
    member: MemberContext | None = None
    documents: tuple[DocumentEvidence, ...] = ()
    primary_id: str | None = None
    candidates: tuple[CandidateFact, ...] = ()
    facts: tuple[VerifiedFact, ...] = ()
    policy: PolicyResolutionReceipt | None = None
    document_verification: DocumentVerificationReceipt | None = None
    verification: VerificationReceipt | None = None
    calculation: CalculationReceipt | None = None
    authorization: DecisionAuthorization | None = None
    decision: FinalDecision | None = None
    verification_status: VerificationStatus = VerificationStatus.NOT_CHECKED
    calculation_status: CalculationStatus = CalculationStatus.NOT_CHECKED
    readiness: DecisionReadiness = DecisionReadiness.BLOCKED
    last_invalidation: InvalidationSet | None = None
    conversation_turns: int = 0
    challenged_fields: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Checkpoint:
    checkpoint_id: str
    scope: ClaimScope
    evidence_revision: int
    fingerprint: str
