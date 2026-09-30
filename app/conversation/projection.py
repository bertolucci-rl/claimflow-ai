"""Detached read-only response context, with no writer or executable permit."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.context import ClaimScope
from app.domain.types import (
    DecisionOutcome,
    EligibilityVerdict,
    FactField,
    ReasonCode,
    StaleArtifact,
)
from app.domain.values import fingerprint
from app.state.repository import Repository
from app.verification.service import AssessmentService


@dataclass(frozen=True, slots=True)
class FactView:
    fact_ref: str
    field: FactField
    value: str | Decimal | date


@dataclass(frozen=True, slots=True)
class CalculationView:
    calculation_ref: str
    eligible_amount: Decimal
    copay_reduction: Decimal
    allowance_before: Decimal
    final_amount: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class DecisionView:
    decision_ref: str
    outcome: DecisionOutcome
    amount: Decimal | None
    currency: str


@dataclass(frozen=True, slots=True)
class ConversationProjection:
    current_user_message: str
    claim_ref: str
    evidence_revision: int
    turn_version: int
    context_fingerprint: str
    facts: tuple[FactView, ...]
    eligibility_verdict: EligibilityVerdict | None
    calculation: CalculationView | None
    decision: DecisionView | None
    pending_reasons: tuple[ReasonCode, ...]
    allowed_actions: tuple[str, ...]


def project(
    repository: Repository, scope: ClaimScope, current_user_message: str
) -> ConversationProjection:
    with repository.lock:
        state = repository._claim(scope)
        repository.check_loaded(state)
        AssessmentService(repository)._facts(state)
        facts = tuple(FactView(f.fact_id, f.field, f.value) for f in state.facts)
        record = state.decision
        decision = (
            None
            if record is None
            else DecisionView(
                record.header.receipt_id, record.outcome, record.amount, record.currency
            )
        )
        reasons: tuple[ReasonCode, ...] = ()
        verdict = None
        if state.verification is not None:
            verdict = state.verification.verdict
            if state.decision is None:
                reasons = tuple(r for r in state.verification.reasons if r != ReasonCode.ELIGIBLE)
        calculation = None
        receipt = state.calculation
        if receipt is not None and receipt.trace is not None:
            trace = receipt.trace
            calculation = CalculationView(
                receipt.header.receipt_id,
                trace.eligible_amount,
                trace.copay_reduction,
                trace.allowance_before,
                trace.final_amount,
                trace.inputs.currency,
            )
        return ConversationProjection(
            current_user_message,
            scope.claim_id,
            state.evidence_revision,
            state.conversation_turns,
            fingerprint(
                (repository.dependencies(state), facts, verdict, calculation, decision, reasons)
            ),
            facts,
            verdict,
            calculation,
            decision,
            reasons,
            ("explain_current_decision",) if decision else ("ask_for_evidence", "explain_pending"),
        )


def validate_projection(
    repository: Repository, scope: ClaimScope, projection: ConversationProjection
) -> None:
    current = project(repository, scope, projection.current_user_message)
    if current != projection:
        raise StaleArtifact("Response context changed before emission")
