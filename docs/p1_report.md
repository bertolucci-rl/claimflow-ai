# P1 review report

## 1. Executive Summary

An independent architecture and synthetic portfolio foundation has been authored.
The predecessor remained read-only. No application was ported, no system was run,
and no Git repository, commit, remote publication or deployment was created.

## 2. Audit Inventory

129 scoped artifacts: SAFE_TO_REUSE files 0, REWRITE 68, REMOVE 60, UNCERTAIN 1.
General engineering concepts are reusable; direct code reuse was not authorized.
See [audit inventory](audit_inventory.md) and its per-artifact JSON.

## 3. Engineering Mechanisms Worth Preserving

Explicit handoffs, structured proposals, evidence provenance, document reconciliation,
session isolation, deterministic money, sparse+dense retrieval, dependency closure,
component-level temporal resolution, bounded MCP errors and layered testing.

## 4. Architectural Problems Being Corrected

Separate assessment, calculation, gate and decision writer with current receipts.
Separate conversation generation from state transitions. Additionally improve
durability, concurrency, identity conservatism and minimized data projections.

## 5. New Fictional Domain

Velmora Cooperative, LumenKit, Sprout/Canopy, fictional XCU and learning/tool/adaptation
benefits. No medical data. See [domain](domain.md).

## 6. Synthetic Policy Corpus Plan

Eight authored drafts cover base, cap amendment, partial copay change, scoped
replacement, revocation, explicit restoration and informational evidence. Eighteen
design events carry relationships and section provenance. See [corpus plan](policy_corpus.md).

## 7. Synthetic MCP/Data Plan

Ten invented members, a small synthetic history, document specifications and fault
injection designs. Three proposed tools and no server implementation. See [MCP](mcp_contracts.md).

## 8. Proposed Architecture

Independent packages for agents, orchestration, state, verification, decision,
conversation, policy, retrieval, documents, calculation, integrations and runtime.
See [architecture](architecture.md).

## 9. LangGraph / State Machine Design

Separate knowledge and claim paths. Pre-identity intake is quarantined. Verification
dominates every final decision; review resumes through verification. Ordinary
pending turns persist then end; no polling loop waiting for the user.

## 10. State Invariants

Owned submodels, unknown-vs-false semantics, valid issuer receipts, scoped permits,
fresh revisions, exact identity, verified links and policy closure. Twenty-one
invariants and transition rules are specified in [state invariants](state_invariants.md).

## 11. LLM vs Deterministic Responsibilities

LLMs interpret and explain. Deterministic components validate evidence, identity,
policy time, calculation, authorization and persistence. Proposals cannot write
trusted facts, readiness or final decisions.

## 12. Evaluation Plan

28 planned scenario families across six test/evaluation layers; explicit ordering,
forged-state, stale-state, current-turn relevance and repetition checks. No benchmarks
have been executed. See [evaluation plan](evaluation_plan.md).

## 13. Repository Structure

```text
app/{api,agents,orchestration,state,verification,decision,conversation,
     calculation,documents,guardrails,integrations,policy,rag,runtime}/
ingest/
policies/{drafts/,registry.plan.json}
synthetic_data/
mcp_server/claimflow_mcp/
evals/
tests/{unit,integration,graph,retrieval,conversation,e2e}/
docs/
demo/
README.md, LICENSE, .env.example, .gitignore, pyproject.toml
Dockerfile, docker-compose.yml
```

## 14. Files Actually Created

The exact inventory and SHA-256 digests are in [P1 file manifest](p1_files.json).
Package files are docstring-only boundaries. Infrastructure files are explicitly
non-runnable placeholders. Corpus/data/evaluation JSON files are design fixtures,
not a completed engine or harness.

## 15. Sanitization Scan Results

See [scan report](sanitization_scan.md) for executed checks, findings, exclusions
and limitations. A scan is evidence with a defined scope, not a publication license.

## 16. Risks / Open Questions

Authorship cannot be proven solely by commit history. Private source restrictions
have not been independently established. Scan coverage is finite. Fictional names
have not undergone trademark clearance. Broad semantic grounding of conversation
still needs evaluation. Dependency compatibility, executable schemas, durable
concurrency, container operation and measured quality are deferred. The P1 event
registry is illustrative: review its prose/schema consistency before coding.

## 17. Decisions Requiring Human Approval

Owner review is needed before publication: choose a license and attribution,
approve the fictional domain and scope, and review sanitization findings and
provenance. No publication authorization is implied by P1. These decisions do not
block the completed architectural foundation; no action requiring them was taken.

## 18. Recommended Scope for P2

Implement typed contracts, the temporal resolver and independent Decimal core,
verification receipts, invalidation and the gate/writer with adversarial tests.
Keep LLM integration, MCP implementation and the full graph for subsequent phases.
Detailed acceptance criteria appear in [roadmap](roadmap.md). Stop after P1 for review.

## Final P1 architectural review

All four requested principles existed in P1. The review strengthened their exact
contracts: distinct extraction candidates and verified facts; a gate authorization
bound to evidence, policy, verification and calculation receipts; atomic dependency
invalidation including current decision and permits; and a conversation layer
without any protected-state write capability. I-18 through I-21 make these
boundaries explicit. The earlier circular wording of I-05 was corrected:
assessment precedes calculation; final decision authorization requires both.

Updated documentation: architecture, state invariants, evaluation plan and this
report; the sanitization report records the documentation-review scope and the
file manifest is refreshed. No runtime code, policies, fixtures or scenario JSON
were changed. No tests or production logic were implemented; P2 was not started.

P1 is ready to guide P2 from an architectural standpoint. These guarantees still
need implementation and adversarial acceptance tests in P2 and subsequent phases.
This review is not production certification or permission to publish.
