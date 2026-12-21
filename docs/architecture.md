# Public architecture

P6 provides a local FastAPI and browser workspace. P5 supplies the LangGraph turn graph over the P2 decision core, P3
retrieval and registry, and P4 MCP, documents and SQLite adapters. Interpretation
produces candidates. Deterministic services verify evidence, calculate amounts,
authorize the outcome and commit the decision. See the [P5 report](p5_report.md).

## P6 application boundary

Uvicorn runs one worker. The FastAPI lifespan constructs a registry, retriever,
LangGraph, SQLite repository and MCP client once. Optional MiniLM weights load
locally from a verified manifest. The browser loads static HTML, CSS and JavaScript
from the same origin and submits the same typed HTTP commands as other callers.

A server-generated cookie capability maps the browser to its own random session
IDs. SQLite stores a hash of the capability in the claim scope. The cookie is
HttpOnly and SameSite Strict. Mutations require JSON, a local host and, when
present, a matching Origin. Limits apply before schema decoding, including
streamed uploads. Each upload is already a normalized synthetic document.

The HTTP journal stores bounded public responses and sanitized trace summaries
per session. The domain record remains authoritative. P5 supplies a publication
revision and workflow version, which the HTTP adapter checks again before saving
the turn. Historical responses are labeled and their old values and citations
are suppressed. The inspector reads current public facts, effective provenance,
confirmed review and issued decisions. It does not serialize source data, model
prompts, receipts or authorization objects. See [operations](operations.md).

## Boundaries and dependency direction

| Package | Owns | Must not do |
| --- | --- | --- |
| api | Browser-scoped turn envelope, upload limits, public response schema | Accept client-supplied verified state or verdicts |
| orchestration | StateGraph edges, validated handoffs, bounded retries | Infer eligibility or select response templates |
| agents | Structured intent, field and policy-question proposals, plus response composition | Bind identity, promote facts, choose authority or write verdicts |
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

The [engineering diagrams](diagrams.md) include every declared turn route.

```mermaid
flowchart TD
    S[Load authorized scope and conversation memory] --> I[interpret]
    I -->|policy question| K[knowledge]
    I -->|claim action| Q[intake]
    I -->|read-only or clarify| R[respond]
    Q --> M[identify]
    M --> D[documents]
    D --> H[history]
    H --> O[policy]
    O --> V[assess]
    V -->|review required| X[review]
    V -->|finalizable| C[calculate]
    V -->|pending| R
    C --> G[gate]
    G -->|current permit| F[write]
    K --> R
    F --> R
    X --> R
    R --> A[validate]
    A --> Z[Save bounded conversation memory and END]
```

The diagram omits error edges to `respond`. The compiled graph bounds each turn
and declares every route. Evidence failures surface as pending information or
controlled errors. The review route follows a deterministic assessment.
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
The graph selects one scope of work per turn. Using a typed continuation command,
confirming identity or supplying a document grounds a workflow action. A text-only
request to advance also needs corroboration from the message. A typed suggestion
alone does not start processing during a read-only turn.

The graph persists bounded conversation memory in SQLite and ends the turn.
The next turn starts from the current business snapshot and reuses valid services'
receipts. Human review ends with an idempotent request and a scoped status. A
future reviewer outcome can re-enter via new evidence and the same gate.
Model retries are bounded and graph nodes have no autonomous retry cycle.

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

P5 opts out of a LangGraph checkpointer. The graph carries transient authorization
and policy evidence only for the current invocation. SQLite stores the business
snapshot and asserts dependency heads at the existing P2/P4 boundaries. Scoped
conversation memory records the last intent and bounded policy parameters or a
pending action. A version check compares the projection, workflow, document
session, review status and memory immediately before publishing a response.
An interrupted turn resumes through a fresh turn and the persisted state.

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

P5 uses a structured answer plan. The provider receives the current redacted
message, relevant intent and eligible response blocks. The final validator
enforces the required block order and allowlist. Trusted code renders values,
current decisions, policy citations and confirmed review references. An invalid
plan falls back to the deterministic explanation for that turn.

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
