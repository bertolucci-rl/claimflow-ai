"""Small turn and model contracts. Model results carry proposals only."""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from app.documents.contracts import InputModel
from app.domain.types import DecisionOutcome, FactField

Plan = Literal["Sprout", "Canopy"]
Benefit = Literal["CF-LEARN", "CF-TOOL", "CF-ADAPT"]
Topic = Literal["documents", "copay", "limits", "coverage", "overview"]


class Intent(StrEnum):
    START = "start"
    IDENTIFY = "identify"
    ATTACH = "attach"
    SUPPORT = "support"
    CONTINUE = "continue"
    KNOWLEDGE = "knowledge"
    CONTEXTUAL_POLICY = "contextual_policy"
    AMOUNT = "amount"
    EXPLAIN_AMOUNT = "explain_amount"
    PENDING = "pending"
    CORRECTION = "correction"
    REVIEW_STATUS = "review_status"
    OUTSIDE = "outside"
    FOREIGN = "foreign"
    CLARIFY = "clarify"


class TurnInput(InputModel):
    message: str = Field(default="", max_length=2000)
    attachments: tuple[bytes, ...] = Field(default=(), max_length=4)
    confirm_member: bool = False
    continue_claim: bool = False
    replace_primary: bool = False

    @model_validator(mode="after")
    def check_envelope(self) -> "TurnInput":
        if self.replace_primary and len(self.attachments) != 1:
            raise ValueError("Select one replacement primary document")
        if not (
            self.message.strip() or self.attachments or self.confirm_member or self.continue_claim
        ):
            raise ValueError("Turn requires a message, document or member confirmation")
        return self


class IntentProposal(InputModel):
    intent: Intent


class PolicyQuestion(InputModel):
    topic: Topic = "overview"
    reference_date: date | None = None
    plan: Plan | None = None
    benefit: Benefit | None = None


class ExtractedField(InputModel):
    field: FactField
    text: str = Field(min_length=1, max_length=256)
    page: int = Field(ge=1)


class DocumentCandidates(InputModel):
    fields: tuple[ExtractedField, ...] = Field(max_length=4)


class AnswerDraft(InputModel):
    blocks: tuple[str, ...] = Field(min_length=1, max_length=8)


class TurnMemory(InputModel):
    version: int = Field(default=0, ge=0)
    last_intent: Intent | None = None
    policy_question: PolicyQuestion | None = None
    pending_notice: str | None = None
    pending_revision: int | None = None


@dataclass(frozen=True, slots=True)
class Stage:
    node: str
    next_node: str
    latency_ms: float
    revision_before: int
    revision_after: int
    workflow_after: int
    invalidated: tuple[str, ...]
    reasons: tuple[str, ...]
    evidence_refs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ModelCall:
    operation: str
    provider: str
    latency_ms: float
    outcome: str
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class TurnTrace:
    stages: list[Stage] = field(default_factory=list)
    model_calls: list[ModelCall] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class TurnResult:
    turn_id: str
    intent: Intent
    message: str
    citations: tuple[str, ...] = ()
    outcome: DecisionOutcome | None = None
    amount: str | None = None
    review_ref: str | None = None
    trace: tuple[Stage, ...] = ()
    model_calls: tuple[ModelCall, ...] = ()
    publication_revision: int | None = None
    publication_workflow: int | None = None
