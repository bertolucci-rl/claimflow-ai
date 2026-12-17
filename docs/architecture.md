# Public architecture

P4 provides the local MCP, document and SQLite adapters described below. P3
implements the retrieval/registry boundaries described in
[retrieval architecture](retrieval_architecture.md). The graph below remains a
future design. Earlier recommendations to add reranking are conditional on
measured justification; P3 implements BM25 + local dense + RRF without reranking.

The P1 design below now has a P2 deterministic implementation; see the appended
implementation status and [P2 report](p2_report.md) for exact boundaries. The graph
remains planned. Interpretation produces candidates. Deterministic services verify
evidence, calculate amounts, authorize the outcome and commit the decision.

## Boundaries and dependency direction

| Package | Owns | Must not do |
| --- | --- | --- |
| api | Authenticated turn envelope, upload limits, public response schema | Accept client-supplied verified state or verdicts |
| orchestration | StateGraph edges, validated handoffs, bounded retries | Infer eligibility or select response templates |
| agents/supervisor | Decompose intent and recommend next specialist | Write verdicts, amounts, readiness or gate permits |
| agents/triage | Propose intent and case references | Bind identity |
| agents/documents | Propose fields, semantic category and evidence spans | Promote its own extraction to verified facts |
| agents/policy | Interpret queries and explain authorized policy evidence | Choose effective dates, rates or authority |
| documents | Decode, validate spans, quarantine, link documents | Treat OCR confidence as proof of identity |
| state | Scoped snapshots, command validation, revisions | Allow arbitrary dictionary merges |
| integrations | Validate MCP transport and response contracts | Convert outage or absent data to empty history |
| rag | Sparse/dense search, fusion, reranking and evidence closure | Interpret retrieval rank as authority |
| policy | Registry completeness, temporal resolution, provenance | Let a FAQ override a normative source |
| verification | Check decision proof obligations; issue receipts | Calculate money or generate user prose |
| calculation | Pure Decimal computation and trace | Authorize a decision |
| decision | Gate permits, immutable decision records, commit checks | Trust naked status strings or injected numbers |
| conversation | Answer this turn using a read-only authorized projection | Change facts, create protocols or decide |
| runtime | Composition, session ownership, checkpoint adapters | Expose raw graph state to clients |
| guardrails | Content boundaries, safe projection, output validation | Treat regex alone as complete privacy protection |

Domain contracts and pure functions do not import API, LLM or transport modules.
Adapters depend on domain ports. Runtime composes them. Agent handoffs carry
`from_role`, `to_role`, `reason`, `claim_ref`, `expected_revision`, proposed artifact
references and pending requirements. The deterministic router validates the
allowed destination and applies only commands owned by that role.

## Correcting two architectural failures

**Premature decision:** a shared numeric value must never become a conclusion
because subsequent components find a plausible explanation for it. Verification
creates a receipt from a frozen evidence snapshot. Calculation consumes that
snapshot; the gate validates both receipts and a current dependency fingerprint.
Only the gate can authorize the decision writer. The writer repeats validation
inside the commit transaction. Both approvals and denials require a verified
verdict. Pending, error and review statuses are workflow outcomes, not decisions.

**State-selected phrases:** state stores evidence, requirements and results.
Conversation receives the current message, relevant verified context, allowed
actions and safety constraints. It can explain a cap, answer a date question or
acknowledge a new attachment while the claim status remains unchanged. Historical
response text is used only to reduce repetition, never as the fact source.

## LLM and deterministic responsibilities

| Activity | LLM contribution | Deterministic authority |
| --- | --- | --- |
| Intent | Semantic proposal, ambiguity detection | Allowed mode transitions, current claim scope |
| Documents | Field/category candidates with spans | Parse types, validate spans, reconcile records and identity |
| Identity | No identity verdict | Exact synthetic identifier + canonical registered name; ambiguity blocks |
| Policy | Query interpretation and evidence summary | Registry, applicability predicates, dates, dependencies, precedence |
| Money | Explain an approved trace | Decimal, caps, copay, history aggregation and rounding |
| Decisions | Explain authorized outcome | Proof obligations, gate, revision checks and immutable record |
| Review | Explain reason and next step | Authorized idempotent tool call and confirmed case reference |
| Conversation | Natural language tailored to this turn | Read-only facts, references, allowed actions and output checks |

Type-valid output is a proposal, not evidence. An LLM cannot repair missing
provenance. Conversely, semantic interpretation and helpful conversation should
not be replaced with long keyword lists. Unsupported semantics produce a request
for clarification rather than a guessed deterministic mapping.

## Graph

