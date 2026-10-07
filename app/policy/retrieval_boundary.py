"""Trusted P3 composition adapter using the existing P2 mutation/receipt APIs."""

from app.domain.context import ClaimScope
from app.domain.receipts import PolicyResolutionReceipt
from app.policy.registry import AuthoritativePolicyEvidence, PolicyRegistry
from app.runtime.core import ClaimCore


def resolve_claim_policy(
    core: ClaimCore,
    scope: ClaimScope,
    registry: PolicyRegistry,
    evidence: AuthoritativePolicyEvidence,
) -> PolicyResolutionReceipt:
    corpus = registry.authoritative_corpus(evidence)
    # Corpus activation is a trusted composition operation, not a retrieval side effect.
    # P2 invalidates every affected claim/permit atomically when the corpus changes.
    with core.repository.lock:
        core.repository.update_corpus(corpus)
        return core.assessment.resolve_policy(scope)
