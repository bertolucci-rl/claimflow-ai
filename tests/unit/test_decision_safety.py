from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from threading import Barrier

import pytest

from app.documents.contracts import CandidateInput
from app.domain.context import ClaimScope
from app.domain.receipts import FinalDecision
from app.domain.types import (
    DecisionOutcome,
    DecisionReadiness,
    FactField,
    NotReady,
    SafetyError,
    StaleArtifact,
    UntrustedArtifact,
    VerificationStatus,
)
from app.runtime.core import ClaimCore
from tests.conftest import document, prepare, ready


def test_i19_valid_chain_and_writer_replay(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    assert core.gate.authorize(scope) is auth
    result = core.writer.write(scope, auth)
    assert result.outcome == DecisionOutcome.APPROVED
    assert result.amount == Decimal("112.80")
    assert result.provenance_receipts == (
        auth.document_receipt_id,
        auth.policy_receipt_id,
        auth.verification_receipt_id,
        auth.calculation_receipt_id,
    )
    assert core.writer.write(scope, auth) is result
    assert len(core.repository._db.reservations) == 1
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


def test_i19_no_flags_or_amount_shortcut(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    state = core.repository.read(scope)
    # Simulate corrupted internal checkpoint flags, not a supported mutation API.
    poisoned = replace(
        state, readiness=DecisionReadiness.READY, verification_status=VerificationStatus.VERIFIED
    )
    core.repository._publish(replace(core.repository._db, claims={scope.claim_id: poisoned}))
    with pytest.raises(NotReady):
        core.gate.authorize(scope)
    with pytest.raises(UntrustedArtifact):
        core.writer.write(scope, None)  # type: ignore[arg-type] -- forged caller input.


@pytest.mark.parametrize(
    "missing", ["policy", "document_verification", "verification", "calculation"]
)
def test_each_receipt_is_mandatory(core: ClaimCore, scope: ClaimScope, missing: str) -> None:
    prepare(core, scope)
    ready(core, scope)
    state = core.repository.read(scope)
    changed = replace(state, **{missing: None})
    core.repository._publish(replace(core.repository._db, claims={scope.claim_id: changed}))
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


@pytest.mark.parametrize(
    "tamper", ["outcome", "amount", "fingerprint", "revision", "policy", "scope"]
)
def test_tampered_authorization_cannot_be_written(
    core: ClaimCore, scope: ClaimScope, tamper: str
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    if tamper == "outcome":
        forged = replace(auth, outcome=DecisionOutcome.DENIED)
    elif tamper == "amount":
        forged = replace(auth, amount=Decimal("999.99"))
    elif tamper == "fingerprint":
        forged = replace(auth, header=replace(auth.header, fingerprint="forged"))
    elif tamper == "revision":
        forged = replace(auth, header=replace(auth.header, based_on_revision=0))
    elif tamper == "policy":
        forged = replace(auth, policy_receipt_id="another-policy")
    else:
        forged = replace(
            auth, header=replace(auth.header, scope=replace(scope, session_id="other"))
        )
    with pytest.raises(UntrustedArtifact):
        core.writer.write(scope, forged)
    assert core.repository.read(scope).decision is None


def test_preexisting_unverified_numeric_value_cannot_change_authorized_amount(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    d = document(scope)
    core.propose(
        scope,
        CandidateInput(
            candidate_id="injected-amount",
            field=FactField.AMOUNT_PAID,
            raw_value="999.99",
            document_id=d.document_id,
            document_version=d.version,
            page=1,
        ),
    )
    assert core.writer.write(scope, auth).amount == Decimal("112.80")


@pytest.mark.parametrize("change", ["fact", "policy", "document"])
def test_i20_changed_dependency_invalidates_authorization(
    core: ClaimCore, scope: ClaimScope, change: str
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    before = core.repository.read(scope)
    if change == "fact":
        core.challenge(scope, FactField.AMOUNT_PAID, before.evidence_revision)
    elif change == "policy":
        core.repository.update_corpus(
            replace(core.repository._db.corpus, version="new-policy-version")
        )
    else:
        core.attach(
            scope,
            document(scope, amount="137.25", version="v2"),
            before.evidence_revision,
            primary=True,
        )
    after = core.repository.read(scope)
    assert after.evidence_revision == before.evidence_revision + 1
    assert after.authorization is None and after.decision is None
    assert after.readiness == DecisionReadiness.BLOCKED
    with pytest.raises(StaleArtifact):
        core.writer.write(scope, auth)


def test_final_decision_remains_audit_record_after_correction(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    decision = core.writer.write(scope, auth)
    core.challenge(scope, FactField.AMOUNT_PAID, core.repository.read(scope).evidence_revision)
    assert core.repository._db.receipts[decision.header.receipt_id] is decision
    assert core.repository.read(scope).decision is None
    assert scope.claim_id in core.repository._db.reservations  # No silent financial reversal.
    with pytest.raises(StaleArtifact):
        core.writer.write(scope, auth)


def test_cross_claim_annual_cap_race_commits_only_one_observed_version(
    core: ClaimCore, scope: ClaimScope
) -> None:
    other = replace(scope, claim_id="CF-CLAIM-OTHER", session_id="other-session")
    prepare(core, scope)
    prepare(core, other)
    ready(core, scope)
    ready(core, other)
    first, second = core.gate.authorize(scope), core.gate.authorize(other)
    barrier = Barrier(2)

    def attempt(which: bool) -> FinalDecision | SafetyError:
        barrier.wait()
        try:
            return core.writer.write(scope if which else other, first if which else second)
        except SafetyError as error:
            return error

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [True, False]))
    assert sum(isinstance(r, FinalDecision) for r in results) == 1
    assert sum(isinstance(r, StaleArtifact) for r in results) == 1
    assert len(core.repository._db.reservations) == 1


def test_current_receipt_from_another_claim_is_rejected(core: ClaimCore, scope: ClaimScope) -> None:
    other = replace(scope, claim_id="CF-CLAIM-FOREIGN", member_id="CF-MEMBER-NEMI")
    prepare(core, scope)
    prepare(core, other)
    ready(core, scope)
    ready(core, other)
    state = core.repository.read(scope)
    foreign = core.repository.read(other).calculation
    core.repository._publish(
        replace(
            core.repository._db,
            claims={
                **core.repository._db.claims,
                scope.claim_id: replace(state, calculation=foreign),
            },
        )
    )
    with pytest.raises(UntrustedArtifact):
        core.gate.authorize(scope)
