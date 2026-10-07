"""Retrieval artifacts are proposals, never claim facts or decision receipts."""

from datetime import date
from typing import Literal

from pydantic import Field, field_validator

from app.documents.contracts import InputModel
from app.policy.models import SourceType


class RetrievalQuery(InputModel):
    text: str = Field(min_length=1, max_length=2048)
    top_k: int = Field(default=5, ge=1, le=100)
    reference_date: date | None = None
    plan: Literal["Sprout", "Canopy"] | None = None
    benefit: Literal["CF-LEARN", "CF-TOOL", "CF-ADAPT"] | None = None

    @field_validator("text")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Query must contain visible text")
        return value


class EventPeriod(InputModel):
    event_id: str
    effective_from: date
    effective_to: date | None


class Chunk(InputModel):
    document_id: str
    policy_id: str
    section_id: str
    chunk_id: str
    text: str
    source_type: SourceType
    authority_level: int
    issued_at: date
    effective_from: date
    effective_to: date | None
    source_path: str
    document_fingerprint: str
    section_fingerprint: str
    fingerprint: str
    event_ids: tuple[str, ...]
    event_periods: tuple[EventPeriod, ...]
    component_ids: tuple[str, ...]

    @property
    def section_ref(self) -> str:
        return self.policy_id + "/" + self.section_id


class RetrievedChunk(InputModel):
    chunk: Chunk
    method: Literal["bm25", "dense", "hybrid"]
    raw_score: float = Field(allow_inf_nan=False)
    rank: int = Field(ge=1)


class FusionContribution(InputModel):
    chunk_id: str
    sparse_rank: int | None
    dense_rank: int | None
    sparse_contribution: float
    dense_contribution: float


class RetrievalTrace(InputModel):
    query_fingerprint: str
    corpus_fingerprint: str
    sparse: tuple[RetrievedChunk, ...] = ()
    dense: tuple[RetrievedChunk, ...] = ()
    fusion: tuple[FusionContribution, ...] = ()
    rrf_constant: int = 60

    def safe_summary(self) -> dict[str, object]:
        # Deliberately omit text and query hash (dictionary attacks on short queries).
        return {
            "corpus_fingerprint": self.corpus_fingerprint,
            "sparse_ids": [h.chunk.chunk_id for h in self.sparse],
            "dense_ids": [h.chunk.chunk_id for h in self.dense],
            "fusion": [c.model_dump() for c in self.fusion],
        }


class RetrievalResult(InputModel):
    hits: tuple[RetrievedChunk, ...]
    trace: RetrievalTrace


class RetrievalEvidenceCandidate(InputModel):
    corpus_fingerprint: str
    chunk: Chunk
