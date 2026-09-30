# Roadmap

## P1 — Public architecture and sanitization foundation

Deliver audit classification, synthetic domain, eight policy drafts, member seeds,
MCP contracts, graph/state specifications, evaluation catalog and package skeleton.
No runnable system, Git initialization, commits, publication or deployment.

## P2 — Deterministic contracts and decision safety

Implement strict Pydantic contracts and enums, typed commands, evidence references,
identity comparison rules, immutable claim revisions and trusted receipts. Implement
the temporal resolver over the reviewed synthetic event registry, pure Decimal
calculator, verification proof obligations, decision gate and transactional writer
against an in-memory test repository. Independently review golden timelines and
money examples. Select dependency versions, produce a lockfile and run compatibility
checks. Do not add an LLM or real MCP transport to prove core correctness.

Exit: no direct writer invocation can bypass receipt checks; corrections invalidate
authorization; half-open policy intervals, partial changes, revoke/restore gaps,
exact cents, empty-vs-missing history, cross-claim cap races and adversarial injected
numbers are tested. Mutating/removing a gate check must fail the relevant tests.
P2 implementation and checks are now recorded in [p2_report.md](p2_report.md).
Human review is pending; P3 has not started. P1 records remain historical.

## P3 — Synthetic integrations and document facts

Build claimflow_mcp from scratch with get_member, get_claim_history and idempotent
open_review_case. Generate watermarked document fixtures from the manifest; build
decoder/extractor/validator interfaces, candidate provenance, quarantine and primary/
support reconciliation. Start with deterministic extraction fixtures; add constrained
model extraction only behind that contract. Implement a local durable state and
ledger adapter, scoped authorization, failure injection and restart tests.

Exit: all ten member roles supported without member-specific business logic;
timeouts, malformed responses, missing fields, ambiguous links and lost write
responses handled without inventing facts or duplicate review cases.

## P4 — Graph and retrieval

Implement the proposed StateGraph with scoped specialist handoffs and actual gate
dominance tests. Add checkpoint resume, schema migration failure handling, knowledge
flow and bounded review interrupts. Implement reproducible ingestion, BM25/dense
fusion, reranking, mandatory category/policy complements and normative closure.
Benchmark simple retrieval first; justify additional complexity with ablations.

Exit: real graph tests demonstrate session isolation, ordering, attachment-only
turns, corrections and topic switching; retrieval reports pre-closure Recall@K and
post-closure proof coverage against the authored corpus.

## P5 — Conversation and public evaluation

Implement a separate response generator using current message, authorized context,
allowed actions and output validation. Evaluate the 28 scenario families with
recorded versions and independently authored assertions. Add human-reviewed relevance
rubrics, repetition and unsupported-assertion checks; distinguish fake-adapter CI
from model-backed runs. Report failures and variance as well as successful outcomes.

Exit: exact-state/different-message tests respond relevantly without fact mutation;
all safety release gates pass on the declared corpus; quality thresholds are frozen
before holdout execution. No invented metrics in the README.

## P6 — Portfolio packaging and release review

Implement the API composition and runnable container files after the runtime exists.
Use a pinned image, non-root execution, minimal permissions, safe tracing, dependency
notices and documented local start/stop. Prepare a synthetic demonstration and honest
measured results. Repeat artifact-level sanitization, choose the license and review
names/attribution with the owner. Git initialization, remote repository creation,
publishing and deployment remain separate later tasks requiring user instruction.

## Deliberately deferred

Production payments, real health data, multi-line invoice allocation, retrospective
policy publication, broad fuzzy identity matching, unrestricted uploads, distributed
worker fleets and arbitrary policy-language execution. Add them only with explicit
requirements and evidence that the simpler portfolio architecture is insufficient.
