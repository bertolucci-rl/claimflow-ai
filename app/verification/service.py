"""Deterministic document and eligibility assessment before calculation."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from app.calculation.engine import CalculationInput, calculate
from app.domain.context import ClaimScope, VerifiedFact, match_identity
from app.domain.receipts import (
    CalculationReceipt,
    DocumentVerificationReceipt,
    FactValidationReceipt,
    PolicyResolutionReceipt,
    VerificationReceipt,
)
from app.domain.types import (
    CalculationStatus,
    EligibilityVerdict,
    FactField,
    IdentityStatus,
    NotReady,
    PolicyResolutionStatus,
    ReasonCode,
    SafetyError,
    UntrustedArtifact,
    VerificationStatus,
)
from app.domain.values import decimal_value
from app.policy.models import PolicyContext
from app.policy.resolver import resolve
from app.state.models import ClaimState
from app.state.repository import Repository


def fact_value(state: ClaimState, field: FactField) -> str | Decimal | date:
    matches = [f for f in state.facts if type(f) is VerifiedFact and f.field == field]
    if len(matches) != 1:
        raise NotReady(f"Verified fact required: {field}")
    return matches[0].value


def service_date(state: ClaimState) -> date:
    value = fact_value(state, FactField.SERVICE_DATE)
    if type(value) is not date:
        raise SafetyError("Verified service date has wrong type")
    return value


def paid_amount(state: ClaimState) -> Decimal:
    value = fact_value(state, FactField.AMOUNT_PAID)
    if not isinstance(value, Decimal):
        raise SafetyError("Verified amount has wrong type")
    return value


class AssessmentService:
    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    def _facts(self, state: ClaimState) -> None:
        for fact in state.facts:
            if type(fact) is not VerifiedFact:
                raise UntrustedArtifact("Candidate cannot be consumed as a verified fact")
            receipt = self._repository._db.receipts.get(fact.validation_receipt_id)
            if not isinstance(receipt, FactValidationReceipt):
                raise UntrustedArtifact("Fact has no validation receipt")
            self._repository.check(receipt, state, exact_revision=False)
            if (
                receipt.field != fact.field
                or receipt.resulting_value != fact.value
                or receipt.evidence_document != fact.document_id
            ):
                raise UntrustedArtifact("Fact differs from its promotion receipt")

    def resolve_policy(self, scope: ClaimScope) -> PolicyResolutionReceipt:
        repo = self._repository
        with repo.lock:
            state = repo._claim(scope)
            self._facts(state)
            if state.member is None:
                raise NotReady("Member context required")
            benefit = fact_value(state, FactField.BENEFIT_CODE)
            if not isinstance(benefit, str):
                raise NotReady("Verified benefit required")
            resolution = resolve(
                repo._db.corpus, PolicyContext(service_date(state), state.member.plan, benefit)
            )
            receipt = PolicyResolutionReceipt(repo._header(state, "policy-resolver/v1"), resolution)
            # Re-running a derivation cannot leave downstream receipts bound to a different chain.
            if state.verification is not None or state.authorization is not None:
                raise SafetyError(
                    "Challenge or mutate evidence before replacing an assessed policy chain"
                )
            repo._save(
                replace(
                    state,
                    policy=receipt,
                    document_verification=None,
                    workflow_version=state.workflow_version + 1,
                ),
                receipt,
            )
            return receipt

    def _documents(
        self, state: ClaimState, policy: PolicyResolutionReceipt
    ) -> DocumentVerificationReceipt:
        repo = self._repository
        primary = next((d for d in state.documents if d.document_id == state.primary_id), None)
        reasons: list[ReasonCode] = []
        supports: list[str] = []
        identity = IdentityStatus.UNKNOWN
        if primary is None or primary.kind != "PRIMARY_RECEIPT":
            reasons.append(ReasonCode.PRIMARY_REQUIRED)
        else:
            identity = match_identity(state.member, primary)
            if identity != IdentityStatus.MATCH:
                reasons.append(
                    ReasonCode.IDENTITY_MISMATCH
                    if identity == IdentityStatus.MISMATCH
                    else ReasonCode.IDENTITY_REQUIRED
                )
            if primary.currency != "XCU" or primary.issue_date < service_date(state):
                reasons.append(ReasonCode.INVALID_DOCUMENT)
            if policy.resolution.status == PolicyResolutionStatus.COMPLETE:
                available = {
                    "member_id",
                    "member_name",
                    "provider_id",
                    "receipt_id",
                    "service_event_id",
                    "issue_date",
                    "currency",
                }
                available.update(
                    f.field.value for f in state.facts if f.document_id == primary.document_id
                )
                if not set(policy.resolution.items("primary_fields")) <= available:
                    reasons.append(ReasonCode.FACTS_REQUIRED)
                required_kind = policy.resolution.text("required_support")
                available_support = {
                    "document_id",
                    "member_id",
                    "receipt_id",
                    "service_event_id",
                    "issue_date",
                }
                if not set(policy.resolution.items("support_fields")) <= available_support:
                    reasons.append(ReasonCode.SUPPORT_REQUIRED)
                for doc in state.documents:
                    if (
                        doc.kind == required_kind
                        and doc.support_target in {None, primary.document_id}
                        and doc.receipt_id == primary.receipt_id
                        and doc.service_event_id == primary.service_event_id
                        and match_identity(state.member, doc) == IdentityStatus.MATCH
                        and doc.issue_date >= service_date(state)
                    ):
                        supports.append(doc.document_id)
                if not supports:
                    reasons.append(ReasonCode.SUPPORT_REQUIRED)
        status = VerificationStatus.VERIFIED if not reasons else VerificationStatus.INCOMPLETE
        return DocumentVerificationReceipt(
            repo._header(state, "document-validator/v1"),
            identity,
            status,
            state.primary_id,
            tuple(sorted(supports)),
            policy.header.receipt_id,
            tuple(reasons),
        )

    def assess(self, scope: ClaimScope) -> VerificationReceipt:
        repo = self._repository
        with repo.lock:
            state = repo._claim(scope)
            self._facts(state)
            policy = state.policy
            if policy is None:
                raise NotReady("Policy resolution must precede assessment")
            repo.check(policy, state)
            if state.verification is not None:
                repo.check(state.verification, state)
                return state.verification
            document = self._documents(state, policy)
            reasons = list(document.reasons)
            used, history_version = repo.usage(state, service_date(state).year)
            verdict: EligibilityVerdict | None = None
            status = VerificationStatus.INCOMPLETE
            if state.challenged_fields:
                reasons.append(ReasonCode.FACTS_REQUIRED)
            if set(f.field for f in state.facts) != set(FactField):
                reasons.append(ReasonCode.FACTS_REQUIRED)
            if state.member is None or document.identity != IdentityStatus.MATCH:
                reasons.append(ReasonCode.IDENTITY_REQUIRED)
            if policy.resolution.status != PolicyResolutionStatus.COMPLETE:
                reasons.append(ReasonCode.POLICY_UNRESOLVED)
                verdict = EligibilityVerdict.REVIEW_REQUIRED
            if used is None:
                reasons.append(ReasonCode.HISTORY_INCOMPLETE)
            if scope.claim_id in repo._db.reservations and state.decision is None:
                reasons.append(ReasonCode.RECONCILIATION_REQUIRED)
            if not reasons and state.member is not None and used is not None:
                rules = policy.resolution
                member = state.member
                when = service_date(state)
                if rules.text("membership_required") != "true":
                    raise SafetyError("Unsupported membership semantics")
                if member.active_from > when or (
                    member.active_to is not None and when >= member.active_to
                ):
                    reasons.append(ReasonCode.MEMBER_INACTIVE)
                if member.plan not in rules.items("covered_plans"):
                    reasons.append(ReasonCode.PLAN_NOT_COVERED)
                if fact_value(state, FactField.PURPOSE) in rules.items("excluded_purposes"):
                    reasons.append(ReasonCode.EXCLUDED_PURPOSE)
                if used >= decimal_value(rules.text("annual_cap"), money=True):
                    reasons.append(ReasonCode.ALLOWANCE_EXHAUSTED)
                status = VerificationStatus.VERIFIED
                if reasons:
                    verdict = EligibilityVerdict.INELIGIBLE
                elif rules.context.benefit == rules.text("review_benefit") and paid_amount(
                    state
                ) > decimal_value(rules.text("review_threshold"), money=True):
                    verdict = EligibilityVerdict.REVIEW_REQUIRED
                    reasons.append(ReasonCode.HUMAN_REVIEW)
                else:
                    verdict = EligibilityVerdict.ELIGIBLE
                    reasons.append(ReasonCode.ELIGIBLE)
            receipt = VerificationReceipt(
                repo._header(state, "assessor/v1"),
                status,
                verdict,
                tuple(dict.fromkeys(reasons)),
                policy.header.receipt_id,
                document.header.receipt_id,
                tuple(f.validation_receipt_id for f in state.facts),
                used,
                history_version,
            )
            repo._save(
                replace(
                    state,
                    document_verification=document,
                    verification=receipt,
                    verification_status=status,
                    workflow_version=state.workflow_version + 1,
                ),
                document,
                receipt,
            )
            return receipt

    def calculate(self, scope: ClaimScope) -> CalculationReceipt:
        repo = self._repository
        with repo.lock:
            state = repo._claim(scope)
            self._facts(state)
            verification, policy = state.verification, state.policy
            if verification is None or policy is None:
                raise NotReady("Assessment must precede calculation")
            repo.check(verification, state)
            repo.check(policy, state)
            if verification.status != VerificationStatus.VERIFIED or verification.verdict not in {
                EligibilityVerdict.ELIGIBLE,
                EligibilityVerdict.INELIGIBLE,
            }:
                raise NotReady("Assessment is not finalizable")
            if state.calculation is not None:
                repo.check(state.calculation, state)
                return state.calculation
            trace = None
            status = CalculationStatus.NOT_APPLICABLE
            if verification.verdict == EligibilityVerdict.ELIGIBLE:
                if verification.used_allowance is None:
                    raise NotReady("Complete history required")
                rules = policy.resolution
                trace = calculate(
                    CalculationInput(
                        paid_amount(state),
                        decimal_value(rules.text("item_cap"), money=True),
                        decimal_value(rules.text("copay")),
                        decimal_value(rules.text("annual_cap"), money=True),
                        verification.used_allowance,
                        rounding=rules.text("rounding"),
                    )
                )
                status = CalculationStatus.COMPLETE
            receipt = CalculationReceipt(
                repo._header(state, "calculator/v1"),
                status,
                verification.header.receipt_id,
                policy.header.receipt_id,
                trace,
                verification.reasons,
            )
            repo._save(
                replace(
                    state,
                    calculation=receipt,
                    calculation_status=status,
                    workflow_version=state.workflow_version + 1,
                ),
                receipt,
            )
            return receipt
