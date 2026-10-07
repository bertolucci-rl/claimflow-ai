"""Compile explicit reviewed metadata to P2 events, independently of retrieval."""

from app.policy.models import PolicyComponent, PolicyCorpus, PolicyEvent, Provenance
from app.rag.codec import digest
from ingest.parser import ParsedDocument


def corpus_fingerprint(documents: tuple[ParsedDocument, ...]) -> str:
    return digest(tuple(sorted((d.metadata.policy_id, d.fingerprint) for d in documents)))


def normalize(documents: tuple[ParsedDocument, ...]) -> PolicyCorpus:
    events = tuple(
        PolicyEvent(
            Provenance(e.event_id, d.metadata.policy_id, e.section_id, d.fingerprint),
            e.rule_key,
            d.metadata.authority_level,
            d.metadata.source_type,
            e.action,
            e.effective_from,
            e.effective_to,
            d.metadata.issued_at,
            e.plan,
            e.benefit,
            e.target.event_id if e.target else None,
            tuple(PolicyComponent(c.key, c.value) for c in e.components),
        )
        for d in documents
        for e in d.metadata.events
    )
    return PolicyCorpus(
        "lumenkit-p3-" + corpus_fingerprint(documents),
        tuple(sorted(events, key=lambda e: e.event_id)),
    )
