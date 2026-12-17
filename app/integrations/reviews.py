"""Durable semantic idempotency; lost responses retry the same operation."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from app.domain.failures import (
    BoundaryFailure,
    CorruptRecord,
    FailureDisposition,
    PersistenceUnavailable,
    TransactionConflict,
)
from app.integrations.contracts import Provenance, ReviewRequest, ReviewResponse
from app.rag.codec import digest


def normalized(request: ReviewRequest) -> ReviewRequest:
    request = ReviewRequest.model_validate(request.model_dump())
    return request.model_copy(
        update={
            "reason_codes": tuple(sorted(set(request.reason_codes))),
            "evidence_refs": tuple(sorted(set(request.evidence_refs))),
        }
    )


def correlation(request: ReviewRequest) -> str:
    return digest(
        (
            request.principal_id,
            request.session_id,
            request.claim_id,
            request.member_id,
            request.revision,
            request.reason_codes,
        )
    )


def request_digest(request: ReviewRequest) -> str:
    data = request.model_dump(mode="json", exclude={"idempotency_key"})
    return digest(data)


class ReviewStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        try:
            with closing(self._connection()) as connection, connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS cases (correlation TEXT PRIMARY KEY,payload TEXT NOT NULL)"
                )
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS requests (key TEXT PRIMARY KEY,correlation TEXT NOT NULL)"
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error

    def _connection(self) -> sqlite3.Connection:
        try:
            return sqlite3.connect(self.path, timeout=5.0)
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error

    def open(self, request: ReviewRequest, *, lose_response: bool = False) -> ReviewResponse:
        request = normalized(request)
        key = correlation(request)
        request_key = digest((request.principal_id, request.session_id, request.idempotency_key))
        connection = self._connection()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                previous = connection.execute(
                    "SELECT correlation FROM requests WHERE key=?", (request_key,)
                ).fetchone()
                if previous and previous[0] != key:
                    raise BoundaryFailure("IDEMPOTENCY_CONFLICT", FailureDisposition.NON_RETRYABLE)
                row = connection.execute(
                    "SELECT payload FROM cases WHERE correlation=?", (key,)
                ).fetchone()
                if row:
                    original = ReviewResponse.model_validate_json(row[0])
                    if (
                        original.correlation_key != key
                        or correlation(original.request) != key
                        or original.protocol != "CF-REVIEW-" + key[:24]
                        or original.provenance.request_fingerprint != digest(original.request)
                    ):
                        raise CorruptRecord()
                    if request_digest(original.request) != request_digest(request):
                        raise BoundaryFailure(
                            "IDEMPOTENCY_CONFLICT", FailureDisposition.NON_RETRYABLE
                        )
                    # The protocol/time remain the original; response correlation binds this retry.
                    response = original.model_copy(
                        update={
                            "request": request,
                            "provenance": original.provenance.model_copy(
                                update={"request_fingerprint": digest(request)}
                            ),
                        }
                    )
                else:
                    now = datetime.now(UTC)
                    response = ReviewResponse(
                        protocol="CF-REVIEW-" + key[:24],
                        status="OPEN",
                        correlation_key=key,
                        request=request,
                        created_at=now,
                        provenance=Provenance(
                            source_revision="review-store/v1",
                            observed_at=now,
                            request_fingerprint=digest(request),
                        ),
                    )
                    connection.execute(
                        "INSERT INTO cases VALUES(?,?)", (key, response.model_dump_json())
                    )
                connection.execute("INSERT OR IGNORE INTO requests VALUES(?,?)", (request_key, key))
        except ValidationError as error:
            raise CorruptRecord() from error
        except sqlite3.OperationalError as error:
            if "locked" in str(error) or "busy" in str(error):
                raise TransactionConflict() from error
            raise PersistenceUnavailable() from error
        except sqlite3.Error as error:
            raise PersistenceUnavailable() from error
        finally:
            connection.close()
        if lose_response:
            raise BoundaryFailure("UNKNOWN_WRITE_OUTCOME", FailureDisposition.RETRYABLE)
        return response
