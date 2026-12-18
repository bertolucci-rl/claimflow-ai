"""Local P4 composition for trusted callers."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from app.documents.service import DocumentService
from app.integrations.mcp import MCPClient
from app.integrations.service import IntegrationService, ToolClient
from app.policy.registry import PolicyRegistry
from app.runtime.core import ClaimCore
from app.state.durable import DurableRepository


@dataclass(frozen=True)
class SyntheticRuntime:
    repository: DurableRepository
    core: ClaimCore
    documents: DocumentService
    integrations: IntegrationService


@contextmanager
def open_synthetic_runtime(
    registry: PolicyRegistry,
    *,
    database: Path,
    dataset: Path,
    review_database: Path,
    tools: ToolClient | None = None,
) -> Iterator[SyntheticRuntime]:
    if database.resolve() == review_database.resolve():
        raise ValueError("Claim and review stores need distinct files")
    repository = DurableRepository.sqlite(database, registry.corpus)
    try:
        core = ClaimCore(repository)
        yield SyntheticRuntime(
            repository,
            core,
            DocumentService(core),
            IntegrationService(
                core, tools if tools is not None else MCPClient(dataset, review_database)
            ),
        )
    finally:
        repository.close()
