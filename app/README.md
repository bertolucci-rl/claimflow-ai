# Application boundaries

P2 implements `domain`, `documents` input validation/promotion, `policy`,
`verification`, `calculation`, `decision`, `state`, `runtime/core` and the immutable
`conversation/projection`. Other packages remain P1 boundaries.

Compose `ClaimCore(Repository(corpus))` only in trusted application code.
`tests/conftest.py` demonstrates the synthetic setup and explicit sequence.
No API, graph or LLM is needed to exercise decision safety.
See [the P2 report](../docs/p2_report.md) for scope and trust assumptions.
