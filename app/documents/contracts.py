"""Strict wire schemas for normalized synthetic evidence, not OCR authenticity."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.domain.context import DocumentEvidence, EvidenceField, MemberContext
from app.domain.types import FactField


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class CandidateInput(InputModel):
    candidate_id: str = Field(min_length=1)
    field: FactField
    raw_value: str = Field(min_length=1, max_length=256)
    document_id: str = Field(min_length=1)
    document_version: str = Field(min_length=1)
    page: int = Field(ge=1)
    extraction_method: str = "synthetic_fixture"


class FieldInput(InputModel):
    field: FactField
    text: str = Field(min_length=1, max_length=256)
    page: int = Field(ge=1, default=1)


class DocumentInput(InputModel):
    document_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    member_id: str
    member_name: str
    receipt_id: str = Field(min_length=1)
    service_event_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    issue_date: date
    kind: str = Field(min_length=1)
    currency: str = "XCU"
    fields: tuple[FieldInput, ...] = ()

    def to_evidence(self) -> DocumentEvidence:
        return DocumentEvidence(
            self.document_id,
            self.version,
            self.member_id,
            self.member_name,
            self.receipt_id,
            self.service_event_id,
            self.provider_id,
            self.issue_date,
            self.kind,
            self.currency,
            tuple(EvidenceField(f.field, f.text, f.page) for f in self.fields),
        )


class MemberInput(InputModel):
    member_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    plan: str = Field(min_length=1)
    active_from: date
    active_to: date | None = None
    version: str = Field(min_length=1)

    def to_context(self) -> MemberContext:
        return MemberContext(
            self.member_id, self.name, self.plan, self.active_from, self.active_to, self.version
        )
