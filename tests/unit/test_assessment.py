from datetime import date
from decimal import Decimal

import pytest

from app.domain.context import ClaimHistory, ClaimScope, HistoryEntry
from app.domain.types import (
    CalculationStatus,
    EligibilityVerdict,
    NotReady,
    ReasonCode,
    VerificationStatus,
)
from app.runtime.core import ClaimCore
from tests.conftest import prepare


def test_eligibility_precedes_calculation(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    with pytest.raises(NotReady):
        core.assessment.calculate(scope)
    core.assessment.resolve_policy(scope)
    receipt = core.assessment.assess(scope)
    assert receipt.verdict == EligibilityVerdict.ELIGIBLE
    assert receipt.status == VerificationStatus.VERIFIED
    assert core.repository.read(scope).calculation is None
    calculation = core.assessment.calculate(scope)
    assert calculation.status == CalculationStatus.COMPLETE
    assert calculation.trace is not None and calculation.trace.final_amount == Decimal("112.80")
    assert core.assessment.assess(scope) is receipt
    assert core.assessment.calculate(scope) is calculation


@pytest.mark.parametrize("missing", ["support", "history"])
def test_missing_evidence_is_pending_not_denied(
    core: ClaimCore, scope: ClaimScope, missing: str
) -> None:
    prepare(core, scope, support=missing != "support", history=missing != "history")
    core.assessment.resolve_policy(scope)
    result = core.assessment.assess(scope)
    assert result.status == VerificationStatus.INCOMPLETE
    assert result.verdict is None
    with pytest.raises(NotReady):
        core.assessment.calculate(scope)
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


@pytest.mark.parametrize(
    "case,reason",
    [
        ("inactive", ReasonCode.MEMBER_INACTIVE),
        ("plan", ReasonCode.PLAN_NOT_COVERED),
        ("purpose", ReasonCode.EXCLUDED_PURPOSE),
        ("exhausted", ReasonCode.ALLOWANCE_EXHAUSTED),
    ],
)
def test_proved_denial_has_explicit_not_applicable_receipt(
    core: ClaimCore, scope: ClaimScope, case: str, reason: ReasonCode
) -> None:
    prepare(
        core,
        scope,
        benefit="CF-ADAPT" if case == "plan" else "CF-LEARN",
        purpose="resale" if case == "purpose" else "personal_workshop",
        active_to=date(2032, 3, 1) if case == "inactive" else None,
    )
    if case == "exhausted":
        core.repository.update_history(
            ClaimHistory(
                scope.member_id,
                2032,
                "used",
                (HistoryEntry("previous", date(2032, 3, 2), Decimal("1743.85")),),
                True,
            )
        )
    core.assessment.resolve_policy(scope)
    result = core.assessment.assess(scope)
    assert result.verdict == EligibilityVerdict.INELIGIBLE and reason in result.reasons
    with pytest.raises(NotReady):
        core.gate.authorize(scope)
    calc = core.assessment.calculate(scope)
    assert calc.status == CalculationStatus.NOT_APPLICABLE and calc.trace is None
    decision = core.writer.write(scope, core.gate.authorize(scope))
    assert decision.amount is None


@pytest.mark.parametrize("case", ["threshold", "policy_gap"])
def test_human_review_has_no_final_authorization(
    core: ClaimCore, scope: ClaimScope, case: str
) -> None:
    prepare(
        core,
        scope,
        plan="Canopy",
        amount="627.55" if case == "threshold" else "129.65",
        benefit="CF-ADAPT" if case == "threshold" else "CF-TOOL",
        when="2032-04-07" if case == "threshold" else "2032-10-20",
    )
    core.assessment.resolve_policy(scope)
    receipt = core.assessment.assess(scope)
    assert receipt.verdict == EligibilityVerdict.REVIEW_REQUIRED
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


def test_partial_history_not_empty_and_reversal_not_usage(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    history = ClaimHistory(scope.member_id, 2032, "incomplete", (), False)
    core.repository.update_history(history)
    core.assessment.resolve_policy(scope)
    assert ReasonCode.HISTORY_INCOMPLETE in core.assessment.assess(scope).reasons
    core.repository.update_history(
        ClaimHistory(
            scope.member_id,
            2032,
            "complete",
            (HistoryEntry("reversed", date(2032, 3, 1), Decimal("1743.85"), "REVERSED"),),
            True,
        )
    )
    core.assessment.resolve_policy(scope)
    assert core.assessment.assess(scope).used_allowance == 0
