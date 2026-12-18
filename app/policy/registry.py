"""Validated authoritative registry. Retrieval indices are never its source of truth."""

from dataclasses import dataclass
from datetime import date
from weakref import WeakValueDictionary

from app.domain.types import PolicyResolutionStatus, SafetyError
from app.policy.models import (
    PolicyAction,
    PolicyContext,
    PolicyCorpus,
    PolicyResolution,
    SourceType,
)
from app.policy.resolver import REQUIRED_COMPONENTS, resolve
from app.rag.codec import digest
from app.rag.contracts import Chunk, RetrievalEvidenceCandidate
from ingest.chunking import chunk_documents
from ingest.normalize import corpus_fingerprint, normalize
from ingest.parser import ParsedDocument


@dataclass(frozen=True)
class Relationship:
    source_event: str
    target_event: str
    action: PolicyAction
    source_section: str
    target_section: str
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True)
class NormativeClosureReceipt:
    seed_evidence: tuple[str, ...]
    traversed_relationships: tuple[Relationship, ...]
    included_policies: tuple[str, ...]
    included_sections: tuple[str, ...]
    provenance: tuple[tuple[str, str], ...]
    effective_metadata: tuple[tuple[str, date, date | None], ...]
    corpus_fingerprint: str
    closure_fingerprint: str


@dataclass(frozen=True)
class AuthoritativePolicyEvidence:
    corpus_fingerprint: str
    reconciled_sections: tuple[str, ...]
    closure: NormativeClosureReceipt
    fingerprint: str


