"""Untrusted JSON -> stored validation evidence -> explicit domain reconciliation."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Protocol

from app.documents.contracts import MemberInput
from app.domain.context import ClaimHistory, ClaimScope, HistoryEntry
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.domain.types import ReasonCode, SafetyError
from app.integrations.contracts import (
    ExternalClaim,
    HistoryRequest,
    HistoryResponse,
    MemberRequest,
    MemberResponse,
    ReviewReason,
    ReviewRequest,
    ReviewResponse,
    ValidatedIntegrationEvidence,
)
from app.integrations.mcp import Operation
from app.integrations.reviews import correlation, normalized
from app.rag.codec import digest
from app.runtime.core import ClaimCore


class ToolClient(Protocol):
    revision: str

    def call(self, scope: ClaimScope, operation: Operation, request_json: str) -> str: ...


class IntegrationService:
    def __init__(self, core: ClaimCore, client: ToolClient) -> None:
        self.core, self.client = core, client
        self.revision = client.revision
        repo = core.repository
        with repo.transaction():
            old = repo._db.resources.get("integration/source-head")
            if old == self.revision:
                return
            if old is not None:
                for scope in tuple(s.scope for s in repo._db.claims.values()):
                    state = repo._claim(scope)
                    repo._material(state, replace(state, member=None), ("member", "history"))
                repo._publish(replace(repo._db, histories={}))
            repo._publish(
                replace(
                    repo._db,
                    resources={**repo._db.resources, "integration/source-head": self.revision},
                )
            )

    def refresh_member(
        self, scope: ClaimScope, as_of_date: date, expected_revision: int
    ) -> MemberResponse:
        state = self.core.repository.read(scope)
        self.core.repository.expect(state, expected_revision)
        request = MemberRequest(member_id=scope.member_id, as_of_date=as_of_date)
        evidence = self._call(scope, "get_member", request.model_dump_json())
        self._member(scope, evidence.evidence_id, expected_revision)
        return MemberResponse.model_validate_json(evidence.payload_json)

    def refresh_history(
        self,
        scope: ClaimScope,
        year: int,
        *,
        page_size: int = 2,
        expected_revision: int | None = None,
    ) -> ClaimHistory:
        state = self.core.repository.read(scope)
        if expected_revision is not None:
            self.core.repository.expect(state, expected_revision)
        cursor = None
        seen: set[str] = set()
        pages: list[str] = []
        for _ in range(100):
            request = HistoryRequest(
                member_id=scope.member_id, benefit_year=year, cursor=cursor, page_size=page_size
            )
            evidence = self._call(scope, "get_claim_history", request.model_dump_json())
            pages.append(evidence.evidence_id)
            response = HistoryResponse.model_validate_json(evidence.payload_json)
            cursor = response.next_cursor
            if cursor is None:
                return self._history(scope, tuple(pages), expected_revision)
            if cursor in seen:
                break
            seen.add(cursor)
        raise BoundaryFailure("HISTORY_PAGINATION_INVALID", FailureDisposition.NON_RETRYABLE)

    def _call(
        self, scope: ClaimScope, operation: Operation, request_json: str
    ) -> ValidatedIntegrationEvidence:
        raw = self.client.call(scope, operation, request_json)
        return self._validate(operation, request_json, raw, (scope.principal_id, scope.session_id))

    def _validate(
        self,
        operation: Operation,
        request_json: str,
        raw: str,
        owner: tuple[str, str],
    ) -> ValidatedIntegrationEvidence:
        if len(raw) > 1_000_000 or not all(owner):
            raise BoundaryFailure("MALFORMED_RESPONSE", FailureDisposition.NON_RETRYABLE)
        try:
            if operation == "get_member":
                request = MemberRequest.model_validate_json(request_json)
                response = MemberResponse.model_validate_json(raw)
                if (response.record is None) != (response.status == "NOT_FOUND"):
                    raise ValueError("Member status inconsistent")
                if response.record and response.record.member_id != request.member_id:
                    raise ValueError("Foreign member")
                if response.status in {"FOUND", "INACTIVE"}:
                    assert response.record is not None
                    m = response.record
                    if not m.display_name or m.plan is None or m.active_from is None:
                        raise ValueError("Incomplete successful member")
                    active = m.active_from <= request.as_of_date and (
                        m.active_to is None or request.as_of_date < m.active_to
                    )
                    if active != (response.status == "FOUND"):
                        raise ValueError("Wrong active status")
                provenance = response.provenance
                request_hash = digest(request)
                payload = response.model_dump_json()
            elif operation == "get_claim_history":
                history_request = HistoryRequest.model_validate_json(request_json)
                history = HistoryResponse.model_validate_json(raw)
                if (history.member_id, history.benefit_year) != (
                    history_request.member_id,
                    history_request.benefit_year,
                ):
                    raise ValueError("History scope mismatch")
                if history.complete and history.next_cursor is not None:
                    raise ValueError("False completeness")
                if len(history.entries) > history_request.page_size or (
                    history.next_cursor is not None and not history.entries
                ):
                    raise ValueError("Invalid history page size")
                if len({e.claim_id for e in history.entries}) != len(history.entries):
                    raise ValueError("Duplicate history")
                for entry in history.entries:
                    if entry.service_date.year != history.benefit_year:
                        raise ValueError("History year mismatch")
                    if entry.status in {"DENIED", "IN_REVIEW"} and Decimal(entry.reimbursed) != 0:
                        raise ValueError("Unconfirmed usage")
                provenance = history.provenance
                request_hash = digest(history_request)
                payload = history.model_dump_json()
            elif operation == "open_review_case":
                review_request = normalized(ReviewRequest.model_validate_json(request_json))
                review = ReviewResponse.model_validate_json(raw)
                if (
                    review.request != review_request
                    or review.correlation_key != correlation(review_request)
                    or review.protocol != "CF-REVIEW-" + review.correlation_key[:24]
                ):
                    raise ValueError("Review correlation mismatch")
                if (
                    review.created_at.tzinfo is None
                    or review.created_at != review.provenance.observed_at
                ):
                    raise ValueError("Invalid review timestamp")
                if (review_request.principal_id, review_request.session_id) != owner:
                    raise ValueError("Foreign review session")
                provenance = review.provenance
                request_hash = digest(review_request)
                payload = review.model_dump_json()
            else:
                raise ValueError("Unknown integration operation")
            expected = "review-store/v1" if operation == "open_review_case" else self.revision
            if (
                provenance.source_revision != expected
                or provenance.request_fingerprint != request_hash
                or provenance.observed_at.tzinfo is None
            ):
                raise ValueError("Stale or uncorrelated response")
        except ValueError as error:
            raise BoundaryFailure(
                "MALFORMED_OR_STALE_RESPONSE", FailureDisposition.NON_RETRYABLE
            ) from error
        evidence = ValidatedIntegrationEvidence(
            evidence_id="integration-" + digest((operation, request_hash, payload, owner)),
            operation=operation,
            request_json=request_json,
            payload_json=payload,
            source_revision=provenance.source_revision,
            principal_id=owner[0],
            session_id=owner[1],
        )
        repo = self.core.repository
        with repo.lock:
            if repo._db.resources.get("integration/source-head") != self.revision:
                raise BoundaryFailure("STALE_SOURCE_HEAD", FailureDisposition.RETRYABLE)
            repo._publish(
                replace(
                    repo._db,
                    resources={
                        **repo._db.resources,
                        evidence.evidence_id: evidence.model_dump_json(),
                    },
                )
            )
        return evidence

    def _get(
        self, scope: ClaimScope, evidence_id: str, operation: str
    ) -> ValidatedIntegrationEvidence:
        repo = self.core.repository
        raw = repo._db.resources.get(evidence_id)
        if raw is None:
            raise SafetyError("Integration evidence was not validated")
        evidence = ValidatedIntegrationEvidence.model_validate_json(raw)
        expected = "review-store/v1" if operation == "open_review_case" else self.revision
        if (
            evidence.operation != operation
            or evidence.source_revision != expected
            or (evidence.principal_id, evidence.session_id)
            != (scope.principal_id, scope.session_id)
            or repo._db.resources.get("integration/source-head") != self.revision
        ):
            raise SafetyError("Foreign or stale integration evidence")
        return evidence

    def _member(self, scope: ClaimScope, evidence_id: str, expected_revision: int) -> None:
        repo = self.core.repository
        with repo.lock:
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            evidence = self._get(scope, evidence_id, "get_member")
            request = MemberRequest.model_validate_json(evidence.request_json)
            if request.member_id != scope.member_id:
                raise SafetyError("Cannot rebind claim member")
            response = MemberResponse.model_validate_json(evidence.payload_json)
            m = response.record
            if response.status in {"NOT_FOUND", "PARTIAL"}:
                if state.member is not None:
                    repo._material(state, replace(state, member=None), ("member",))
                return
            assert m is not None and m.display_name and m.plan and m.active_from
            self.core.set_member(
                scope,
                MemberInput(
                    member_id=m.member_id,
                    name=m.display_name,
                    plan=m.plan,
                    active_from=m.active_from,
                    active_to=m.active_to,
                    version=evidence.source_revision,
                ),
                expected_revision,
            )

    def _history(
        self, scope: ClaimScope, evidence_ids: tuple[str, ...], expected_revision: int | None
    ) -> ClaimHistory:
        repo = self.core.repository
        with repo.lock:
            state = repo._claim(scope)
            if expected_revision is not None:
                repo.expect(state, expected_revision)
            pages = [self._get(scope, key, "get_claim_history") for key in evidence_ids]
            if not pages or len(set(evidence_ids)) != len(evidence_ids):
                raise SafetyError("Missing or duplicate history evidence")
            entries: list[ExternalClaim] = []
            cursor = None
            year = None
            last = None
            for index, page in enumerate(pages):
                request = HistoryRequest.model_validate_json(page.request_json)
                response = HistoryResponse.model_validate_json(page.payload_json)
                if (
                    request.cursor != cursor
                    or request.member_id != scope.member_id
                    or (year is not None and year != request.benefit_year)
                    or (index < len(pages) - 1 and response.next_cursor is None)
                ):
                    raise SafetyError("History pages are incomplete or mixed")
                year = request.benefit_year
                entries.extend(response.entries)
                cursor = response.next_cursor
                last = response
            if (
                last is None
                or not last.complete
                or cursor is not None
                or len({e.claim_id for e in entries}) != len(entries)
            ):
                raise BoundaryFailure("HISTORY_INCOMPLETE", FailureDisposition.RETRYABLE)
            assert year is not None
            history = ClaimHistory(
                scope.member_id,
                year,
                self.revision,
                tuple(
                    HistoryEntry(
                        e.claim_id,
                        e.service_date,
                        Decimal(e.reimbursed),
                        "REVERSED" if e.status == "REVERSED" else "SETTLED",
                    )
                    for e in sorted(entries, key=lambda e: e.claim_id)
                    if e.status in {"APPROVED", "SETTLED", "REVERSED"}
                ),
                True,
            )
            previous = repo._db.histories.get((scope.member_id, year))
            if previous is not None and previous.version == self.revision and previous != history:
                raise BoundaryFailure("HISTORY_VERSION_CONFLICT", FailureDisposition.NON_RETRYABLE)
            repo.update_history(history)
            return history

    def open_review(
        self, scope: ClaimScope, reason: ReviewReason, expected_revision: int
    ) -> ReviewResponse:
        repo = self.core.repository
        with repo.lock:
            state = repo.read(scope)
            repo.expect(state, expected_revision)
            if repo._db.resources.get("integration/source-head") != self.revision:
                raise BoundaryFailure("STALE_SOURCE_HEAD", FailureDisposition.RETRYABLE)
            assessment = state.verification
            required = {
                "HUMAN_REVIEW": ReasonCode.HUMAN_REVIEW,
                "POLICY_GAP": ReasonCode.POLICY_UNRESOLVED,
            }
            if reason in required and (
                assessment is None or required[reason] not in assessment.reasons
            ):
                raise SafetyError("Review reason requires a current assessment")
            evidence_refs = (assessment.header.receipt_id,) if assessment else ()
            request = ReviewRequest(
                principal_id=scope.principal_id,
                session_id=scope.session_id,
                claim_id=scope.claim_id,
                member_id=scope.member_id,
                revision=expected_revision,
                reason_codes=(reason,),
                evidence_refs=evidence_refs,
                idempotency_key=digest((scope, expected_revision, reason)),
            )
            key = "review-request/" + request.idempotency_key
            saved = repo._db.resources.get(key)
            if saved is None:
                saved = request.model_dump_json()
                repo._publish(replace(repo._db, resources={**repo._db.resources, key: saved}))
        try:
            evidence = self._call(scope, "open_review_case", saved)
        except BoundaryFailure as error:
            if error.code in {"MALFORMED_RESPONSE", "MALFORMED_OR_STALE_RESPONSE", "MCP_TIMEOUT"}:
                raise BoundaryFailure(
                    "UNKNOWN_WRITE_OUTCOME", FailureDisposition.RETRYABLE
                ) from error
            raise
        return self._confirm_review(scope, evidence.evidence_id)

    def _confirm_review(self, scope: ClaimScope, evidence_id: str) -> ReviewResponse:
        repo = self.core.repository
        with repo.lock:
            state = repo._claim(scope)
            evidence = self._get(scope, evidence_id, "open_review_case")
            review = ReviewResponse.model_validate_json(evidence.payload_json)
            if (review.request.claim_id, review.request.member_id, review.request.revision) != (
                scope.claim_id,
                scope.member_id,
                state.evidence_revision,
            ):
                raise SafetyError("Review response does not match current claim revision")
            key = "review/" + review.correlation_key
            request_key = "review-request/" + review.request.idempotency_key
            saved = repo._db.resources.get(request_key)
            if (
                saved is None
                or normalized(ReviewRequest.model_validate_json(saved)) != review.request
            ):
                raise SafetyError("Review was not requested for this claim")
            repo._publish(
                replace(
                    repo._db,
                    resources={
                        **repo._db.resources,
                        key: review.model_dump_json(),
                    },
                )
            )
            return review

    def confirmed_review(self, scope: ClaimScope, reason: ReviewReason) -> str | None:
        repo = self.core.repository
        with repo.lock:
            state = repo.read(scope)
            key = digest((scope, state.evidence_revision, reason))
            raw = repo._db.resources.get("review-request/" + key)
            if raw is None:
                return None
            request = ReviewRequest.model_validate_json(raw)
            confirmed = repo._db.resources.get("review/" + correlation(request))
            return ReviewResponse.model_validate_json(confirmed).protocol if confirmed else None
