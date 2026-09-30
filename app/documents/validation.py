"""Promotion rules over independently registered synthetic source fields."""

from datetime import date
from decimal import Decimal

from app.domain.context import CandidateFact, DocumentEvidence, MemberContext, match_identity
from app.domain.types import FactField, IdentityStatus, SafetyError
from app.domain.values import decimal_value


def validate_candidate(
    candidate: CandidateFact, document: DocumentEvidence, member: MemberContext | None
) -> str | Decimal | date:
    if match_identity(member, document) != IdentityStatus.MATCH:
        raise SafetyError("Identity must match before fact promotion")
    if (candidate.document_id, candidate.document_version) != (
        document.document_id,
        document.version,
    ):
        raise SafetyError("Candidate source version mismatch")
    fields = [f for f in document.fields if f.field == candidate.field and f.page == candidate.page]
    if len(fields) != 1 or fields[0].text != candidate.raw_value:
        raise SafetyError("Candidate is not supported by one exact source field")
    if document.kind != "PRIMARY_RECEIPT" or document.currency != "XCU":
        raise SafetyError("Claim facts must originate in an XCU primary receipt")
    value = candidate.raw_value
    if candidate.field == FactField.AMOUNT_PAID:
        amount = decimal_value(value, money=True)
        if amount == 0:
            raise SafetyError("Receipt amount must be positive")
        return amount
    if candidate.field == FactField.SERVICE_DATE:
        try:
            parsed = date.fromisoformat(value)
        except ValueError as error:
            raise SafetyError("Invalid service date") from error
        if parsed.isoformat() != value or parsed > document.issue_date:
            raise SafetyError("Inconsistent service and issue dates")
        return parsed
    if candidate.field == FactField.BENEFIT_CODE:
        if value not in {"CF-LEARN", "CF-TOOL", "CF-ADAPT"}:
            raise SafetyError("Unknown synthetic benefit; clarification required")
    elif candidate.field == FactField.PURPOSE:
        if value not in {"personal_workshop", "resale", "recurring_entertainment"}:
            raise SafetyError("Ambiguous purpose; no inferred eligibility")
    return value
