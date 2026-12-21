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
P1/P2 records remain historical; the user authorized the revised P3 scope below.

## P3 — Synthetic Policy Intelligence & Hybrid Retrieval

The 2026-10-07 instruction supersedes the original phase allocation: retrieval is
P3, and integrations/durable state are deferred. Implemented: eight finalized
synthetic documents, strict parsing, authoritative registry, BM25, local dense
retrieval, RRF, closure, reconciliation, knowledge evidence, temporal integration,
index lifecycle and a 32-query quantitative evaluation. No reranker was justified
by measured evidence and none was added. See [P3 report](p3_report.md).

Exit: offline regression/type/lint gates, real-model evaluation, explicit stale
index failure, safe P2 integration and sanitization review. Stop for human review;
no automatic commit, publication or next-phase implementation.

## P4 — Synthetic integrations and document facts

P4 implements `claimflow_mcp` over stdio, watermarked document fixtures,
deterministic extraction and promotion, quarantine and primary/support reconciliation.
The local SQLite repository persists the P2 receipt chain, checkpoint references
and ledger. The P3 registry continues to supply temporal policy evidence.
See [P4 report](p4_report.md) for the implementation and measured checks.

Exit: all ten member roles supported without member-specific business logic;
timeouts, malformed responses, missing fields, ambiguous links and lost write
responses handled without inventing facts or duplicate review cases. Review the
local P4 adapters before approving the graph milestone.

## P5 — Agentic orchestration and conversational intelligence

The authorized P5 scope combines the graph and conversation milestones. The
compiled StateGraph calls the P2–P4 services, separates knowledge from claim
flow and ends each turn after validating a grounded response. SQLite resumes
business state and scoped conversation memory on the next turn.

The versioned development set covers 12 multi-turn families. Tests exercise
the real graph, gate dominance, local MCP, restart and evidence races. The
reserved conversations and broader historical catalog support later linguistic
evaluation with an authorized model. See [P5 report](p5_report.md).

## P6 — Application, deployment and end-to-end evaluation

Add the local FastAPI workspace and browser interface over the P5 runtime. Run
HTTP, browser and container tests, preserve the SQLite domain authority, and
measure the reserved evaluation separately from a limited local inference sample.
See [the P6 report](p6_report.md).

## P7 — Portfolio presentation and publication review

Prepare the release with an English README, implementation diagrams,
reproducible local and Docker startup, evaluation evidence and portfolio
material. See the [P7 report](p7_report.md). Publication awaits human review.

## After v0.1.0

The following are proposed improvements.

- **Intent and policy questions.** Improve handling of ambiguous requests and
  open-ended policy questions. Add regression cases for borderline routing.
- **Document alternatives.** Explain which substitutes can satisfy an unmet
  requirement when the applicable rules explicitly support one.
- **Evaluation.** Commission independent linguistic review, compare local
  models with a fixed rubric and add unseen multi-turn scenarios across
  document, policy and correction paths.
- **Network deployment.** Design explicit authentication and authorization,
  retention and operational controls before exposing the service.
- **Operations.** Measure latency, concurrency and storage behavior. Expand
  observability and capacity only when the measurements justify it.

## Deliberately deferred

Production payments, real health data, multi-line invoice allocation, retrospective
policy publication, broad fuzzy identity matching, unrestricted uploads, distributed
worker fleets and arbitrary policy-language execution. Add them only with explicit
requirements and evidence that the simpler portfolio architecture is insufficient.
