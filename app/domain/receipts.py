"""Immutable audit artifacts. Only trusted registration makes them authoritative."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.calculation.engine import CalculationTrace
from app.domain.context import ClaimScope, DependencyVersion
from app.domain.types import (
    CalculationStatus,
    DecisionOutcome,
    EligibilityVerdict,
    FactField,
    IdentityStatus,
    ReasonCode,
    VerificationStatus,
)
from app.policy.models import PolicyResolution


@dataclass(frozen=True, slots=True)
class ReceiptHeader:
    receipt_id: str
    issuer: str
    scope: ClaimScope
    based_on_revision: int
    dependencies: tuple[DependencyVersion, ...]
    fingerprint: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class FactValidationReceipt:
    header: ReceiptHeader
    candidate_id: str
    field: FactField
    resulting_value: str | Decimal | date
    evidence_document: str
    evidence_page: int
    method: str = "exact_source_and_domain_checks/v1"


@dataclass(frozen=True, slots=True)
class DocumentVerificationReceipt:
    header: ReceiptHeader
    identity: IdentityStatus
    status: VerificationStatus
    primary_id: str | None
    support_ids: tuple[str, ...]
    policy_receipt_id: str
    reasons: tuple[ReasonCode, ...]


@dataclass(frozen=True, slots=True)
class PolicyResolutionReceipt:
    header: ReceiptHeader
    resolution: PolicyResolution


@dataclass(frozen=True, slots=True)
class VerificationReceipt:
    header: ReceiptHeader
    status: VerificationStatus
    verdict: EligibilityVerdict | None
    reasons: tuple[ReasonCode, ...]
    policy_receipt_id: str
    document_receipt_id: str
    fact_receipt_ids: tuple[str, ...]
    used_allowance: Decimal | None
    history_version: str | None


@dataclass(frozen=True, slots=True)
class CalculationReceipt:
    header: ReceiptHeader
    status: CalculationStatus
    verification_receipt_id: str
    policy_receipt_id: str
    trace: CalculationTrace | None
    reasons: tuple[ReasonCode, ...]


@dataclass(frozen=True, slots=True)
class DecisionAuthorization:
    header: ReceiptHeader
    document_receipt_id: str
    policy_receipt_id: str
    verification_receipt_id: str
    calculation_receipt_id: str
    outcome: DecisionOutcome
    amount: Decimal | None
    currency: str
    issued_workflow_version: int
    outcome_fingerprint: str


@dataclass(frozen=True, slots=True)
class FinalDecision:
    header: ReceiptHeader
    authorization_id: str
    outcome: DecisionOutcome
    amount: Decimal | None
    currency: str
    provenance_receipts: tuple[str, ...]


Receipt = (
    FactValidationReceipt
    | DocumentVerificationReceipt
    | PolicyResolutionReceipt
    | VerificationReceipt
    | CalculationReceipt
    | DecisionAuthorization
    | FinalDecision
)
