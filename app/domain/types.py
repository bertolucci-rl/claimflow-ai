"""Domain vocabulary. Multi-state concepts are never represented by booleans."""

from enum import StrEnum


class FactStatus(StrEnum):
    CANDIDATE = "CANDIDATE"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    STALE = "STALE"


class VerificationStatus(StrEnum):
    NOT_CHECKED = "NOT_CHECKED"
    INCOMPLETE = "INCOMPLETE"
    INVALID = "INVALID"
    VERIFIED = "VERIFIED"
    STALE = "STALE"


class IdentityStatus(StrEnum):
    UNKNOWN = "UNKNOWN"
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    INCONCLUSIVE = "INCONCLUSIVE"


class PolicyResolutionStatus(StrEnum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"
    STALE = "STALE"


class CalculationStatus(StrEnum):
    NOT_CHECKED = "NOT_CHECKED"
    COMPLETE = "COMPLETE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    STALE = "STALE"


class DecisionReadiness(StrEnum):
    BLOCKED = "BLOCKED"
    READY = "READY"


class DecisionStatus(StrEnum):
    NONE = "NONE"
    CURRENT = "CURRENT"
    SUPERSEDED = "SUPERSEDED"


class DecisionOutcome(StrEnum):
    APPROVED = "APPROVED"
    LIMITED = "LIMITED"
    DENIED = "DENIED"


class EligibilityVerdict(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class EscalationStatus(StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    REQUIRED = "REQUIRED"
    OPEN = "OPEN"


class AuthorizationStatus(StrEnum):
    ISSUED = "ISSUED"
    CONSUMED = "CONSUMED"
    REVOKED = "REVOKED"


class FactField(StrEnum):
    AMOUNT_PAID = "amount_paid"
    SERVICE_DATE = "service_date"
    BENEFIT_CODE = "benefit_code"
    PURPOSE = "purpose"


class ReasonCode(StrEnum):
    IDENTITY_REQUIRED = "IDENTITY_REQUIRED"
    IDENTITY_MISMATCH = "IDENTITY_MISMATCH"
    MEMBER_INACTIVE = "MEMBER_INACTIVE"
    PRIMARY_REQUIRED = "PRIMARY_REQUIRED"
    SUPPORT_REQUIRED = "SUPPORT_REQUIRED"
    INVALID_DOCUMENT = "INVALID_DOCUMENT"
    FACTS_REQUIRED = "FACTS_REQUIRED"
    POLICY_UNRESOLVED = "POLICY_UNRESOLVED"
    PLAN_NOT_COVERED = "PLAN_NOT_COVERED"
    EXCLUDED_PURPOSE = "EXCLUDED_PURPOSE"
    HISTORY_INCOMPLETE = "HISTORY_INCOMPLETE"
    ALLOWANCE_EXHAUSTED = "ALLOWANCE_EXHAUSTED"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    ELIGIBLE = "ELIGIBLE"


class SafetyError(ValueError):
    """A controlled failure; callers must never translate it to approval."""


class NotReady(SafetyError):
    """The required current receipt chain does not exist."""


class StaleArtifact(SafetyError):
    """A receipt, authorization or command uses obsolete dependencies."""


class UntrustedArtifact(SafetyError):
    """An artifact was not issued by this trusted core."""
