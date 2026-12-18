"""HTTP envelopes and explicit public projections. Domain objects never cross HTTP."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.conversation.contracts import Intent
from app.documents.contracts import InputModel
from app.documents.lifecycle import DocumentRole, DocumentType
from app.domain.types import DecisionOutcome, EligibilityVerdict, FactField, IdentityStatus

DOCUMENT_LIMIT = 65_536
MESSAGE_LIMIT = 2_000


class Health(InputModel):
    status: Literal["ok"] = "ok"


class Ready(InputModel):
    status: Literal["ready", "unavailable"]
    mode: Literal["offline", "real"]
    retrieval: Literal["fixture", "minilm"]


class CreateSession(InputModel):
    member_id: str = Field(pattern=r"^CF-MEMBER-[A-Z]+$", max_length=80)


class MessageInput(InputModel):
    message: str = Field(default="", max_length=MESSAGE_LIMIT)
    confirm_member: bool = False
    continue_claim: bool = False

    @model_validator(mode="after")
    def has_action(self) -> "MessageInput":
        if not (self.message.strip() or self.confirm_member or self.continue_claim):
            raise ValueError("A message or action is required")
        return self


class SessionSummary(InputModel):
    session_id: str
    member_id: str
    created_at: datetime
    revision: int


class SessionList(InputModel):
    sessions: tuple[SessionSummary, ...]


class PublicFact(InputModel):
    field: FactField
    value: str


class PublicDocument(InputModel):
    document_id: str
    role: DocumentRole
    kind: DocumentType
    lifecycle: Literal["UNBOUND", "BOUND", "STALE"]
    identity: IdentityStatus
    candidate_fields: tuple[FactField, ...]
    verified_fields: tuple[FactField, ...]
    supports: str | None


class PublicSource(InputModel):
    policy_id: str
    section_id: str
    event_id: str


class PublicComponent(InputModel):
    key: str
    value: str | tuple[str, ...]
    sources: tuple[PublicSource, ...]


class PublicPolicy(InputModel):
    status: str
    reference_date: date
    plan: str
    benefit: str
    components: tuple[PublicComponent, ...]


class PublicAssessment(InputModel):
    status: str
    verdict: EligibilityVerdict | None
    reasons: tuple[str, ...]


class PublicDecision(InputModel):
    outcome: DecisionOutcome
    amount: str | None
    currency: str


class PublicCalculation(InputModel):
    eligible_amount: str
    copay_reduction: str
    allowance_before: str
    final_amount: str
    currency: str


class PublicTurn(InputModel):
    turn_id: str
    request: str
    answer: str
    intent: Intent
    citations: tuple[str, ...]
    revision: int
    stale: bool = False


class SessionView(SessionSummary):
    member_confirmed: bool
    decision: PublicDecision | None
    assessment: PublicAssessment | None
    calculation: PublicCalculation | None
    documents: tuple[PublicDocument, ...]
    facts: tuple[PublicFact, ...]
    policy: PublicPolicy | None
    review_ref: str | None
    superseded_decisions: int
    messages: tuple[PublicTurn, ...]


class TurnResponse(InputModel):
    session: SessionView
    turn: PublicTurn


class TraceStage(InputModel):
    node: str
    next_node: str
    latency_ms: float
    revision_before: int
    revision_after: int
    workflow_after: int
    reasons: tuple[str, ...]
    invalidated: tuple[str, ...]


class TraceModelCall(InputModel):
    operation: str
    provider: str
    latency_ms: float
    outcome: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class TraceMCPCall(InputModel):
    operation: str
    outcome: str
    latency_ms: float


class PublicTrace(InputModel):
    turn_id: str
    revision: int
    elapsed_ms: float
    stages: tuple[TraceStage, ...]
    model_calls: tuple[TraceModelCall, ...]
    mcp_calls: tuple[TraceMCPCall, ...]


class TraceResponse(InputModel):
    turns: tuple[PublicTrace, ...]
