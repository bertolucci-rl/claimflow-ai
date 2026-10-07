# P3 measured retrieval evaluation

Executed 2026-10-07 on Windows, CPython 3.12.5, local CPU ONNX MiniLM.
Actual per-query rankings, metrics, denominators, timings and fingerprints are in
[results.json](../evals/retrieval/results.json). The [32-query dataset](../evals/retrieval/queries.json)
was independently authored and frozen before the first retrieval run. Labels were
not adjusted to improve scores. This is a public development/regression set with
one author, not an independent holdout or real-world benchmark.

## Configuration and measured results

Eight documents, 21 sections/chunks, English queries. BM25 k1=1.5, b=0.75.
MiniLM revision `c9745ed1d9f207416be6d2e6f8de32d1f16199bf`; ONNX Runtime 1.23.2,
tokenizers 0.22.1, NumPy 2.3.4. Top-k=5; hybrid source depth=10, RRF constant=60.
The CLI cannot substitute the deterministic unit-test backend.

| Metric | BM25 | Dense (real model) | Hybrid |
| --- | ---: | ---: | ---: |
| Recall@1 | 0.6250 | 0.5469 | 0.5625 |
| Recall@3 | 0.8021 | 0.7760 | 0.9063 |
| Recall@5 | 0.8333 | 0.8724 | 0.9245 |
| MRR@5 | 0.8620 | 0.8073 | 0.8594 |
| Hit Rate@5 | 0.9375 | 0.9375 | 1.0000 |
| nDCG@5 | 0.7994 | 0.7977 | 0.8379 |
| Provenance coverage | 1.0000 | 1.0000 | 1.0000 |
| Authoritative evidence recall@5 | 0.8091 | 0.8629 | 0.9086 |
| Normative closure recall | 0.8852 | 0.9228 | 0.9505 |

All retrieval metrics macro-average 32 queries, except authoritative and closure
recall, whose denominators are the 31 queries with normative gold requirements.
The pure FAQ query has N/A normative recall, not a fabricated perfect score.

Recall is distinct relevant section IDs recovered / gold relevant section IDs.
MRR is reciprocal first-relevant rank, truncated at five; unretrieved relevance
scores zero. Hit rate is at least one relevant section within five. Binary nDCG
discounts by log2(rank+1), normalized to the ideal first min(5, relevant_count).
Duplicate chunks cannot earn repeated section credit. Provenance coverage is
registry-validated returned chunks / returned chunks (zero for an empty result).
This retrieval-specific provenance metric differs from P2 decision-component coverage.

Authoritative evidence recall checks explicitly labeled normative sections in the
retrieved set. Closure recall measures the labeled structural requirements after
registry expansion of normative seeds. It does not award credit for unrelated
mandatory registry complements. It is neither temporal accuracy nor eligibility.
Labels contain policy IDs, section IDs, authoritative requirements and optional
informational support; no expected prose answer enters the index.

## Interpretation and limits

Hybrid improves broad recovery, but BM25 is stronger at rank one. Recall remains
imperfect; universal claims or decisions based on top-k would be unsafe. FAQ
similarity, older rules, revocation/restoration and multiple-component questions
are deliberate distractors. Temporal correctness is tested independently of these
rankings. Synthetic assertions have known provenance; 100% measured provenance
coverage does not authenticate arbitrary external documents.

No reranker comparison was run: no measured reranker result or speed claim exists.
Per-query search timings are one local pass, exclude model loading/index building,
and are subject to warmup, OS and CPU variance. They are not latency SLOs. This run
does not measure production memory, multilingual retrieval, OCR, large-corpus ANN,
LLM answer quality or agent end-to-end accuracy.

## Reproduction

```text
python -m scripts.evaluate_retrieval
python -m scripts.evaluate_retrieval --sparse-only --output .local/bm25-only.json
python -m pytest evals/retrieval/test_model_runtime.py -q
```

The real-model test is explicitly outside default `tests/` discovery. Default
unit/regression tests need no model, network or optional ONNX dependencies. The
download/setup and index lifecycle commands are in [policy ingestion](policy_ingestion.md).
