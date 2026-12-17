"""Owned synthetic document records, separate from claim facts and raw uploads."""

from datetime import date
from enum import StrEnum
from typing import Literal, Protocol

from pydantic import Field

from app.documents.contracts import CandidateInput, FieldInput, InputModel
from app.domain.types import FactField, IdentityStatus
from app.rag.codec import digest


class DocumentType(StrEnum):
    PURCHASE_RECEIPT = "PURCHASE_RECEIPT"
    INVOICE = "INVOICE"
    ATTENDANCE_RECORD = "ATTENDANCE_RECORD"
    TOOL_USE_STATEMENT = "TOOL_USE_STATEMENT"
    TOOL_COMPLETION_CERTIFICATE = "TOOL_COMPLETION_CERTIFICATE"
    ADAPTATION_NOTE = "ADAPTATION_NOTE"
    VENDOR_DECLARATION = "VENDOR_DECLARATION"
    PROOF_OF_PAYMENT = "PROOF_OF_PAYMENT"
    MEMBERSHIP_CARD = "MEMBERSHIP_CARD"
    UNKNOWN = "UNKNOWN"


class DocumentRole(StrEnum):
    PRIMARY = "PRIMARY"
    SUPPORTING = "SUPPORTING"
    INFORMATIONAL = "INFORMATIONAL"
    UNKNOWN = "UNKNOWN"


class SessionRef(InputModel):
    principal_id: str = Field(min_length=1, max_length=80)
    session_id: str = Field(min_length=1, max_length=80)


class DocumentSource(InputModel):
    schema_version: Literal["synthetic-document/v1"]
    synthetic: Literal[True]
    watermark: Literal["SYNTHETIC - CLAIMFLOW AI"]
    origin: Literal["independently-authored-p4"]
    publication_intent: Literal["public-synthetic-review"]
    document_id: str = Field(pattern=r"^CF-DOC-[A-Z0-9-]+$", max_length=100)
    kind: DocumentType
    member_id: str | None = Field(default=None, max_length=80)
    member_name: str | None = Field(default=None, max_length=120)
    receipt_id: str | None = Field(default=None, min_length=1, max_length=100)
    service_event_id: str | None = Field(default=None, min_length=1, max_length=100)
    provider_id: str | None = Field(default=None, min_length=1, max_length=100)
    issue_date: date | None = None
    currency: Literal["XCU"] = "XCU"
    fields: tuple[FieldInput, ...] = ()

    @property
    def role(self) -> DocumentRole:
        if self.kind in {DocumentType.PURCHASE_RECEIPT, DocumentType.INVOICE}:
            return DocumentRole.PRIMARY
        if self.kind == DocumentType.MEMBERSHIP_CARD:
            return DocumentRole.INFORMATIONAL
        if self.kind == DocumentType.UNKNOWN:
            return DocumentRole.UNKNOWN
        return DocumentRole.SUPPORTING


class DocumentValidationReceipt(InputModel):
    receipt_id: str
    document_id: str
    source_fingerprint: str
    member_fingerprint: str
    claim_id: str
    identity: IdentityStatus
    status: Literal["VALID", "INCOMPLETE", "INVALID"]
    checks: tuple[str, ...]
    issuer: Literal["synthetic-document-validator/v1"] = "synthetic-document-validator/v1"


class StoredDocument(InputModel):
    source: DocumentSource
    content_fingerprint: str
    source_fingerprint: str
    candidates: tuple[CandidateInput, ...]
    supports: str | None = None
    bound_claim: str | None = None
    receipt: DocumentValidationReceipt | None = None


class DocumentSession(InputModel):
    owner: SessionRef
    version: int = 0
    documents: tuple[StoredDocument, ...] = ()


class SafeDocumentView(InputModel):
    document_id: str
    role: DocumentRole
    kind: DocumentType
    lifecycle: Literal["UNBOUND", "BOUND", "STALE"]
    source_fingerprint: str
    candidate_fields: tuple[FactField, ...]
    verified_fact_ids: tuple[str, ...]
    supports: str | None
    identity: IdentityStatus
    validation_receipt_id: str | None


class Extractor(Protocol):
    def extract(self, source: DocumentSource, version: str) -> tuple[CandidateInput, ...]: ...


class FixtureExtractor:
    def extract(self, source: DocumentSource, version: str) -> tuple[CandidateInput, ...]:
        return tuple(
            CandidateInput(
                candidate_id="candidate-" + digest((source.document_id, version, f.field)),
                field=f.field,
                raw_value=f.text,
                document_id=source.document_id,
                document_version=version,
                page=f.page,
                extraction_method="synthetic-decoder/v1",
            )
            for f in source.fields
        )
