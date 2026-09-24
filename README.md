# ClaimFlow AI

**Multi-Agent Decision System for Document-Based Reimbursement Under Evolving Policies**

Status: P1 architecture foundation. No executable claim service, trained model,
running MCP server, or benchmark results are provided yet.

ClaimFlow AI explores how a conversational system can interpret documents while
keeping policy validation and reimbursement decisions auditable and deterministic.
It is a newly authored portfolio project. Policies, members, documents and
evaluation scenarios are synthetic. No real health data is used.

## Problem

The fictional Velmora Cooperative offers LumenKit learning and tool benefits.
Members submit receipts and supporting evidence across several conversation turns.
The applicable policy depends on the service date, plan and policy history.

## Why this is hard

An attachment may arrive before member identification. A supporting document may
belong to another receipt. A later policy may change only one financial component.
A user may correct a fact or ask a general question halfway through a claim.
Fluent explanations cannot substitute for a verified decision.

## Architecture

```mermaid
flowchart LR
    U[Current turn] --> I[Interpret and route]
    I --> K[Knowledge evidence]
    I --> F[Member and document facts]
    F --> P[Policy resolution]
    P --> V[Deterministic verification]
    V --> C[Calculation or justified inapplicability]
    C --> G[Decision gate]
    G --> D[Decision record]
    K --> R[Conversation generation]
    D --> R
    V --> W[Pending or human review]
    W --> R
```

The detailed [architecture](docs/architecture.md) specifies the conditional paths,
trust boundaries and revision checks omitted from this overview.

## Core engineering principles

- **The LLM interprets. Deterministic systems validate and decide.**
- Final decisions require a current verification verdict and gate authorization.
- Facts carry evidence and provenance; a numeric value alone proves nothing.
- State stores facts and requirements, not the sentence to send next.
- Knowledge answers cannot create or modify claim decisions.
- Every component has an explicit owner and a bounded interface.

## Safety

Only synthetic fixtures are in scope. Member identity is bound to an authorized
session; uploaded text is untrusted. Restricted extraction data stays outside
conversation prompts, checkpoints and logs. Review cases use idempotent writes.
See [state invariants](docs/state_invariants.md) and
[public sanitization](docs/public_sanitization.md).

## Evaluation

[28 planned scenarios](evals/scenarios.json) cover decision ordering, document
identity, temporal policy resolution, numerical correctness and current-turn
relevance. Deterministic assertions and conversational rubrics are evaluated
separately. Benchmark status: **not run**. Metrics and release criteria are in the
[evaluation plan](docs/evaluation_plan.md); no performance claims are made.

## Roadmap

P1 establishes this foundation. P2 implements typed contracts and the deterministic
core. P3 adds synthetic MCP and document processing. P4 adds orchestration and
retrieval. P5 adds conversation evaluation. P6 prepares a reviewed portfolio demo.
See [roadmap](docs/roadmap.md) for acceptance criteria.

## Navigating this foundation

Start with [the domain](docs/domain.md), [policy design](docs/policy_corpus.md),
[MCP contracts](docs/mcp_contracts.md) and [the P1 report](docs/p1_report.md).
`app/` contains package boundaries only. `policies/drafts/` contains authored
design drafts; its registry is not an executable rules engine. Dependencies and
container runtime will be locked after compatibility validation in later phases.
There is no server command to run in P1. License selection remains with the owner;
see [LICENSE](LICENSE). Nothing has been published.