```mermaid
flowchart TD
    S[Authorized turn and checkpoint load] --> I[Interpret request]
    I --> T{Validate mode and scope}
    T -->|knowledge| K[Retrieve and resolve knowledge evidence]
    K --> R[Build authorized response context]
    T -->|ambiguous or outside scope| R
    T -->|claim or correction| N[Invalidate affected dependencies]
    N --> Q[Intake and quarantine attachment if present]
    Q --> M[Resolve member and reconcile documents]
    M -->|identity unresolved| P[Persist pending requirements]
    M -->|matched| D[Validate primary and support links]
    D -->|invalid primary| P
    D -->|valid primary facts| H[Load versioned member history]
    H --> E[Retrieve mandatory evidence and close dependencies]
    E --> O[Resolve applicable policy components]
    O --> V[Verification and assessment]
    V -->|incomplete or invalid| P
    V -->|review required| X[Idempotent review request]
    V -->|verified eligible| C[Deterministic calculation]
    V -->|verified ineligible| B[Validated calculation NOT_APPLICABLE]
    B --> G[Decision gate]
    C --> G
    G -->|issued current authorization| F[DecisionNode: transactional writer]
    G -->|stale or blocked| P
    F --> R
    P --> R
    X --> R
    R --> L[Generate response for current message]
    L --> A[Validate public response]
    A --> Z[Persist safe turn and END]
```

Any integration, retrieval or validation error routes to controlled pending/error
or review, never to `decision`. The diagram groups these error edges for clarity.
The only predecessor of the final decision writer is the gate. Its adapter
requires a trusted DecisionAuthorization reference, not a READY flag. The writer
independently validates that authorization at commit. Verification
dominates both calculation branches and the gate on every decision path. No
agent/tool destination can name the decision writer.

Document intake precedes identity when an attachment arrives first; promotion to
claim facts waits for reconciliation. Policy resolution follows a validated
service date and category. It can discover additional support requirements, so
support completeness is finally assessed in verification, not assumed at intake.
An authenticated user can add support on the next turn without re-uploading the
primary document. Ambiguous links require selection, not a best-guess association.

## Knowledge and multi-turn behavior

Knowledge flow has its own evidence and date scope. General questions need no
member lookup. A question about an existing calculation uses a read-only claim
projection and labels any historical decision revision. It does not reissue that
decision. A hypothetical date does not overwrite the document service date.
Mixed knowledge/claim turns are decomposed into scoped requests; uncertain intent
asks a short clarification and leaves claim facts unchanged.

Ordinary missing information is persisted before END; the next turn reloads the
claim and resumes at the first invalid dependency. Human review uses an explicit
interrupt with a safe payload and an authenticated resume channel. Review outcome
becomes new evidence and re-enters verification; it cannot bypass the gate.
Side effects occur in an idempotent operation before the interrupt. A restart or
resume may execute node code again, so the operation key survives checkpointing.
Retries are bounded by operation class; exhausting a budget produces a controlled
outcome. There is no unbounded automatic loop waiting for user information.

## State, persistence and race control

Use small Pydantic contracts at trust boundaries and immutable domain snapshots;
use a typed graph envelope containing references and owned sections. P2 must
choose and lock compatible dependencies. A schema is not a capability boundary:
the command dispatcher checks each writer's role independently.

The trusted local runtime binds each MCP process to a principal, session, claim
and member. Durable checkpoint lookup checks the exact claim scope and dependency
heads. SQLite serializes independent local connections through a transaction on
the database root. A future graph can map each authorized scope to a graph thread.
Use separate evidence_revision and workflow_version counters: evidence mutations
invalidate receipts; workflow metadata does not invalidate its own assessment.
Per-claim workflow compare-and-swap serializes updates. Member-year ledger versions
also guard annual-cap races across different claims. The demo records decisions,
not payments; concurrent authorization must still reserve the authorized amount
in an atomic local ledger transaction, or return a stale-history error and retry.
MCP history is an immutable version-pinned synthetic snapshot during a demo run.
Refreshing it requires coordinated invalidation before processing further claims.
An externally mutable payment ledger would require its own atomic reservation
contract; the planned three MCP tools cannot provide that guarantee.

Do not stream raw state, private channels, tool payloads or unrestricted traces.
P4 stores normalized synthetic document records and provenance per session.
The safe document view exposes lifecycle and verified fact IDs. Future raw uploads
and OCR require an ephemeral restricted store with scoped opaque references.

## P4 composition

`open_synthetic_runtime` wires the P3 registry corpus to the durable repository,
the P2 core, a local MCP client and the document service. Claim intake, member
lookup, reconciliation, promotion, policy resolution, assessment, calculation,
gate issuance and writing remain explicit operations. A registry lookup supplies
mandatory rules through `resolve_claim_policy`.

SQLite stores a versioned, allowlisted JSON snapshot with an integrity digest.
A local write takes the SQLite write lock, reloads the current root, applies the
P2 state transition and commits the updated root with a version check.
Review uses a separate SQLite file and a stable request key to reconcile a
response lost after the server commit. Confirmed review references are scoped to
the active claim revision. See [P4 report](p4_report.md).

## Retrieval and policy authority

Use BM25 + dense retrieval, rank fusion and bounded reranking for discovery.
Exact policy/category dependencies supplement the semantic set. A deterministic
registry closes BASE/AMEND/REPLACE/REVOKE/RESTORE relationships to a fixed point,
with cycle and missing-target checks. Mandatory eligibility and exclusion rules
are loaded from the registry even if absent from top-K. Closure budget exhaustion
means incomplete evidence; it cannot silently truncate a decision dependency.
Only the temporal resolver composes effective components. An authored event
registry accompanies prose, avoiding fragile runtime extraction of authority.
Future prose-only ingestion requires human-reviewed event records.

