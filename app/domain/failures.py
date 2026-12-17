"""Controlled failure categories; absence and outages never become negative facts."""

from enum import StrEnum

from app.domain.types import SafetyError


class FailureDisposition(StrEnum):
    RETRYABLE = "RETRYABLE"
    NON_RETRYABLE = "NON_RETRYABLE"
    USER_ACTION_REQUIRED = "USER_ACTION_REQUIRED"
    ESCALATION_REQUIRED = "ESCALATION_REQUIRED"


class BoundaryFailure(SafetyError):
    def __init__(self, code: str, disposition: FailureDisposition) -> None:
        super().__init__(code)
        self.code = code
        self.disposition = disposition


class PersistenceUnavailable(BoundaryFailure):
    def __init__(self) -> None:
        super().__init__("PERSISTENCE_UNAVAILABLE", FailureDisposition.RETRYABLE)


class CorruptRecord(BoundaryFailure):
    def __init__(self) -> None:
        super().__init__("CORRUPT_STORED_RECORD", FailureDisposition.ESCALATION_REQUIRED)


class TransactionConflict(BoundaryFailure):
    def __init__(self) -> None:
        super().__init__("TRANSACTION_CONFLICT", FailureDisposition.RETRYABLE)
