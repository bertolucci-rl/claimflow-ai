"""Locally owned synthetic provider. Explicit faults never masquerade as data."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from app.domain.failures import BoundaryFailure, FailureDisposition
from app.integrations.contracts import (
    HistoryRequest,
    HistoryResponse,
    MemberRequest,
    MemberResponse,
    Provenance,
    SyntheticDataset,
)
from app.rag.codec import digest, text_hash


class SyntheticProvider:
    def __init__(
        self, path: Path, fault: Literal["none", "timeout", "unavailable", "partial"] = "none"
    ) -> None:
        raw = path.read_text(encoding="utf-8")
        self.data = SyntheticDataset.model_validate_json(raw)
        self.revision = text_hash(raw)
        self.fault = fault
        if len({m.member_id for m in self.data.members}) != len(self.data.members):
            raise ValueError("Duplicate member")
        history_keys = {(h.member_id, h.benefit_year) for h in self.data.histories}
        if len(history_keys) != len(self.data.histories):
            raise ValueError("Duplicate member-year history")
        for fixture in self.data.histories:
            if (
                (not fixture.available and (fixture.complete or fixture.entries))
                or len({e.claim_id for e in fixture.entries}) != len(fixture.entries)
                or any(e.service_date.year != fixture.benefit_year for e in fixture.entries)
            ):
                raise ValueError("Invalid synthetic history fixture")

    def _check(self) -> None:
        if self.fault in {"timeout", "unavailable"}:
            raise BoundaryFailure("MCP_" + self.fault.upper(), FailureDisposition.RETRYABLE)

    def get_member(self, request: MemberRequest) -> MemberResponse:
        request = MemberRequest.model_validate(request.model_dump())
        self._check()
        record = next((m for m in self.data.members if m.member_id == request.member_id), None)
        status: Literal["FOUND", "NOT_FOUND", "PARTIAL", "INACTIVE"] = "NOT_FOUND"
        if record is not None:
            status = (
                "PARTIAL"
                if not record.display_name or record.plan is None or record.active_from is None
                else "INACTIVE"
                if request.as_of_date < record.active_from
                or (record.active_to is not None and request.as_of_date >= record.active_to)
                else "FOUND"
            )
        return MemberResponse(
            status=status,
            record=record,
            provenance=Provenance(
                source_revision=self.revision,
                observed_at=datetime.now(UTC),
                request_fingerprint=digest(request),
            ),
        )

    def get_claim_history(self, request: HistoryRequest) -> HistoryResponse:
        request = HistoryRequest.model_validate(request.model_dump())
        self._check()
        fixture = next(
            (
                h
                for h in self.data.histories
                if (h.member_id, h.benefit_year) == (request.member_id, request.benefit_year)
            ),
            None,
        )
        if fixture is None:
            raise BoundaryFailure("HISTORY_NOT_FOUND", FailureDisposition.USER_ACTION_REQUIRED)
        if not fixture.available:
            raise BoundaryFailure("MCP_UNAVAILABLE", FailureDisposition.RETRYABLE)
        offset = 0
        prefix = digest((self.revision, request.member_id, request.benefit_year)) + ":"
        if request.cursor is not None:
            if not request.cursor.startswith(prefix) or not request.cursor[len(prefix) :].isdigit():
                raise BoundaryFailure("STALE_CURSOR", FailureDisposition.NON_RETRYABLE)
            offset = int(request.cursor[len(prefix) :])
            if offset >= len(fixture.entries):
                raise BoundaryFailure("INVALID_CURSOR", FailureDisposition.NON_RETRYABLE)
        entries = fixture.entries[offset : offset + request.page_size]
        end = offset + len(entries)
        next_cursor = prefix + str(end) if end < len(fixture.entries) else None
        return HistoryResponse(
            member_id=request.member_id,
            benefit_year=request.benefit_year,
            currency="XCU",
            entries=entries,
            complete=fixture.complete and self.fault != "partial" and next_cursor is None,
            next_cursor=next_cursor,
            provenance=Provenance(
                source_revision=self.revision,
                observed_at=datetime.now(UTC),
                request_fingerprint=digest(request),
            ),
        )