## Conversation contract

Input: `current_user_message`, `turn_id`, mode, verified fact references, pending
requirements, safe evidence, optional current decision view and `allowed_actions`.
Output: prose plus cited fact IDs and proposed next conversational action. The
response validator checks cited IDs, all financial/date/status assertions and
public protocol references. Proposed conversational actions are descriptive only;
no response output is merged into protected claim compartments. Deterministic
data fields are rendered from records,
not regenerated by the model. Semantic grounding still needs evaluation: P1 does
not claim a perfect verifier for arbitrary prose. Unsupported drafts get one
bounded regeneration; failure returns a transparent service-error response.
This narrow fallback is not a template for every ordinary workflow status.

## Observability and security plan

Emit event kind, opaque trace ID, revision, node duration, reason code, policy
version and evidence coverage; do not log prompts, attachments, names or secrets.
Upload validation checks content type against bytes, limits size/pages, disallows
active content and treats instructions in attachments as data. MCP tool names and
arguments are allowlisted. Writes require scope and idempotency. The portfolio
demo permits only its synthetic fixtures; real data ingestion is out of scope.

## Technical references

The framework provides nodes, edges and state schemas; application invariants
must be enforced separately. [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api).
Thread-scoped checkpointing is a framework mechanism, not an authorization policy.
[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence).
Resume and replay semantics inform the proposed idempotency boundary.
[LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).
These references informed P1; no installed-version compatibility is claimed.

## Final P1 architecture review

The four guarantees below are explicit architectural contracts, not claims about
an implemented runtime. Their detailed types, ownership and transitions are in
[state invariants](state_invariants.md); acceptance checks are in the
[evaluation plan](evaluation_plan.md).

| Boundary | Existing guarantee | Final clarification |
| --- | --- | --- |
| Candidate -> fact | Type-valid LLM output is a proposal; document validators own promotion | Separate ExtractionCandidateContext and VerifiedFactContext; explicit FactValidationReceipt and role-checked acceptance command, never automatic conversion |
| Assessment -> decision | Gate-issued single-use permit and writer-side validation | DecisionAuthorization binds versioned evidence, policy resolution, verification, calculation disposition and exact outcome; flags cannot route or authorize on their own |
| Relevant mutation -> invalidation | Separate evidence/workflow revisions and stale downstream results | Atomic state-service mutation revokes authorization, clears current decision and invalidates dependent facts; external heads and resume are checked |
| Facts -> conversation | Minimized immutable projection; response layer cannot decide | Detached read-only context, no mutation capabilities or writable object aliases; drafts cannot become state patches or verified facts |

The conceptual authority chain is:

```text
ExtractionCandidate
  -> deterministic field validation + FactValidationReceipt
  -> VerifiedFact at an evidence revision
  -> complete PolicyResolutionReceipt
  -> VerificationReceipt and assessment verdict
  -> CalculationReceipt (COMPLETE or justified NOT_APPLICABLE)
  -> DecisionAuthorization issued by gate
  -> writer freshness/issuer/scope checks + atomic commit
  -> read-only DecisionView for conversation
```

An ELIGIBLE assessment proves non-calculation obligations; it does not require a
calculation that has not run yet. The gate additionally requires a matching
COMPLETE calculation before authorizing an eligible decision. This distinction
removes the circular prerequisite in the earlier wording of I-05.

Failed promotion, missing provenance, mismatched receipt versions, stale dependency
heads, invalid authorization or attempted conversational mutation all fail closed.
The response may ask for information or explain pending/review status, but may not
present an implicit approval or manufacture a verified fact.

## P2 implementation status

The proposed graph and external adapters above remain future architecture.
`runtime/core.py` composes a graph-independent deterministic implementation;
`domain/` owns frozen facts, scopes, enums and receipt types. Pydantic validates
strict incoming synthetic fixture contracts; immutable dataclasses model pure
domain values. Services own promotion, assessment, calculation, gate and writer.

The in-memory repository serializes commands under a shared RLock and publishes
one complete database root. This provides the P2 equivalent of an atomic version
check/commit; it is not a distributed compare-and-swap or durable database.
Material commands compare the expected evidence revision. Workflow-only turns
may advance without expiring an otherwise current authorization. The writer
rechecks receipt/dependency heads while holding the same transaction lock.

Stored object identity authenticates receipt issuance in this process. Copying,
deserializing or constructing a receipt does not restore authority. A durable
adapter must replace this rule with trusted schema/version/issuer reconstruction;
no pickle or receipt import interface exists in P2. Arbitrary code with access
to repository internals is outside the threat model. Future transports must bind
ClaimScope from an authenticated principal and pass only role-owned capabilities.

See [the P2 report](p2_report.md) for the implemented boundaries and deferred work.
