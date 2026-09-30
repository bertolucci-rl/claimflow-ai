from dataclasses import replace
from datetime import date

import pytest
from pydantic import ValidationError

from app.documents.contracts import CandidateInput, MemberInput
from app.domain.context import ClaimScope
from app.domain.receipts import FactValidationReceipt
from app.domain.types import FactField, FactStatus, NotReady, SafetyError
from app.runtime.core import ClaimCore
from tests.conftest import document, prepare


def test_i18_candidate_does_not_promote_itself(core: ClaimCore, scope: ClaimScope) -> None:
    core.repository.create(scope)
    d = document(scope)
    core.attach(scope, d, 0, primary=True)
    candidate = core.propose(
        scope,
        CandidateInput(
            candidate_id="unverified",
            field=FactField.AMOUNT_PAID,
            raw_value="129.65",
            document_id=d.document_id,
            document_version=d.version,
            page=1,
        ),
    )
    assert candidate.status == FactStatus.CANDIDATE
    assert core.repository.read(scope).facts == ()
    with pytest.raises(NotReady):
        core.gate.authorize(scope)
    with pytest.raises(SafetyError, match="Identity"):
        core.promote(scope, candidate.candidate_id, 1)


def test_valid_promotion_preserves_provenance(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    for fact in core.repository.read(scope).facts:
        receipt = core.repository._db.receipts[fact.validation_receipt_id]
        assert isinstance(receipt, FactValidationReceipt)
        assert receipt.resulting_value == fact.value
        assert receipt.evidence_document == fact.document_id
        assert receipt.evidence_page == 1
        assert receipt.header.based_on_revision == fact.based_on_revision
        assert receipt.header.created_at.year == 2032


@pytest.mark.parametrize(
    "raw,page,version", [("999.99", 1, "v1"), ("129.65", 2, "v1"), ("129.65", 1, "old")]
)
def test_rejected_promotion_is_atomic(
    core: ClaimCore, scope: ClaimScope, raw: str, page: int, version: str
) -> None:
    prepare(core, scope)
    candidate = core.propose(
        scope,
        CandidateInput(
            candidate_id="bad",
            field=FactField.AMOUNT_PAID,
            raw_value=raw,
            document_id=document(scope).document_id,
            document_version=version,
            page=page,
        ),
    )
    before = core.repository.read(scope)
    with pytest.raises(SafetyError):
        core.promote(scope, candidate.candidate_id, before.evidence_revision)
    assert core.repository.read(scope) == before


def test_input_rejects_trust_flags() -> None:
    with pytest.raises(ValidationError):
        CandidateInput.model_validate(
            {
                "candidate_id": "a",
                "field": FactField.AMOUNT_PAID,
                "raw_value": "129.65",
                "document_id": "d",
                "document_version": "v1",
                "page": 1,
                "verification_status": "VERIFIED",
                "decision_readiness": "READY",
            }
        )


def test_scope_cannot_be_rebound(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    with pytest.raises(SafetyError):
        core.set_member(
            scope,
            MemberInput(
                member_id="CF-MEMBER-NEMI",
                name="Synthetic Member Nemi",
                plan="Canopy",
                active_from=date(2032, 2, 17),
                version="v2",
            ),
            core.repository.read(scope).evidence_revision,
        )
    with pytest.raises(SafetyError):
        core.repository.read(replace(scope, principal_id="other-owner"))


@pytest.mark.parametrize(
    "field,raw",
    [
        (FactField.AMOUNT_PAID, "NaN"),
        (FactField.AMOUNT_PAID, "0.00"),
        (FactField.AMOUNT_PAID, "-1.00"),
        (FactField.SERVICE_DATE, "2032-99-99"),
        (FactField.BENEFIT_CODE, "UNKNOWN"),
        (FactField.PURPOSE, "maybe personal"),
    ],
)
def test_source_presence_is_not_domain_validation(
    core: ClaimCore, scope: ClaimScope, field: FactField, raw: str
) -> None:
    prepare(core, scope)
    old = document(scope)
    d = old.model_copy(
        update={
            "version": "v2",
            "fields": tuple(
                f.model_copy(update={"text": raw}) if f.field == field else f for f in old.fields
            ),
        }
    )
    core.attach(scope, d, core.repository.read(scope).evidence_revision, primary=True)
    candidate = core.propose(
        scope,
        CandidateInput(
            candidate_id="invalid-domain",
            field=field,
            raw_value=raw,
            document_id=d.document_id,
            document_version=d.version,
            page=1,
        ),
    )
    with pytest.raises(SafetyError):
        core.promote(scope, candidate.candidate_id, core.repository.read(scope).evidence_revision)
