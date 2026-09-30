"""Load only normalized, reviewed synthetic policy fixtures; no prose parser."""

from pathlib import Path

from app.domain.types import SafetyError
from app.policy.models import (
    PolicyComponent,
    PolicyCorpus,
    PolicyCorpusInput,
    PolicyEvent,
    Provenance,
)


def load_corpus(path: Path) -> PolicyCorpus:
    data = PolicyCorpusInput.model_validate_json(path.read_bytes())
    if not data.synthetic:
        raise SafetyError("Only synthetic fixtures are in scope")
    return PolicyCorpus(
        data.corpus_version,
        tuple(
            PolicyEvent(
                Provenance(e.event_id, e.policy_id, e.section_id, e.source_sha256),
                e.rule_key,
                e.authority,
                e.source_type,
                e.action,
                e.effective_from,
                e.effective_to,
                e.published_at,
                e.plan,
                e.benefit,
                e.target,
                tuple(PolicyComponent(c.key, c.value) for c in e.components),
            )
            for e in data.events
        ),
    )
