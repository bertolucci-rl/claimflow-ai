from dataclasses import FrozenInstanceError, replace
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.conversation.projection import project
from app.documents.contracts import CandidateInput, DocumentInput
from app.domain.context import ClaimHistory, ClaimScope, HistoryEntry, match_identity
from app.domain.receipts import Receipt
from app.domain.types import (
    CalculationStatus,
    DecisionOutcome,
    DecisionReadiness,
    DecisionStatus,
    FactField,
    IdentityStatus,
    NotReady,
    PolicyResolutionStatus,
    ReasonCode,
    SafetyError,
    StaleArtifact,
    UntrustedArtifact,
    VerificationStatus,
)
from app.runtime.core import ClaimCore
from tests.conftest import document, prepare, ready


def inject_receipt(core: ClaimCore, scope: ClaimScope, slot: str, receipt: Receipt) -> None:
    """Fault injection: simulate corrupted trusted storage, never a public write API."""
    repo = core.repository
    state = replace(repo._claim(scope), **{slot: receipt})
    repo._publish(
        replace(
            repo._db,
            claims={**repo._db.claims, scope.claim_id: state},
            receipts={**repo._db.receipts, receipt.header.receipt_id: receipt},
        )
    )


@pytest.mark.parametrize(
    "tamper", ["issuer", "dependency", "revision", "digest", "link", "status", "trace"]
)
def test_gate_rechecks_registered_calculation(
    core: ClaimCore, scope: ClaimScope, tamper: str
) -> None:
    prepare(core, scope)
    ready(core, scope)
    receipt = core.repository.read(scope).calculation
    assert receipt is not None
    if tamper == "issuer":
        changed = replace(receipt, header=replace(receipt.header, issuer="intake"))
    elif tamper == "dependency":
        changed = replace(receipt, header=replace(receipt.header, dependencies=()))
    elif tamper == "revision":
        changed = replace(receipt, header=replace(receipt.header, based_on_revision=0))
    elif tamper == "digest":
        changed = replace(
            receipt, header=replace(receipt.header, fingerprint="not-the-input-digest")
        )
    elif tamper == "link":
        changed = replace(receipt, verification_receipt_id="unrelated-assessment")
    elif tamper == "status":
        changed = replace(receipt, status=CalculationStatus.STALE)
    else:
        changed = replace(receipt, trace=None)
    inject_receipt(core, scope, "calculation", changed)
    with pytest.raises(SafetyError):
        core.gate.authorize(scope)


@pytest.mark.parametrize(
    "status", [VerificationStatus.INCOMPLETE, VerificationStatus.STALE, VerificationStatus.INVALID]
)
def test_gate_cannot_finalize_incomplete_assessment(
    core: ClaimCore, scope: ClaimScope, status: VerificationStatus
) -> None:
    prepare(core, scope)
    ready(core, scope)
    receipt = core.repository.read(scope).verification
    assert receipt is not None
    inject_receipt(core, scope, "verification", replace(receipt, status=status))
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


def test_denial_requires_explicit_non_calculation_receipt(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope, purpose="resale")
    ready(core, scope)
    receipt = core.repository.read(scope).calculation
    assert receipt is not None
    inject_receipt(core, scope, "calculation", replace(receipt, status=CalculationStatus.COMPLETE))
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


@pytest.mark.parametrize(
    "name,expected",
    [("", IdentityStatus.INCONCLUSIVE), ("Different Member", IdentityStatus.MISMATCH)],
)
def test_identity_quarantine_cannot_promote(
    core: ClaimCore, scope: ClaimScope, name: str, expected: IdentityStatus
) -> None:
    prepare(core, scope)
    original = document(scope)
    changed = original.model_copy(update={"member_name": name, "version": "v2"})
    state = core.attach(scope, changed, core.repository.read(scope).evidence_revision, primary=True)
    assert match_identity(state.member, changed.to_evidence()) == expected
    assert not state.facts
    candidate = core.propose(
        scope,
        CandidateInput(
            candidate_id="quarantined",
            field=FactField.AMOUNT_PAID,
            raw_value="129.65",
            document_id=original.document_id,
            document_version="v2",
            page=1,
        ),
    )
    with pytest.raises(SafetyError, match="Identity"):
        core.promote(scope, candidate.candidate_id, state.evidence_revision)
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


