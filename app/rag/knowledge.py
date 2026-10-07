"""Read-only evidence assembly. No claim repository, generator or decision capability."""

from dataclasses import dataclass

from app.domain.types import SafetyError
from app.policy.models import PolicyContext, PolicyResolution, SourceType
from app.policy.registry import AuthoritativePolicyEvidence, PolicyRegistry
from app.rag.codec import text_hash
from app.rag.contracts import (
    RetrievalEvidenceCandidate,
    RetrievalQuery,
    RetrievalResult,
    RetrievedChunk,
)


@dataclass(frozen=True)
class KnowledgeEvidenceBundle:
    query: RetrievalQuery
    retrieved_evidence: RetrievalResult
    authoritative_evidence: AuthoritativePolicyEvidence
    informational_evidence: tuple[RetrievedChunk, ...]
    temporal_context: PolicyContext | None
    resolution: PolicyResolution | None
    unresolved_ambiguity: tuple[str, ...]
    mandatory_registry_sections: tuple[str, ...]

    def safe_trace(self) -> dict[str, object]:
        return {
            **self.retrieved_evidence.trace.safe_summary(),
            "closure_fingerprint": self.authoritative_evidence.closure.closure_fingerprint,
            "closure_sections": self.authoritative_evidence.closure.included_sections,
            "reconciled_sections": self.authoritative_evidence.reconciled_sections,
            "mandatory_registry_sections": self.mandatory_registry_sections,
            "resolution_status": self.resolution.status.value if self.resolution else None,
            "unresolved_ambiguity": self.unresolved_ambiguity,
        }


def assemble(
    query: RetrievalQuery, result: RetrievalResult, registry: PolicyRegistry
) -> KnowledgeEvidenceBundle:
    query = RetrievalQuery.model_validate(query.model_dump())
    if (
        result.trace.query_fingerprint != text_hash(query.text)
        or result.trace.corpus_fingerprint != registry.fingerprint
    ):
        raise SafetyError("Retrieval trace belongs to another query or registry snapshot")
    candidates = tuple(
        RetrievalEvidenceCandidate(
            corpus_fingerprint=result.trace.corpus_fingerprint, chunk=h.chunk
        )
        for h in result.hits
    )
    evidence = registry.reconcile(candidates)
    informational = tuple(h for h in result.hits if h.chunk.source_type == SourceType.INFORMATIONAL)
    ambiguity: list[str] = []
    context = None
    resolution = None
    mandatory: tuple[str, ...] = ()
    if not result.hits:
        ambiguity.append("NO_RETRIEVED_EVIDENCE")
    if not evidence.reconciled_sections:
        ambiguity.append("NO_RETRIEVED_AUTHORITATIVE_SEED")
    if query.reference_date is None or query.plan is None or query.benefit is None:
        ambiguity.append("EXPLICIT_DATE_PLAN_BENEFIT_REQUIRED")
    else:
        context = PolicyContext(query.reference_date, query.plan, query.benefit)
        resolution = registry.resolve(evidence, context)
        mandatory = tuple(
            sorted(
                {
                    p.policy_id + "/" + p.section_id
                    for c in resolution.components
                    for p in c.provenance
                }
            )
        )
        ambiguity.extend("MISSING_COMPONENT:" + c for c in resolution.missing)
        ambiguity.extend("CONFLICT:" + c for c in resolution.conflicts)
    return KnowledgeEvidenceBundle(
        query, result, evidence, informational, context, resolution, tuple(ambiguity), mandatory
    )
