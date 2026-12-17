"""Synthetic integration request/response schemas; neither conveys claim authority."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.documents.contracts import InputModel
from app.domain.values import decimal_value

ReviewReason = Literal[
    "IDENTITY_UNRESOLVED",
    "DOCUMENT_INVALID",
    "POLICY_GAP",
    "HUMAN_REVIEW",
    "DUPLICATE_RECEIPT",
]


class MemberRequest(InputModel):
    member_id: str = Field(pattern=r"^CF-MEMBER-[A-Z]+$", max_length=80)
    as_of_date: date


class HistoryRequest(InputModel):
    member_id: str = Field(pattern=r"^CF-MEMBER-[A-Z]+$", max_length=80)
    benefit_year: int = Field(ge=2000, le=2200)
    cursor: str | None = Field(default=None, max_length=120)
    page_size: int = Field(default=2, ge=1, le=100)


class ReviewRequest(InputModel):
    principal_id: str = Field(min_length=1, max_length=80)
    session_id: str = Field(min_length=1, max_length=80)
    claim_id: str = Field(min_length=1, max_length=80)
    member_id: str = Field(pattern=r"^CF-MEMBER-[A-Z]+$")
    revision: int = Field(ge=0)
    reason_codes: tuple[ReviewReason, ...] = Field(min_length=1, max_length=1)
    evidence_refs: tuple[str, ...] = Field(default=(), max_length=100)
    idempotency_key: str = Field(min_length=1, max_length=160)


class MemberRecord(InputModel):
    member_id: str = Field(pattern=r"^CF-MEMBER-[A-Z]+$")
    display_name: str | None = Field(default=None, max_length=120)
    plan: Literal["Sprout", "Canopy"] | None = None
    active_from: date | None = None
    active_to: date | None = None

    @model_validator(mode="after")
    def period(self) -> "MemberRecord":
        if self.active_from and self.active_to and self.active_to <= self.active_from:
            raise ValueError("Impossible membership interval")
        return self


class ExternalClaim(InputModel):
    claim_id: str = Field(min_length=1, max_length=100)
    service_date: date
    benefit_code: Literal["CF-LEARN", "CF-TOOL", "CF-ADAPT"]
    reimbursed: str
    status: Literal["SETTLED", "APPROVED", "DENIED", "IN_REVIEW", "REVERSED"]

    @field_validator("reimbursed")
    @classmethod
    def money(cls, value: str) -> str:
        decimal_value(value, money=True)
        return value


class Provenance(InputModel):
    source: Literal["velmora-synthetic/v1"] = "velmora-synthetic/v1"
    source_revision: str = Field(min_length=1)
    observed_at: datetime
    request_fingerprint: str


class MemberResponse(InputModel):
    status: Literal["FOUND", "NOT_FOUND", "INACTIVE", "PARTIAL"]
    record: MemberRecord | None
    provenance: Provenance


class HistoryResponse(InputModel):
    member_id: str
    benefit_year: int
    currency: Literal["XCU"]
    entries: tuple[ExternalClaim, ...]
    complete: bool
    next_cursor: str | None
    provenance: Provenance


class ReviewResponse(InputModel):
    protocol: str = Field(pattern=r"^CF-REVIEW-[a-f0-9]{24}$")
    status: Literal["OPEN"]
    correlation_key: str
    request: ReviewRequest
    created_at: datetime
    provenance: Provenance


class ValidatedIntegrationEvidence(InputModel):
    evidence_id: str
    operation: Literal["get_member", "get_claim_history", "open_review_case"]
    request_json: str
    payload_json: str
    source_revision: str
    issuer: Literal["integration-validator/v1"] = "integration-validator/v1"
    principal_id: str
    session_id: str


class SyntheticDataset(InputModel):
    schema_version: Literal["synthetic-integrations/v1"]
    synthetic: Literal[True]
    origin: Literal["independently-authored-public-p1-p4"]
    publication_intent: Literal["public-synthetic-review"]
    members: tuple[MemberRecord, ...]
    histories: tuple["HistoryFixture", ...]


class HistoryFixture(InputModel):
    member_id: str
    benefit_year: int
    complete: bool = True
    available: bool = True
    entries: tuple[ExternalClaim, ...] = ()
