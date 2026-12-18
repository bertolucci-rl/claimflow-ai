# Application boundaries

P2 implements `domain`, `documents` input validation/promotion, `policy`,
`verification`, `calculation`, `decision`, `state`, `runtime/core` and the immutable
`conversation/projection`. P3 adds `rag`, `policy/registry` and a trusted
`policy/retrieval_boundary` adapter without modifying P2 core source.
P4 adds `documents/service`, typed `integrations`, the `state/durable` SQLite
adapter and `runtime/synthetic`. See [the P4 report](../docs/p4_report.md).
P5 adds `orchestration/graph`, provider contracts under `agents` and the
grounded answer planner under `conversation`. See [the P5 report](../docs/p5_report.md).

Compose `ClaimCore(Repository(corpus))` or `open_synthetic_runtime` in trusted
application code.
`tests/conftest.py` demonstrates the synthetic setup and explicit sequence.
No API, graph or LLM is needed to exercise decision safety.
See [the P2 report](../docs/p2_report.md) for scope and trust assumptions.
