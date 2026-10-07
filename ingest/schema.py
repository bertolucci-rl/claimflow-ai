"""Authored metadata, separate from text chunks and normalized P2 events."""

from datetime import date
from typing import Literal

from pydantic import Field

from app.documents.contracts import InputModel
from app.policy.models import ComponentInput, PolicyAction, SourceType


class Target(InputModel):
    policy_id: str
    section_id: str
    event_id: str


class EventSpec(InputModel):
    event_id: str = Field(pattern=r"^[A-Z0-9-]+$")
    section_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    rule_key: str = Field(min_length=1)
    action: PolicyAction
    effective_from: date
    effective_to: date | None = None
    plan: Literal["Sprout", "Canopy"] | None = None
    benefit: Literal["CF-LEARN", "CF-TOOL", "CF-ADAPT"] | None = None
    target: Target | None = None
    affected_components: tuple[str, ...]
    components: tuple[ComponentInput, ...] = ()


class DocumentMetadata(InputModel):
    schema_version: Literal["policy-document/v1"]
    document_id: str = Field(pattern=r"^[A-Z0-9-]+$")
    policy_id: str = Field(pattern=r"^[A-Z0-9-]+$")
    title: str = Field(min_length=1)
    version: str = Field(min_length=1)
    source_type: SourceType
    authority_level: Literal[0, 60, 100]
    issued_at: date
    effective_from: date
    effective_to: date | None = None
    synthetic: Literal[True]
    origin: Literal["independently-authored-public-p1-p3"]
    publication_intent: Literal["public-synthetic-review"]
    events: tuple[EventSpec, ...]
