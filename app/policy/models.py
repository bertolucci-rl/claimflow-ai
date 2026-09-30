"""Structured normative events independent of prose and retrieval ranking."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from pydantic import Field

from app.documents.contracts import InputModel
from app.domain.types import PolicyResolutionStatus, SafetyError


class PolicyAction(StrEnum):
    BASE = "BASE"
    AMEND = "AMEND"
    PARTIAL_AMEND = "PARTIAL_AMEND"
    REPLACE = "REPLACE"
    REVOKE = "REVOKE"
    RESTORE = "RESTORE"


class SourceType(StrEnum):
    NORMATIVE = "NORMATIVE"
    INFORMATIONAL = "INFORMATIONAL"


class ComponentInput(InputModel):
    key: str = Field(min_length=1)
    value: str | tuple[str, ...]


class PolicyEventInput(InputModel):
    event_id: str = Field(min_length=1)
    policy_id: str = Field(min_length=1)
    section_id: str = Field(min_length=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rule_key: str = Field(min_length=1)
    authority: int = Field(ge=0)
    source_type: SourceType
    action: PolicyAction
    effective_from: date
    effective_to: date | None = None
    published_at: date
    plan: str | None = None
    benefit: str | None = None
    target: str | None = None
    components: tuple[ComponentInput, ...] = ()


class PolicyCorpusInput(InputModel):
    corpus_version: str = Field(min_length=1)
    synthetic: bool
    events: tuple[PolicyEventInput, ...]


@dataclass(frozen=True, slots=True)
class Provenance:
    event_id: str
    policy_id: str
    section_id: str
    source_sha256: str


@dataclass(frozen=True, slots=True)
class PolicyComponent:
    key: str
    value: str | tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PolicyEvent:
    provenance: Provenance
    rule_key: str
    authority: int
    source_type: SourceType
    action: PolicyAction
    effective_from: date
    effective_to: date | None
    published_at: date
    plan: str | None
    benefit: str | None
    target: str | None
    components: tuple[PolicyComponent, ...]

    @property
    def event_id(self) -> str:
        return self.provenance.event_id


@dataclass(frozen=True, slots=True)
class PolicyCorpus:
    version: str
    events: tuple[PolicyEvent, ...]


@dataclass(frozen=True, slots=True)
class PolicyContext:
    service_date: date
    plan: str
    benefit: str


@dataclass(frozen=True, slots=True)
class ResolvedComponent:
    key: str
    value: str | tuple[str, ...]
    effective_event: str
    provenance: tuple[Provenance, ...]


@dataclass(frozen=True, slots=True)
class EventDisposition:
    event_id: str
    component: str
    reason: str


@dataclass(frozen=True, slots=True)
class PolicyResolution:
    context: PolicyContext
    corpus_version: str
    status: PolicyResolutionStatus
    components: tuple[ResolvedComponent, ...]
    transformations: tuple[EventDisposition, ...]
    discarded: tuple[EventDisposition, ...]
    missing: tuple[str, ...]
    conflicts: tuple[str, ...]

    def value(self, key: str) -> str | tuple[str, ...]:
        hits = [c.value for c in self.components if c.key == key]
        if len(hits) != 1:
            raise SafetyError(f"Unresolved policy component: {key}")
        return hits[0]

    def text(self, key: str) -> str:
        value = self.value(key)
        if not isinstance(value, str):
            raise SafetyError("Policy component is not scalar")
        return value

    def items(self, key: str) -> tuple[str, ...]:
        value = self.value(key)
        if not isinstance(value, tuple):
            raise SafetyError("Policy component is not a sequence")
        return value
