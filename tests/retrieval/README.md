# retrieval

P3 offline tests cover parsing, integrity, stable provenance, BM25, dense backend
contracts, RRF, closure, reconciliation, knowledge evidence, temporal/P2 integration,
index lifecycle, metric oracles and adversarial cases. They need no downloaded model.

The optional real CPU embedding test is explicitly invoked with
`python -m pytest evals/retrieval/test_model_runtime.py -q`. Quantitative evaluation
uses `python -m scripts.evaluate_retrieval`; see [results](../../docs/retrieval_evaluation.md).
