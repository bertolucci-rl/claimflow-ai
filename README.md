# ClaimFlow AI

**Multi-Agent Decision System for Document-Based Reimbursement Under Evolving Policies**

Status: **P4 synthetic MCP integrations, document lifecycle and durable SQLite
state implemented and ready for review.** The graph, API and conversational
evaluation are planned milestones. See the [P4 report](docs/p4_report.md).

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
- **Retrieval finds evidence. Retrieval does not decide.**
- Candidate facts cannot satisfy proof obligations without validation receipts.
- Authorization binds scope, evidence revision, dependency heads and receipt lineage.
- Relevant corrections atomically invalidate downstream authority.
- Exact Decimal arithmetic follows the authored policy and final half-even rounding.
- Conversation receives a detached immutable view, never a writer capability.

## Safety

P4 uses a trusted local composition root and watermarked synthetic evidence.
Claim ownership and document linkage are checked before promotion. The trust
model assumes controlled access to the local process and database files. Receipt
authority comes from registration by the owning service and current dependency
versions. See [state invariants](docs/state_invariants.md).

## Run the core checks

Python >=3.11 is declared. P4 was validated with CPython 3.12.5 on Windows.
From the repository root, create and activate a virtual environment, then run:

```text
python -m pip install -r requirements-dev.lock
python -m pytest --cov --cov-report=term-missing -q
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
python scripts/check_safety_mutants.py
```

The dependency lock pins the tested development environment, including transitive
packages. It is not a universal platform lock or a hash-verified supply-chain lock.
These checks run locally with synthetic fixtures and a stdio subprocess.

## Synthetic integrations and state

The `claimflow_mcp` server provides member lookup, paginated history and
idempotent review cases. `app.runtime.synthetic.open_synthetic_runtime` composes
the MCP client, document service and SQLite repository with a P3 policy registry.
The [server quick start](mcp_server/README.md) shows scoped stdio startup and the
[runtime test](tests/integration/test_p4_runtime.py) shows the service calls
from quarantined documents through policy, assessment and decision.

## Synthetic policy retrieval

P3 adds eight authored Markdown policies with structured metadata, deterministic
ingestion, validated policy registry, BM25, local MiniLM embeddings, RRF fusion,
normative closure and exact authoritative reconciliation. Knowledge mode returns
an evidence bundle only. Temporal resolution uses P2's structured rules; retrieval
scores cannot create verified facts, eligibility or decision authorization.

```text
python -m pip install -r requirements-retrieval.lock
python -m scripts.download_embedding_model
python -m ingest.build build
python -m ingest.build validate
python -m scripts.evaluate_retrieval
python -m pytest evals/retrieval/test_model_runtime.py -q
```

The explicit model download needs network access; inference is local and free of
paid API dependencies. Models and indices stay in ignored `.local/` storage.
Use `python -m ingest.build rebuild` intentionally after corpus/backend changes.
Default tests remain offline and use a deterministic backend only for contracts.

On the 32-query synthetic dataset, measured Recall@5 is **0.8333 BM25**, **0.8724
dense**, **0.9245 hybrid**. BM25 has higher Recall@1; hybrid is not uniformly best.
No reranker or LLM benchmark was run. See [evaluation](docs/retrieval_evaluation.md),
[ingestion](docs/policy_ingestion.md), [retrieval architecture](docs/retrieval_architecture.md)
and the [P3 report](docs/p3_report.md) for metrics, boundaries and limitations.

## Evaluation

P2 tests cover promotion, temporal rules, assessment, arithmetic, revision races,
forged/stale receipts, replay and response immutability. Hypothesis exercises
financial bounds, rule ordering and sequences of corrections. Five targeted guard
removal experiments run in disposable copies. See [measured P2 results](docs/p2_report.md).

The [28 scenario families](evals/scenarios.json) remain the future integration,
graph, retrieval and conversation evaluation plan. **No end-to-end or LLM benchmark
has run.** Passing core tests is not a production-readiness claim.

## Roadmap

P1 established the public foundation. P2 implemented the typed decision core.
P3 added policy intelligence and hybrid retrieval. P4 connects synthetic documents
and MCP evidence to that core and persists its state across restarts. The
[roadmap](docs/roadmap.md) defines the graph, conversation and release milestones.

## Project guide

Start with [the P2 report](docs/p2_report.md), [the domain](docs/domain.md),
[policy design](docs/policy_corpus.md), [MCP contracts](docs/mcp_contracts.md) and the
historical [P1 report](docs/p1_report.md). `policies/normalized.json` is generated
from the authored P1 registry by `scripts/normalize_policy_design.py`; it is not
parsed from free text. License selection remains with the owner; see [LICENSE](LICENSE).
The P3 source of truth is `policies/corpus/`; historical P2 fixtures stay unchanged.