def test_model_copy_cannot_bypass_boundary_validation(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    invalid = document(scope).model_copy(update={"issue_date": "not-a-date"})
    before = core.repository.read(scope)
    with pytest.warns(UserWarning, match="Pydantic serializer"), pytest.raises(ValidationError):
        core.attach(scope, invalid, before.evidence_revision)
    assert core.repository.read(scope) is before


@pytest.mark.parametrize("field", ["receipt_id", "service_event_id", "member_id"])
def test_mislinked_support_cannot_satisfy_document_requirement(
    core: ClaimCore, scope: ClaimScope, field: str
) -> None:
    prepare(core, scope)
    old = next(d for d in core.repository.read(scope).documents if d.kind == "attendance_record")
    values = {f: getattr(old, f) for f in DocumentInput.model_fields}
    values.update({field: "mismatched", "version": "v2"})
    support = DocumentInput.model_validate(values)
    before = core.repository.read(scope)
    with pytest.raises(SafetyError, match="Supporting"):
        core.attach(scope, support, before.evidence_revision, primary=True)
    core.attach(scope, support, before.evidence_revision)
    core.assessment.resolve_policy(scope)
    result = core.assessment.assess(scope)
    assert ReasonCode.SUPPORT_REQUIRED in result.reasons
    assert result.status == VerificationStatus.INCOMPLETE


def test_duplicate_commands_do_not_invalidate(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    before = core.repository.read(scope)
    core.attach(scope, document(scope), before.evidence_revision, primary=True)
    candidate = before.candidates[0]
    core.promote(scope, candidate.candidate_id, before.evidence_revision)
    assert core.repository.read(scope) is before
    with pytest.raises(SafetyError, match="version reused"):
        core.attach(scope, document(scope, amount="137.25"), before.evidence_revision)
    with pytest.raises(StaleArtifact):
        core.challenge(scope, FactField.PURPOSE, before.evidence_revision - 1)


def test_i21_fact_and_calculation_views_are_immutable(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    ready(core, scope)
    view = project(core.repository, scope, "Explain the calculation")
    assert len(view.facts) == 4 and view.calculation is not None
    with pytest.raises(FrozenInstanceError):
        view.facts[0].value = "changed"
    with pytest.raises(FrozenInstanceError):
        view.calculation.final_amount = Decimal("0")


def test_i20_reservation_atomically_invalidates_other_pending_claim(
    core: ClaimCore, scope: ClaimScope
) -> None:
    other = replace(scope, claim_id="CF-CLAIM-PENDING")
    prepare(core, scope)
    prepare(core, other)
    ready(core, scope)
    ready(core, other)
    waiting = core.gate.authorize(other)
    before = core.repository.read(other)
    core.writer.write(scope, core.gate.authorize(scope))
    after = core.repository.read(other)
    assert after.evidence_revision == before.evidence_revision + 1
    assert after.authorization is None and after.readiness == DecisionReadiness.BLOCKED
    assert after.facts == before.facts
    with pytest.raises(StaleArtifact):
        core.writer.write(other, waiting)
    ready(core, other)
    assert core.writer.write(other, core.gate.authorize(other)).amount == Decimal("112.80")
    assert project(core.repository, scope, "Explain my completed decision").decision is not None


def test_load_and_projection_reject_missed_policy_notification(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    core.writer.write(scope, core.gate.authorize(scope))
    repo = core.repository
    repo._publish(replace(repo._db, corpus=replace(repo._db.corpus, version="unexpected-head")))
    with pytest.raises(StaleArtifact):
        repo.read(scope)
    with pytest.raises(StaleArtifact):
        project(repo, scope, "What was approved?")


def test_supersession_lifecycle_is_preserved_across_more_than_one_mutation(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    record = core.writer.write(scope, core.gate.authorize(scope))
    core.challenge(scope, FactField.PURPOSE, core.repository.read(scope).evidence_revision)
    core.challenge(scope, FactField.AMOUNT_PAID, core.repository.read(scope).evidence_revision)
    assert (
        core.repository._db.decision_statuses[record.header.receipt_id] == DecisionStatus.SUPERSEDED
    )


def test_annual_allowance_and_history_reservation_deduplication(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    repo = core.repository
    entry = HistoryEntry("prior-claim", date(2032, 3, 20), Decimal("1707.62"))
    repo.update_history(ClaimHistory(scope.member_id, 2032, "updated", (entry,), True))
    repo._publish(
        replace(repo._db, reservations={"prior-claim": (scope.member_id, 2032, Decimal("1707.62"))})
    )
    ready(core, scope)
    result = core.writer.write(scope, core.gate.authorize(scope))
    assert result.amount == Decimal("36.23") and result.outcome == DecisionOutcome.LIMITED


def test_forged_verified_fact_without_receipt_cannot_enter_policy_resolution(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    repo = core.repository
    state = repo.read(scope)
    fake = replace(state.facts[0], validation_receipt_id="unissued-validation")
    repo._publish(
        replace(repo._db, claims={scope.claim_id: replace(state, facts=(fake, *state.facts[1:]))})
    )
    with pytest.raises(UntrustedArtifact):
        core.assessment.resolve_policy(scope)


def test_conflicting_policy_blocks_entire_chain(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    repo = core.repository
    corpus = repo._db.corpus
    event = next(
        e
        for e in corpus.events
        if any(c.key == "item_cap" for c in e.components) and e.benefit == "CF-LEARN"
    )
    repo.update_corpus(
        replace(
            corpus,
            events=(
                *corpus.events,
                replace(
                    event, provenance=replace(event.provenance, event_id="independent-conflict")
                ),
            ),
        )
    )
    assert (
        core.assessment.resolve_policy(scope).resolution.status == PolicyResolutionStatus.CONFLICT
    )
    assert core.assessment.assess(scope).status == VerificationStatus.INCOMPLETE
    with pytest.raises(NotReady):
        core.assessment.calculate(scope)