class PolicyRegistry:
    def __init__(self, documents: tuple[ParsedDocument, ...]) -> None:
        self.documents = documents
        self.corpus = normalize(documents)
        self.fingerprint = corpus_fingerprint(documents)
        self.chunks = chunk_documents(documents)
        self._chunks = {c.chunk_id: c for c in self.chunks}
        self._issued: WeakValueDictionary[int, AuthoritativePolicyEvidence] = WeakValueDictionary()
        self.relationships = self._validate()

    def _validate(self) -> tuple[Relationship, ...]:
        if not self.documents or len({d.metadata.policy_id for d in self.documents}) != len(
            self.documents
        ):
            raise SafetyError("Empty or duplicate registry")
        events = {e.event_id: e for e in self.corpus.events}
        if len(events) != len(self.corpus.events):
            raise SafetyError("Duplicate event")
        relations: list[Relationship] = []
        for d in self.documents:
            for e in d.metadata.events:
                if e.effective_from < d.metadata.effective_from or (
                    d.metadata.effective_to is not None
                    and (e.effective_to is None or e.effective_to > d.metadata.effective_to)
                ):
                    raise SafetyError("Event outside document period")
                components = {c.key for c in e.components}
                if e.action not in {PolicyAction.REVOKE, PolicyAction.RESTORE} and (
                    set(e.affected_components) != components
                ):
                    raise SafetyError("Affected components mismatch")
                if not e.target:
                    continue  # P2 validation below checks action/target compatibility.
                target = events.get(e.target.event_id)
                if target is None or (
                    target.provenance.policy_id,
                    target.provenance.section_id,
                ) != (e.target.policy_id, e.target.section_id):
                    raise SafetyError("Broken policy/section/event target")
                relations.append(
                    Relationship(
                        e.event_id,
                        target.event_id,
                        e.action,
                        d.metadata.policy_id + "/" + e.section_id,
                        e.target.policy_id + "/" + e.target.section_id,
                        e.effective_from,
                        e.effective_to,
                    )
                )

        # Detect directed cycles before fixed-point expansion, including malformed restores.
        def ancestors(key: str) -> set[str]:
            visited: set[str] = set()
            current: str | None = key
            while current is not None:
                if current in visited or current not in events:
                    raise SafetyError("Cycle or missing registry target")
                visited.add(current)
                current = events[current].target
            return visited

        lineage = {key: ancestors(key) for key in events}
        for d in self.documents:
            for e in d.metadata.events:
                if e.action == PolicyAction.AMEND and e.target is not None:
                    target_keys = {
                        c.key for key in lineage[e.target.event_id] for c in events[key].components
                    }
                    if {c.key for c in e.components} != target_keys:
                        raise SafetyError("Full AMEND must restate the complete named rule scope")
                if e.action in {PolicyAction.REVOKE, PolicyAction.RESTORE}:
                    base_keys = {
                        c.key for key in lineage[e.event_id] for c in events[key].components
                    }
                    if set(e.affected_components) != base_keys:
                        raise SafetyError("Transformation affected scope mismatch")
                if e.action == PolicyAction.RESTORE and not any(
                    r.action == PolicyAction.REVOKE
                    and e.target is not None
                    and e.target.event_id in lineage[r.event_id]
                    and r.effective_from < e.effective_from
                    and r.rule_key == e.rule_key
                    and r.plan == e.plan
                    and r.benefit == e.benefit
                    for r in self.corpus.events
                ):
                    raise SafetyError("Restore requires a prior compatible revocation chain")

        # Finite domain: status can change only at these interval boundaries.
        boundaries = {e.effective_from for e in self.corpus.events}
        boundaries.update(e.effective_to for e in self.corpus.events if e.effective_to)
        keys = tuple(sorted({c.key for e in self.corpus.events for c in e.components}))
        for when in sorted(boundaries):
            for plan in ("Sprout", "Canopy"):
                for benefit in ("CF-LEARN", "CF-TOOL", "CF-ADAPT"):
                    result = resolve(self.corpus, PolicyContext(when, plan, benefit), keys)
                    if result.status in {
                        PolicyResolutionStatus.INVALID,
                        PolicyResolutionStatus.CONFLICT,
                    }:
                        raise SafetyError(
                            f"Registry integrity failure: {result.status}: {result.conflicts}: {result.discarded}"
                        )
        return tuple(sorted(relations, key=lambda r: r.source_event))

    def validate_candidate(self, candidate: RetrievalEvidenceCandidate) -> Chunk:
        if type(candidate) is not RetrievalEvidenceCandidate:
            raise SafetyError("Expected a retrieval candidate")
        expected = self._chunks.get(candidate.chunk.chunk_id)
        if candidate.corpus_fingerprint != self.fingerprint or expected != candidate.chunk:
            raise SafetyError("Untrusted or stale retrieval provenance/content")
        assert expected is not None
        return expected

    def closure(self, seeds: tuple[str, ...]) -> NormativeClosureReceipt:
        known = {c.section_ref for c in self.chunks if c.source_type == SourceType.NORMATIVE}
        if not set(seeds) <= known:
            raise SafetyError("Unknown or non-authoritative closure seed")
        included = set(seeds)
        traversed: set[Relationship] = set()
        while True:
            previous = len(included)
            for r in self.relationships:
                if r.source_section in included or r.target_section in included:
                    included.update((r.source_section, r.target_section))
                    traversed.add(r)
            if previous == len(included):
                break
        sections = tuple(sorted(included))
        relations = tuple(sorted(traversed, key=lambda r: r.source_event))
        provenance = tuple(
            sorted(
                {
                    (c.section_ref, c.section_fingerprint)
                    for c in self.chunks
                    if c.section_ref in included
                }
            )
        )
        effective = tuple(
            (e.event_id, e.effective_from, e.effective_to)
            for e in self.corpus.events
            if e.provenance.policy_id + "/" + e.provenance.section_id in included
        )
        return NormativeClosureReceipt(
            tuple(sorted(set(seeds))),
            relations,
            tuple(sorted({s.split("/")[0] for s in included})),
            sections,
            provenance,
            effective,
            self.fingerprint,
            digest(
                (self.fingerprint, sorted(set(seeds)), sections, relations, provenance, effective)
            ),
        )

    def reconcile(
        self, candidates: tuple[RetrievalEvidenceCandidate, ...]
    ) -> AuthoritativePolicyEvidence:
        chunks = tuple(self.validate_candidate(c) for c in candidates)
        seeds = tuple(
            sorted({c.section_ref for c in chunks if c.source_type == SourceType.NORMATIVE})
        )
        receipt = self.closure(seeds)
        evidence = AuthoritativePolicyEvidence(
            self.fingerprint, seeds, receipt, digest((self.fingerprint, seeds, receipt))
        )
        self._issued[id(evidence)] = evidence
        return evidence

    def check(self, evidence: AuthoritativePolicyEvidence) -> None:
        if self._issued.get(id(evidence)) is not evidence:
            raise SafetyError("Evidence was not reconciled by this registry")

    def release(self, evidence: AuthoritativePolicyEvidence) -> None:
        """End a transient evidence grant once its owning turn finishes using it."""
        self.check(evidence)
        del self._issued[id(evidence)]

    def resolve(
        self,
        evidence: AuthoritativePolicyEvidence,
        context: PolicyContext,
        required: tuple[str, ...] = REQUIRED_COMPONENTS,
    ) -> PolicyResolution:
        self.check(evidence)
        # Full registry supplies mandatory independent rules, even with zero retrieval hits.
        # This is an explicit authoritative lookup, never promotion of retrieved prose.
        return resolve(self.corpus, context, required)

    def authoritative_corpus(self, evidence: AuthoritativePolicyEvidence) -> PolicyCorpus:
        self.check(evidence)
        return self.corpus
