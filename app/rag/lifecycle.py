"""One atomic, validated index snapshot; stale data always requires explicit rebuild."""

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import Field

from app.documents.contracts import InputModel
from app.domain.types import SafetyError
from app.policy.registry import PolicyRegistry
from app.rag.codec import digest
from app.rag.contracts import Chunk
from app.rag.dense import DenseIndex, EmbeddingBackend
from app.rag.hybrid import HybridRetriever
from app.rag.sparse import BM25, TOKENIZER_VERSION
from ingest.chunking import CHUNKING_VERSION


class IndexManifest(InputModel):
    schema_version: Literal["retrieval-index/v1"] = "retrieval-index/v1"
    corpus_fingerprint: str
    embedding_backend: str
    embedding_model: str
    embedding_model_version: str
    dimension: int = Field(ge=1)
    chunking_version: str = CHUNKING_VERSION
    tokenizer_version: str = TOKENIZER_VERSION
    built_at: datetime
    document_count: int = Field(ge=1)
    chunk_count: int = Field(ge=1)
    k1: float = 1.5
    b: float = 0.75
    payload_fingerprint: str


class IndexSnapshot(InputModel):
    manifest: IndexManifest
    chunks: tuple[Chunk, ...]
    vectors: tuple[tuple[float, ...], ...]


def build(
    path: Path,
    registry: PolicyRegistry,
    backend: EmbeddingBackend,
    *,
    rebuild: bool = False,
    built_at: datetime | None = None,
) -> HybridRetriever:
    if path.exists() and not rebuild:
        raise SafetyError("Index exists: use load/validate or explicit rebuild")
    dense = DenseIndex(registry.chunks, backend)
    manifest = IndexManifest(
        corpus_fingerprint=registry.fingerprint,
        embedding_backend=backend.identity,
        embedding_model=backend.model_name,
        embedding_model_version=backend.model_version,
        dimension=backend.dimension,
        built_at=built_at or datetime.now(UTC),
        document_count=len(registry.documents),
        chunk_count=len(registry.chunks),
        payload_fingerprint=digest(
            (tuple(c.model_dump(mode="json") for c in registry.chunks), dense.vectors)
        ),
    )
    snapshot = IndexSnapshot(manifest=manifest, chunks=registry.chunks, vectors=dense.vectors)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(snapshot.model_dump_json(indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        # Never use a partially published index. An abandoned temp is diagnostic.
        raise
    return HybridRetriever(BM25(registry.chunks), dense, registry.fingerprint)


def load(path: Path, registry: PolicyRegistry, backend: EmbeddingBackend) -> HybridRetriever:
    snapshot = IndexSnapshot.model_validate_json(path.read_bytes())
    m = snapshot.manifest
    if (
        m.corpus_fingerprint != registry.fingerprint
        or m.embedding_backend != backend.identity
        or m.embedding_model != backend.model_name
        or m.embedding_model_version != backend.model_version
        or m.dimension != backend.dimension
        or m.chunking_version != CHUNKING_VERSION
        or m.tokenizer_version != TOKENIZER_VERSION
        or m.document_count != len(registry.documents)
        or m.chunk_count != len(registry.chunks)
        or snapshot.chunks != registry.chunks
        or m.k1 != 1.5
        or m.b != 0.75
    ):
        raise SafetyError("Stale or incompatible index manifest/content; rebuild explicitly")
    if m.payload_fingerprint != digest(
        (tuple(c.model_dump(mode="json") for c in snapshot.chunks), snapshot.vectors)
    ):
        raise SafetyError("Corrupted index payload")
    return HybridRetriever(
        BM25(snapshot.chunks, m.k1, m.b),
        DenseIndex(snapshot.chunks, backend, snapshot.vectors),
        registry.fingerprint,
    )


def validate(path: Path, registry: PolicyRegistry, backend: EmbeddingBackend) -> None:
    load(path, registry, backend)
