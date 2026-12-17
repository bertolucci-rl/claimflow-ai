"""Immutable context records. Construction alone does not confer authority."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.types import FactField, FactStatus, IdentityStatus, SafetyError
from app.domain.values import decimal_value


@dataclass(frozen=True, slots=True)
class ClaimScope:
    principal_id: str
    session_id: str
    claim_id: str
    member_id: str

    def __post_init__(self) -> None:
        if not all((self.principal_id, self.session_id, self.claim_id, self.member_id)):
            raise SafetyError("Scope identifiers must be nonempty")


@dataclass(frozen=True, slots=True)
class DependencyVersion:
    key: str
    version: str


@dataclass(frozen=True, slots=True)
class MemberContext:
    member_id: str
    name: str
    plan: str
    active_from: date
    active_to: date | None
    version: str


@dataclass(frozen=True, slots=True)
class EvidenceField:
    field: FactField
    text: str
    page: int = 1


@dataclass(frozen=True, slots=True)
class DocumentEvidence:
    document_id: str
    version: str
    member_id: str
    member_name: str
    receipt_id: str
    service_event_id: str
    provider_id: str
    issue_date: date
    kind: str
    currency: str
    fields: tuple[EvidenceField, ...]
    support_target: str | None = None


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    claim_id: str
    service_date: date
    reimbursed: Decimal
    status: str = "SETTLED"

    def __post_init__(self) -> None:
        decimal_value(self.reimbursed, money=True)
        if self.status not in {"SETTLED", "REVERSED"}:
            raise SafetyError("Unsupported history status")


@dataclass(frozen=True, slots=True)
class ClaimHistory:
    member_id: str
    year: int
    version: str
    entries: tuple[HistoryEntry, ...]
    complete: bool
    currency: str = "XCU"

    def __post_init__(self) -> None:
        if len({e.claim_id for e in self.entries}) != len(self.entries):
            raise SafetyError("Duplicate history claim")
        if self.currency != "XCU" or any(e.service_date.year != self.year for e in self.entries):
            raise SafetyError("History scope/currency mismatch")


@dataclass(frozen=True, slots=True)
class CandidateFact:
    candidate_id: str
    field: FactField
    raw_value: str
    document_id: str
    document_version: str
    page: int
    extraction_method: str
    submitted_revision: int
    status: FactStatus = FactStatus.CANDIDATE


@dataclass(frozen=True, slots=True)
class VerifiedFact:
    fact_id: str
    field: FactField
    value: str | Decimal | date
    validation_receipt_id: str
    document_id: str
    based_on_revision: int
    dependencies: tuple[DependencyVersion, ...]
    status: FactStatus = FactStatus.VERIFIED


def canonical_name(name: str) -> str:
    return " ".join(name.casefold().split())


def match_identity(member: MemberContext | None, document: DocumentEvidence) -> IdentityStatus:
    if member is None:
        return IdentityStatus.UNKNOWN
    if not document.member_id or not document.member_name:
        return IdentityStatus.INCONCLUSIVE

    if member.member_id != document.member_id or canonical_name(member.name) != canonical_name(
        document.member_name
    ):
        return IdentityStatus.MISMATCH
    return IdentityStatus.MATCH
