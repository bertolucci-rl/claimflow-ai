"""Explicit optional real-model tests. Not collected by the offline tests/ suite."""

from pathlib import Path

import pytest

from app.policy.registry import PolicyRegistry
from app.rag import lifecycle
from app.rag.contracts import RetrievalQuery
from app.rag.dense import MiniLMBackend
from ingest.parser import parse_directory

pytestmark = pytest.mark.minilm


def test_real_cpu_embeddings_and_persistence(tmp_path):
    registry = PolicyRegistry(parse_directory(Path("policies/corpus")))
    backend = MiniLMBackend(Path(".local/models/minilm"))
    vectors = backend.encode(
        ("A learning session attendance record", "A learning session attendance record")
    )
    assert len(vectors[0]) == 384
    assert vectors[0] == vectors[1]
    assert sum(x * x for x in vectors[0]) == pytest.approx(1.0)
    path = tmp_path / "real-index.json"
    first = lifecycle.build(path, registry, backend)
    loaded = lifecycle.load(path, registry, backend)
    query = RetrievalQuery(text="Proof that I attended the learning session")
    assert first.search(query).hits == loaded.search(query).hits
    assert any(h.chunk.section_id == "learn_support" for h in loaded.dense.search(query))
