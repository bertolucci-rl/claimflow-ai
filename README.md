# ClaimFlow AI

**Multi-Agent Decision System for Document-Based Reimbursement Under Evolving Policies**

Status: **P2 deterministic core implemented; awaiting human review.** The multi-agent
system remains planned. There is no running API, MCP transport, LLM integration,
retrieval pipeline, conversational generator or end-to-end benchmark.

Policies, members, documents and scenarios are synthetic. No real health data is
used. ClaimFlow AI is an independently authored portfolio project.

## Problem

The fictional Velmora Cooperative offers LumenKit learning and workshop benefits.
Members provide receipts and supporting evidence across turns. Policy applicability
depends on service date, plan and explicit policy history; later corrections must
invalidate earlier assessments and authorizations.

## Why this is hard

Extraction can be plausible without being supported. Supporting evidence can refer
to another receipt. Amendments can change one component while others remain valid.
Two claims can compete for one annual allowance. A fluent explanation proves none
of these conditions.

## Architecture

```mermaid
flowchart LR
    C[Untrusted candidate] --> V[Deterministic promotion]
    E[Versioned synthetic source] --> V
    V --> F[Verified facts and receipts]
    F --> P[Temporal policy resolution]
    P --> A[Document and eligibility assessment]
    A --> N[Calculation or justified inapplicability]
    N --> G[Decision gate]
    G --> AU[Stored decision authorization]
    AU --> W[Atomic decision writer and reservation]
    W --> R[Immutable conversation projection]
    A --> R
```

This diagram describes the implemented graph-independent core. The planned graph,
knowledge flow and agents are in [architecture](docs/architecture.md).

## Core engineering principles

- **The LLM interprets. Deterministic systems validate and decide.**
- Candidate facts cannot satisfy proof obligations without validation receipts.
- Authorization binds scope, evidence revision, dependency heads and receipt lineage.
- Relevant corrections atomically invalidate downstream authority.
- Exact Decimal arithmetic follows the authored policy and final half-even rounding.
- Conversation receives a detached immutable view, never a writer capability.

## Safety

P2 uses a trusted in-process composition root and normalized synthetic evidence.
It checks claim scope and source linkage but does not authenticate real users or
prove document authenticity. Frozen objects and private methods are API boundaries,
not a sandbox against arbitrary Python execution. Receipts gain authority only
when registered by the owning service; a matching hash is not authentication.
The in-memory repository is not durable or suitable for distributed workers.
See [state invariants](docs/state_invariants.md) and [P2 limitations](docs/p2_report.md).

## Run the core checks

Python >=3.11 is declared; this P2 execution validates CPython 3.12.5 on Windows.
From the repository root, create and activate a virtual environment, then run:

```text
python -m pip install -r requirements-dev.lock
python -m pytest --cov --cov-report=term-missing -q
python -m mypy app
python -m ruff check .
python -m ruff format --check .
python scripts/check_safety_mutants.py
```

The dependency lock pins the tested development environment, including transitive
packages. It is not a universal platform lock or a hash-verified supply-chain lock.
No credentials, model calls or external services are needed by these checks.

## Evaluation

P2 tests cover promotion, temporal rules, assessment, arithmetic, revision races,
forged/stale receipts, replay and response immutability. Hypothesis exercises
financial bounds, rule ordering and sequences of corrections. Five targeted guard
removal experiments run in disposable copies. See [measured P2 results](docs/p2_report.md).

The [28 scenario families](evals/scenarios.json) remain the future integration,
graph, retrieval and conversation evaluation plan. **No end-to-end or LLM benchmark
has run.** Passing core tests is not a production-readiness claim.

## Roadmap

P1 established the public foundation. P2 implements typed domain and decision
safety. P3 is proposed for synthetic integrations, document processing and durable
state, subject to review. P4/P5 add graph/retrieval and conversation evaluation;
P6 prepares reviewed portfolio packaging. See [roadmap](docs/roadmap.md).

## Project guide

Start with [the P2 report](docs/p2_report.md), [the domain](docs/domain.md),
[policy design](docs/policy_corpus.md), [MCP plans](docs/mcp_contracts.md) and the
historical [P1 report](docs/p1_report.md). `policies/normalized.json` is generated
from the authored P1 registry by `scripts/normalize_policy_design.py`; it is not
parsed from free text. License selection remains with the owner; see [LICENSE](LICENSE).
Nothing is published by this phase.
