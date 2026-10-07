import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.domain.types import SafetyError
from app.rag import lifecycle
from app.rag.contracts import RetrievalQuery, RetrievedChunk
from app.rag.dense import (
    MODEL_ID,
    MODEL_REVISION,
    DenseIndex,
    DeterministicTestBackend,
    MiniLMBackend,
    normalize_vector,
)
from app.rag.hybrid import HybridRetriever, fuse
from app.rag.sparse import BM25, tokenize


@pytest.mark.parametrize(
    "text,section",
    [
        ("CF-P-LEARNING-UPDATE", "learning_cap"),
        ("ROUND_HALF_EVEN", "finances"),
        ("resale recurring entertainment", "excluded_purpose"),
        ("adaptation note", "adapt_support"),
    ],
)
def test_bm25_exact_and_rare(registry, text, section):
    assert (
        BM25(registry.chunks).search(RetrievalQuery(text=text, top_k=1))[0].chunk.section_id
        == section
    )


def test_tokenizer_and_no_hits(registry):
    assert tokenize("CF-LEARN support_fields ＸＣＵ") == (
        "cf-learn",
        "cf",
        "learn",
        "support_fields",
        "support",
        "fields",
        "xcu",
    )
    assert BM25(registry.chunks).search(RetrievalQuery(text="zqxwvv")) == ()
    assert tokenize("a a") == ("a", "a")


@pytest.mark.parametrize(
    "data",
    [
        {"text": ""},
        {"text": "  "},
        {"text": "x" * 2049},
        {"text": "tool", "top_k": 0},
        {"text": "tool", "top_k": 101},
    ],
)
def test_invalid_queries(data):
    with pytest.raises(ValidationError):
        RetrievalQuery.model_validate(data)


def test_unchecked_query_is_revalidated(registry):
    q = RetrievalQuery(text="tool").model_copy(update={"top_k": 0})
    with pytest.raises(ValidationError):
        BM25(registry.chunks).search(q)


def test_dense_contract(registry):
    backend = DeterministicTestBackend()
    dense = DenseIndex(registry.chunks, backend)
    target = registry.chunks[3]
    hits = dense.search(RetrievalQuery(text=target.text, top_k=1))
    assert hits[0].chunk == target
    assert hits[0].raw_score == pytest.approx(1)
    assert dense.search(RetrievalQuery(text="tool")) == dense.search(RetrievalQuery(text="tool"))


@pytest.mark.parametrize(
    "vector,dimension", [((0.0, 0.0), 2), ((1.0,), 2), ((float("nan"),), 1), ((float("inf"),), 1)]
)
def test_bad_vectors(vector, dimension):
    with pytest.raises(SafetyError):
        normalize_vector(vector, dimension)


def test_bad_backend_counts(registry):
    backend = DeterministicTestBackend()
    with pytest.raises(SafetyError):
        DenseIndex(registry.chunks, backend, ())
    with pytest.raises(SafetyError):
        DenseIndex((registry.chunks[0], registry.chunks[0]), backend)
    with pytest.raises(SafetyError):
        BM25(())
    with pytest.raises(SafetyError):
        BM25(registry.chunks, b=2.0)


def test_rrf_exact_contributions_and_no_authority_bias(registry):
    a, b = registry.chunks[:2]
    sparse = (
        RetrievedChunk(chunk=a, method="bm25", raw_score=10000.0, rank=1),
        RetrievedChunk(chunk=b, method="bm25", raw_score=2.0, rank=2),
    )
    dense = (RetrievedChunk(chunk=b, method="dense", raw_score=0.9, rank=1),)
    hits, trace = fuse(sparse, dense, 2)
    assert hits[0].chunk == b
    assert hits[0].raw_score == pytest.approx(1 / 62 + 1 / 61)
    assert trace[0].sparse_rank == 2 and trace[0].dense_rank == 1
    assert fuse(sparse, dense, 2) == (hits, trace)
    with pytest.raises(SafetyError):
        fuse((sparse[0], sparse[0]), dense, 2)
    with pytest.raises(SafetyError):
        fuse(sparse, dense, 2, 0)
    with pytest.raises(SafetyError):
        fuse((sparse[1],), dense, 2)
    with pytest.raises(SafetyError):
        fuse(
            sparse,
            (
                RetrievedChunk(
                    chunk=a.model_copy(update={"text": "tampered"}),
                    method="dense",
                    raw_score=0.9,
                    rank=1,
                ),
            ),
            2,
        )


