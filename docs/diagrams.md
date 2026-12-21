# Engineering diagrams

The [application overview](../README.md#architecture) shows the browser, API,
graph and local services. These diagrams describe the implementation through P6.

## LangGraph turn routing

Every arrow is a route declared in the compiled
[StateGraph](../app/orchestration/graph.py). A turn starts with a scoped
snapshot. Paths to the response from workflow nodes cover domain errors or pending requirements.

```mermaid
flowchart TD
    START(["Start"]) --> I["interpret"]
    I -->|Claim action| INTAKE["intake"]
    I -->|Policy question| KNOW["knowledge"]
    I -->|Read-only or clarify| RESP["respond"]
    INTAKE --> ID["identify"]
    INTAKE --> RESP
    ID --> DOC["documents"]
    ID --> RESP
    DOC --> HIST["history"]
    DOC --> RESP
    HIST --> POL["policy"]
    HIST --> RESP
    POL --> ASSESS["assess"]
    POL --> RESP
    ASSESS -->|Finalizable| CALC["calculate"]
    ASSESS -->|Review required| REVIEW["review"]
    ASSESS -->|Evidence pending| RESP
    CALC --> GATE["gate"]
    CALC --> RESP
    GATE -->|Permit issued| WRITE["write"]
    GATE --> RESP
    KNOW --> RESP
    WRITE --> RESP
    REVIEW --> RESP
    RESP --> VALIDATE["validate"]
    VALIDATE --> END(["End"])
    classDef authority fill:#d7efe9,stroke:#25675e,color:#133733
    classDef response fill:#fff1da,stroke:#ab7427,color:#49300c
    class ASSESS,CALC,GATE,WRITE authority
    class RESP,VALIDATE response
```

The review path requests a scoped, idempotent MCP review. It records a
confirmed protocol for the active revision. The `write` node has exactly
one predecessor, `gate`.

## Verification, calculation and decision

The graph-independent core protects the same boundaries when invoked
directly. See the [verification service](../app/verification/service.py),
[gate](../app/decision/gate.py) and [writer](../app/decision/writer.py).

```mermaid
flowchart LR
    SRC["Document facts, member history<br/>and resolved rules"] --> VERIFY["Verify proof obligations<br/>and issue receipt"]
    VERIFY -->|Eligible| COMPUTE["Calculate with Decimal<br/>and issue receipt"]
    VERIFY -->|Verified denial| NA["Issue justified<br/>not-applicable receipt"]
    VERIFY -->|Pending or review| PENDING["Workflow outcome"]
    COMPUTE --> AUTH["Gate binds exact outcome<br/>and current evidence heads"]
    NA --> AUTH
    AUTH --> WRITER["Writer rechecks permit<br/>inside transaction"]
    WRITER --> COMMIT[("Decision and applicable<br/>member-year reservation")]
    COMMIT --> VIEW["Read-only decision view"]
```

## Hybrid policy retrieval

This is the policy question path. The claim path resolves the registry using
the verified service date, plan and benefit. It can obtain required components
directly from the registry. See the [retrieval design](retrieval_architecture.md)
and [registry reconciliation](../app/policy/registry.py).

```mermaid
flowchart LR
    Q["Typed policy query"] --> BM["BM25"]
    Q --> EMB["Dense similarity<br/>MiniLM or fixture"]
    BM --> RRF["Reciprocal rank fusion"]
    EMB --> RRF
    RRF --> PICK["Candidate sections"]
    PICK --> CHECK["Reconcile candidates<br/>against registry"]
    CHECK -->|Normative seeds| CLOSURE["Close event dependencies"]
    CHECK -->|Informational sections| CONTEXT["Informational context"]
    CLOSURE --> RESOLVE["Resolve effective components<br/>for date, plan and benefit"]
    REG[("Authored registry<br/>and required components")] --> CHECK
    REG --> RESOLVE
    RESOLVE --> BUNDLE["Read-only evidence bundle<br/>with effective provenance"]
    CONTEXT --> BUNDLE
```

## SQLite persistence and evidence invalidation

An evidence mutation increments the evidence revision and invalidates dependent
artifacts as one domain update. On an interrupted or subsequent turn, the
graph reloads the current snapshot. The API filters the old turn projection.
See [state invariants](state_invariants.md) and the
[repository](../app/state/repository.py).

```mermaid
flowchart TD
    NEXT["Turn or restart"] --> SNAP[("Load scoped SQLite snapshot")]
    SNAP --> CHANGE{"Relevant evidence changed?"}
    CHANGE -->|Yes| TX["Atomic domain update<br/>advance evidence revision"]
    TX --> STALE["Invalidate dependent receipts<br/>and revoke stale authorization"]
    STALE --> CURRENT["Persist new current snapshot<br/>and historical decision"]
    CHANGE -->|No| CURRENT
    CURRENT --> PROJ["Project current public state"]
    JOURNAL[("Bounded HTTP turn journal")] --> PUBLISH["Filter responses and traces<br/>against current revision"]
    PROJ --> PUBLISH
    PUBLISH --> UI["Current decision or reevaluation<br/>with old amounts suppressed"]
```
