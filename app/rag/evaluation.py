"""Section-level retrieval metrics, separate from claim/agent evaluation."""

import math
from pathlib import Path
from typing import Literal

from pydantic import Field

from app.documents.contracts import InputModel
from app.domain.types import SafetyError
from app.policy.models import SourceType
from app.policy.registry import PolicyRegistry
from app.rag.contracts import RetrievalEvidenceCandidate, RetrievalQuery, RetrievedChunk


class EvaluationCase(InputModel):
    query_id: str
    category: str
    query: RetrievalQuery
    relevant_policy_ids: tuple[str, ...]
    relevant_section_ids: tuple[str, ...] = Field(min_length=1)
    authoritative_requirements: tuple[str, ...]
    optional_supporting_evidence: tuple[str, ...] = ()
    closure_requirements: tuple[str, ...]


class EvaluationDataset(InputModel):
    schema_version: Literal["retrieval-eval/v1"]
    synthetic: Literal[True]
    origin: Literal["independently-authored-p3"]
    publication_intent: Literal["public-synthetic-review"]
    queries: tuple[EvaluationCase, ...]


def load_dataset(path: Path, registry: PolicyRegistry) -> EvaluationDataset:
    data = EvaluationDataset.model_validate_json(path.read_bytes())
    known = {c.section_ref: c.source_type for c in registry.chunks}
    if not data.queries or len({q.query_id for q in data.queries}) != len(data.queries):
        raise SafetyError("Empty dataset or duplicate query IDs")
    for q in data.queries:
        if len(set(q.relevant_section_ids)) != len(q.relevant_section_ids) or set(
            q.relevant_policy_ids
        ) != {s.split("/")[0] for s in q.relevant_section_ids}:
            raise SafetyError("Inconsistent relevance labels")
        for ref in (
            *q.relevant_section_ids,
            *q.authoritative_requirements,
            *q.optional_supporting_evidence,
            *q.closure_requirements,
        ):
            if ref not in known:
                raise SafetyError("Unknown gold section")
        if any(
            known[s] != SourceType.NORMATIVE
            for s in (*q.authoritative_requirements, *q.closure_requirements)
        ):
            raise SafetyError("Informational authority in ground truth")
    return data


def score(
    case: EvaluationCase, hits: tuple[RetrievedChunk, ...], registry: PolicyRegistry
) -> dict[str, float | None]:
    # Chunk duplicates never earn repeated section-level credit.
    ranked = list(dict.fromkeys(h.chunk.section_ref for h in hits))
    gold = set(case.relevant_section_ids)
    metrics: dict[str, float | None] = {
        f"recall@{k}": len(set(ranked[:k]) & gold) / len(gold) for k in (1, 3, 5)
    }
    metrics["mrr@5"] = next((1.0 / i for i, ref in enumerate(ranked[:5], 1) if ref in gold), 0.0)
    metrics["hit_rate@5"] = float(bool(set(ranked[:5]) & gold))
    dcg = sum(1 / math.log2(i + 1) for i, ref in enumerate(ranked[:5], 1) if ref in gold)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(5, len(gold)) + 1))
    metrics["ndcg@5"] = dcg / ideal
    valid = 0
    seeds: set[str] = set()
    for hit in hits:
        try:
            c = registry.validate_candidate(
                RetrievalEvidenceCandidate(corpus_fingerprint=registry.fingerprint, chunk=hit.chunk)
            )
            valid += 1
            if c.source_type == SourceType.NORMATIVE:
                seeds.add(c.section_ref)
        except SafetyError:
            continue
    metrics["provenance_coverage"] = valid / len(hits) if hits else 0.0
    required = set(case.authoritative_requirements)
    metrics["authoritative_evidence_recall@5"] = (
        len(seeds & required) / len(required) if required else None
    )
    closure = set(registry.closure(tuple(sorted(seeds))).included_sections)
    required_closure = set(case.closure_requirements)
    metrics["normative_closure_recall"] = (
        len(closure & required_closure) / len(required_closure) if required_closure else None
    )
    return metrics


def aggregate(rows: tuple[dict[str, float | None], ...]) -> dict[str, dict[str, float | int]]:
    if not rows:
        raise SafetyError("No measured queries")
    result = {}
    for key in rows[0]:
        values = [row[key] for row in rows if row[key] is not None]
        numbers = [v for v in values if v is not None]
        result[key] = {
            "mean": sum(numbers) / len(numbers) if numbers else 0.0,
            "eligible_queries": len(numbers),
        }
    return result