def test_hybrid_trace_serializable_and_safe(registry):
    dense = DenseIndex(registry.chunks, DeterministicTestBackend())
    hybrid = HybridRetriever(BM25(registry.chunks), dense, registry.fingerprint)
    result = hybrid.search(RetrievalQuery(text="private query canary", top_k=3))
    assert len(result.hits) == 3
    assert result.trace.dense and result.trace.fusion
    assert "private query canary" not in json.dumps(result.trace.safe_summary())
    assert "query_fingerprint" not in result.trace.safe_summary()
    with pytest.raises(SafetyError):
        HybridRetriever(BM25(registry.chunks[:2]), dense, registry.fingerprint)


def test_index_build_load_validate_rebuild(registry, tmp_path):
    path = tmp_path / "index.json"
    backend = DeterministicTestBackend()
    now = datetime(2032, 1, 1, tzinfo=UTC)
    first = lifecycle.build(path, registry, backend, built_at=now)
    before = path.read_bytes()
    lifecycle.validate(path, registry, backend)
    second = lifecycle.load(path, registry, backend)
    q = RetrievalQuery(text="tool")
    assert first.search(q).hits == second.search(q).hits
    with pytest.raises(SafetyError):
        lifecycle.build(path, registry, backend)
    lifecycle.build(path, registry, backend, rebuild=True, built_at=now)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d["manifest"].update(corpus_fingerprint="stale"),
        lambda d: d["manifest"].update(dimension=999),
        lambda d: d["manifest"].update(embedding_backend="different"),
        lambda d: d["manifest"].update(chunking_version="different"),
        lambda d: d["manifest"].update(document_count=100),
        lambda d: d["manifest"].update(k1=5.0),
        lambda d: d["manifest"].update(payload_fingerprint="corrupt"),
        lambda d: d["chunks"][0].update(authority_level=999),
        lambda d: d["chunks"].append(d["chunks"][0]),
        lambda d: d["vectors"][0].append(1.0),
        lambda d: d["manifest"].update(schema_version="v999"),
    ],
)
def test_stale_corrupted_index(registry, tmp_path, mutation):
    path = tmp_path / "index.json"
    backend = DeterministicTestBackend()
    lifecycle.build(path, registry, backend)
    data = json.loads(path.read_text())
    mutation(data)
    path.write_text(json.dumps(data))
    with pytest.raises((SafetyError, ValidationError)):
        lifecycle.load(path, registry, backend)


def test_overflowing_vector():
    with pytest.raises(SafetyError):
        normalize_vector((1e308, 1e308), 2)


def test_model_revision_and_hash_validation_offline(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"model": "wrong", "revision": MODEL_REVISION}))
    with pytest.raises(SafetyError, match="revision"):
        MiniLMBackend(tmp_path)
    manifest.write_text(
        json.dumps(
            {"model": MODEL_ID, "revision": MODEL_REVISION, "files": {"model.onnx": "wrong"}}
        )
    )
    (tmp_path / "model.onnx").write_bytes(b"corrupt fixture, not a model")
    with pytest.raises(SafetyError, match="Corrupted"):
        MiniLMBackend(tmp_path)


def test_lifecycle_cli_offline(tmp_path, monkeypatch, capsys):
    from ingest.build import main

    monkeypatch.setattr("ingest.build.MiniLMBackend", lambda path: DeterministicTestBackend())
    for operation in ("build", "load", "validate", "rebuild"):
        monkeypatch.setattr(
            "sys.argv", ["ingest.build", operation, "--index", str(tmp_path / "index.json")]
        )
        main()
        assert operation in capsys.readouterr().out
