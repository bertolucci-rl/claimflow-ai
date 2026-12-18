"""One registry, retriever, graph and repository per HTTP process."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import date
from pathlib import Path
from time import perf_counter

from app.agents.provider import ModelProvider, OllamaProvider
from app.agents.simulated import SimulatedProvider
from app.api.config import Settings
from app.api.contracts import TraceMCPCall
from app.domain.context import ClaimScope
from app.domain.failures import BoundaryFailure
from app.integrations.mcp import MCPClient, Operation
from app.integrations.provider import SyntheticProvider
from app.integrations.reviews import ReviewStore
from app.integrations.service import ToolClient
from app.orchestration.graph import ClaimFlow
from app.policy.registry import PolicyRegistry
from app.rag.codec import text_hash
from app.rag.dense import DenseIndex, DeterministicTestBackend, MiniLMBackend
from app.rag.hybrid import HybridRetriever
from app.rag.sparse import BM25
from app.runtime.synthetic import SyntheticRuntime, open_synthetic_runtime
from ingest.parser import parse_directory


class MeasuredTools:
    def __init__(self, client: ToolClient) -> None:
        self.client, self.revision = client, client.revision
        self._calls: ContextVar[list[TraceMCPCall] | None] = ContextVar(
            "http_mcp_calls", default=None
        )

    @contextmanager
    def observe(self) -> Iterator[list[TraceMCPCall]]:
        calls: list[TraceMCPCall] = []
        token = self._calls.set(calls)
        try:
            yield calls
        finally:
            self._calls.reset(token)

    def call(self, scope: ClaimScope, operation: Operation, request_json: str) -> str:
        start = perf_counter()
        outcome = "ok"
        try:
            return self.client.call(scope, operation, request_json)
        except BoundaryFailure:
            outcome = "unavailable"
            raise
        finally:
            calls = self._calls.get()
            if calls is not None:
                calls.append(
                    TraceMCPCall(
                        operation=operation,
                        outcome=outcome,
                        latency_ms=(perf_counter() - start) * 1000,
                    )
                )


class ApplicationRuntime:
    def __init__(
        self,
        settings: Settings,
        core: SyntheticRuntime,
        flow: ClaimFlow,
        tools: MeasuredTools,
        members: tuple[str, ...],
        dataset_revision: str,
    ) -> None:
        self.settings, self.core, self.flow, self.tools = settings, core, flow, tools
        self.members, self.dataset_revision = members, dataset_revision

    @property
    def reviews(self) -> Path:
        return self.settings.state_root / "reviews.sqlite"

    def ready(self) -> bool:
        try:
            with (
                self.core.repository.lock,
                closing(
                    sqlite3.connect(
                        self.reviews.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.5
                    )
                ) as db,
            ):
                db.execute("SELECT 1 FROM cases LIMIT 1").fetchone()
            provider = self.flow.provider
            return text_hash(
                self.settings.dataset.read_text(encoding="utf-8")
            ) == self.dataset_revision and (
                not isinstance(provider, OllamaProvider) or provider.available()
            )
        except (OSError, ValueError, sqlite3.Error):
            return False


@contextmanager
def open_application(
    settings: Settings, *, tools: ToolClient | None = None, provider: ModelProvider | None = None
) -> Iterator[ApplicationRuntime]:
    settings.state_root.mkdir(parents=True, exist_ok=True)
    registry = PolicyRegistry(parse_directory(settings.corpus))
    backend = (
        MiniLMBackend(settings.minilm_path)
        if settings.retrieval == "minilm"
        else DeterministicTestBackend()
    )
    retriever = HybridRetriever(
        BM25(registry.chunks), DenseIndex(registry.chunks, backend), registry.fingerprint
    )
    if provider is None:
        if settings.mode == "real":
            provider = OllamaProvider(
                settings.model_endpoint,
                settings.model,
                settings.model_timeout,
                api_key=settings.model_api_key.get_secret_value()
                if settings.model_api_key
                else None,
                gpu_layers=settings.model_gpu_layers,
                context_size=settings.model_context_size,
            )
        else:
            provider = SimulatedProvider()
    reviews = settings.state_root / "reviews.sqlite"
    ReviewStore(reviews)
    catalog = SyntheticProvider(settings.dataset)
    members = tuple(member.member_id for member in catalog.data.members)
    measured = MeasuredTools(
        tools
        if tools is not None
        else MCPClient(settings.dataset, reviews, timeout=settings.mcp_timeout)
    )
    with open_synthetic_runtime(
        registry,
        database=settings.state_root / "claims.sqlite",
        dataset=settings.dataset,
        review_database=reviews,
        tools=measured,
    ) as runtime:
        flow = ClaimFlow(
            runtime,
            registry,
            retriever,
            provider,
            reference_date=date(2032, 4, 7),
            model_extraction=settings.model_extraction,
        )
        yield ApplicationRuntime(settings, runtime, flow, measured, members, catalog.revision)
