"""Opt-in P5 graph with the existing real local MiniLM backend."""

from pathlib import Path

import pytest

from app.agents.simulated import SimulatedProvider
from app.conversation.contracts import TurnInput
from app.documents.service import DocumentService
from app.domain.context import ClaimScope
from app.integrations.service import IntegrationService
from app.orchestration.graph import ClaimFlow
from app.policy.registry import PolicyRegistry
from app.rag.dense import DenseIndex, MiniLMBackend
from app.rag.hybrid import HybridRetriever
from app.rag.sparse import BM25
from app.runtime.core import ClaimCore
from app.runtime.synthetic import SyntheticRuntime
from app.state.durable import DurableRepository
from evals.conversation.run import DAY, FixtureClient, attachment
from ingest.parser import parse_directory

pytestmark = pytest.mark.minilm


def test_graph_runs_rerank_free_real_hybrid_retrieval(tmp_path):
    registry = PolicyRegistry(parse_directory(Path("policies/corpus")))
    backend = MiniLMBackend(Path(".local/models/minilm"))
    retriever = HybridRetriever(
        BM25(registry.chunks), DenseIndex(registry.chunks, backend), registry.fingerprint
    )
    repo = DurableRepository.sqlite(tmp_path / "claims.sqlite", registry.corpus)
    scope = ClaimScope(
        "real-embedding-test", "synthetic-session", "real-embedding-claim", "CF-MEMBER-VEXA"
    )
    try:
        core = ClaimCore(repo)
        runtime = SyntheticRuntime(
            repo,
            core,
            DocumentService(core),
            IntegrationService(core, FixtureClient(tmp_path / "reviews.sqlite")),
        )
        flow = ClaimFlow(runtime, registry, retriever, SimulatedProvider(), reference_date=DAY)
        flow.start(scope)
        approved = flow.turn(
            scope,
            TurnInput(
                confirm_member=True, attachments=(attachment("receipt"), attachment("support"))
            ),
        )
        assert approved.amount == "112.80"
        previous = repo.read(scope)
        response = flow.turn(
            scope,
            TurnInput(
                message="Qual é a política de coparticipação para ferramenta no plano Canopy em 2032-09-11?"
            ),
        )
        assert "4.7%" in response.message
        assert response.citations == ("CF-P-TOOL-SHARE/canopy_tool_copay",)
        assert repo.read(scope) == previous
    finally:
        repo.close()
