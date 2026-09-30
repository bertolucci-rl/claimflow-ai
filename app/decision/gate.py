"""Graph-independent authorization: flags cannot substitute for receipt lineage."""

from dataclasses import replace

from app.domain.context import ClaimScope
from app.domain.receipts import DecisionAuthorization
from app.domain.types import (
    AuthorizationStatus,
    CalculationStatus,
    DecisionOutcome,
    DecisionReadiness,
    EligibilityVerdict,
    IdentityStatus,
    NotReady,
    PolicyResolutionStatus,
    VerificationStatus,
)
from app.domain.values import fingerprint
from app.state.models import ClaimState
from app.state.repository import Repository


def check_chain(repository: Repository, state: ClaimState) -> None:
    policy, document, verification, calculation = (
        state.policy,
        state.document_verification,
        state.verification,
        state.calculation,
    )
    if policy is None or document is None or verification is None or calculation is None:
        raise NotReady("Decision requires the complete receipt chain")
    for receipt, issuer in (
        (policy, "policy-resolver/v1"),
        (document, "document-validator/v1"),
        (verification, "assessor/v1"),
        (calculation, "calculator/v1"),
    ):
        repository.check(receipt, state)
        if (
            receipt.header.issuer != issuer
            or receipt.header.dependencies != repository.dependencies(state)
        ):
            raise NotReady("Receipt issuer or dependency set does not match")
    if (
        policy.resolution.status != PolicyResolutionStatus.COMPLETE
        or document.identity != IdentityStatus.MATCH
        or document.status != VerificationStatus.VERIFIED
        or verification.status != VerificationStatus.VERIFIED
        or verification.verdict not in {EligibilityVerdict.ELIGIBLE, EligibilityVerdict.INELIGIBLE}
    ):
        raise NotReady("Required assessment is incomplete or requires review")
    if (
        document.policy_receipt_id != policy.header.receipt_id
        or verification.policy_receipt_id != policy.header.receipt_id
        or verification.document_receipt_id != document.header.receipt_id
        or calculation.policy_receipt_id != policy.header.receipt_id
        or calculation.verification_receipt_id != verification.header.receipt_id
        or verification.fact_receipt_ids != tuple(f.validation_receipt_id for f in state.facts)
    ):
        raise NotReady("Receipt chain is incompatible")
    if verification.verdict == EligibilityVerdict.ELIGIBLE:
        if calculation.status != CalculationStatus.COMPLETE or calculation.trace is None:
            raise NotReady("Eligible decision requires a complete calculation")
    elif calculation.status != CalculationStatus.NOT_APPLICABLE or calculation.trace is not None:
        raise NotReady("Denial requires a justified NOT_APPLICABLE calculation receipt")


class DecisionGate:
    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    def authorize(self, scope: ClaimScope) -> DecisionAuthorization:
        repo = self._repository
        with repo.lock:
            state = repo._claim(scope)
            if state.decision is not None:
                raise NotReady("Claim already has a current decision")
            check_chain(repo, state)
            if state.authorization is not None:
                repo.check(state.authorization, state)
                if (
                    repo._db.authorization_status.get(state.authorization.header.receipt_id)
                    == AuthorizationStatus.ISSUED
                ):
                    return state.authorization
            policy, document, verification, calculation = (
                state.policy,
                state.document_verification,
                state.verification,
                state.calculation,
            )
            assert (
                policy is not None
                and document is not None
                and verification is not None
                and calculation is not None
            )
            amount = None
            outcome = DecisionOutcome.DENIED
            if calculation.trace is not None:
                trace = calculation.trace
                amount = trace.final_amount
                outcome = (
                    DecisionOutcome.LIMITED
                    if (trace.limited_by_item or trace.limited_by_allowance)
                    else DecisionOutcome.APPROVED
                )
            permit = DecisionAuthorization(
                repo._header(state, "decision-gate/v1"),
                document.header.receipt_id,
                policy.header.receipt_id,
                verification.header.receipt_id,
                calculation.header.receipt_id,
                outcome,
                amount,
                "XCU",
                state.workflow_version + 1,
                fingerprint((outcome, amount, "XCU")),
            )
            next_state = replace(
                state,
                authorization=permit,
                readiness=DecisionReadiness.READY,
                workflow_version=state.workflow_version + 1,
            )
            repo._publish(
                replace(
                    repo._db,
                    claims={**repo._db.claims, scope.claim_id: next_state},
                    receipts={**repo._db.receipts, permit.header.receipt_id: permit},
                    authorization_status={
                        **repo._db.authorization_status,
                        permit.header.receipt_id: AuthorizationStatus.ISSUED,
                    },
                )
            )
            return permit
