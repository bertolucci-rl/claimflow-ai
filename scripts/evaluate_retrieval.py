"""Run real local retrieval over the frozen synthetic dataset; never use fake vectors."""

import argparse
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from app.policy.registry import PolicyRegistry
from app.rag.codec import text_hash
from app.rag.dense import MODEL_ID, MODEL_REVISION, DenseIndex, MiniLMBackend
from app.rag.evaluation import aggregate, load_dataset, score
from app.rag.hybrid import HybridRetriever
from app.rag.sparse import BM25
from ingest.parser import parse_directory


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path(".local/models/minilm"))
    parser.add_argument("--dataset", type=Path, default=Path("evals/retrieval/queries.json"))
    parser.add_argument("--output", type=Path, default=Path("evals/retrieval/results.json"))
    parser.add_argument("--sparse-only", action="store_true")
    args = parser.parse_args()
    registry = PolicyRegistry(parse_directory(Path("policies/corpus")))
    dataset = load_dataset(args.dataset, registry)
    sparse = BM25(registry.chunks)
    backend = None if args.sparse_only else MiniLMBackend(args.model_dir)
    dense = None if backend is None else DenseIndex(registry.chunks, backend)
    hybrid = None if dense is None else HybridRetriever(sparse, dense, registry.fingerprint)
    report: dict[str, object] = {
        "measured_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "platform": platform.system(),
        "dataset": args.dataset.as_posix(),
        "dataset_fingerprint": text_hash(args.dataset.read_text(encoding="utf-8")),
        "corpus_fingerprint": registry.fingerprint,
        "queries": len(dataset.queries),
        "model": MODEL_ID if backend else None,
        "model_revision": MODEL_REVISION if backend else None,
        "backend_fingerprint": backend.identity if backend else None,
        "top_k": 5,
        "candidate_k": 10,
        "rrf_constant": 60,
        "bm25_k1": 1.5,
        "bm25_b": 0.75,
        "reranking": "not implemented; no measured benefit established",
        "methods": {},
    }
    methods = {}
    for method in ("bm25",) if args.sparse_only else ("bm25", "dense", "hybrid"):
        rows = []
        for case in dataset.queries:
            start = perf_counter()
            if method == "bm25":
                hits = sparse.search(case.query)
            elif method == "dense":
                assert dense is not None
                hits = dense.search(case.query)
            else:
                assert hybrid is not None
                hits = hybrid.search(case.query).hits
            milliseconds = (perf_counter() - start) * 1000
            metrics = score(case, hits, registry)
            rows.append(
                {
                    "query_id": case.query_id,
                    "section_ranking": [h.chunk.section_ref for h in hits],
                    "metrics": metrics,
                    "search_ms": milliseconds,
                }
            )
        means = aggregate(tuple(row["metrics"] for row in rows))
        methods[method] = {
            "metrics": means,
            "per_query": rows,
            "mean_search_ms": sum(row["search_ms"] for row in rows) / len(rows),
        }
    report["methods"] = methods
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v["metrics"] for k, v in methods.items()}, indent=2))


if __name__ == "__main__":
    main()
