# State contracts and invariants

P3 preserves the P2 source and contracts. Retrieved evidence is reconciled against
the authoritative registry and cannot promote claim facts or authorize decisions.
Corpus activation uses the existing atomic invalidation path; knowledge bundles
contain no repository capability. See [retrieval architecture](retrieval_architecture.md).

Design specifications for P2. No runtime enforcement exists in P1. The final
P1 review below defines the trust boundaries and acceptance obligations; it does
not claim that those guarantees have already been implemented or tested.

## Owned state sections

| Section | Representative fields | Sole writer |
| --- | --- | --- |
| ConversationContext | turn_id, message_ref, mode, intent_proposal, safe_summary | Turn service |
| MemberContext | member_ref, plan, membership_interval, identity_status, registry_version | Member resolver |
| ExtractionCandidateContext | candidate_refs, proposed_fields, source_spans, extractor_version | Extraction adapter; untrusted proposals only |
| VerifiedFactContext | fact_refs, fact_versions, validation_receipt_refs, evidence_refs | Authorized deterministic fact validators |
| DocumentContext | primary_ref, quarantined_refs, support_links, verified_fact_refs | Document validator |
| PolicyContext | reference_date, corpus_version, effective_components, provenance, completeness | Temporal resolver |
| VerificationState | status, verdict, receipt_ref, snapshot_fingerprint, pending_requirements | Assessor |
| CalculationState | status, trace_ref, input_fingerprint, amount, currency, rounding_rule | Calculator |
| DecisionState | readiness, permit_ref, record_ref, revision, decision | Gate then decision writer |
| EscalationState | reason, request_key, operation_status, confirmed_case_ref, review_evidence | Review adapter |

`ClaimSnapshot` contains these sections, an evidence_revision and a workflow_version; it is not an open
dictionary. Evidence references point to versioned artifacts. `PendingRequirement`
has a typed reason, subject reference, blocking scope, missing evidence type and
allowed remediation. It does not store a response sentence. A field's origin is
one of user proposal, extraction candidate, validated document, member registry,
resolved policy, computation or human review.
Evidence revisions change only on decision-relevant fact/dependency mutations.
Workflow versions change on each committed state transition; receipt and readiness
writes must not increment the evidence revision and invalidate themselves.
References to claim revision below mean evidence_revision; commit compare-and-swap
uses workflow_version plus the current evidence and member-year ledger versions.

## Status semantics

- UNKNOWN: a fact's value has not been established; it is not false.
- NOT_CHECKED: a check has not run for the current dependency fingerprint.
- INCOMPLETE: a check ran and required evidence is missing.
- INVALID: available evidence fails a constraint or is inconsistent.
- NOT_APPLICABLE: a verified rule explicitly makes this check unnecessary, with reason and provenance.
- VERIFIED: the check completed successfully against current dependencies.
- STALE: a former receipt no longer matches the dependencies and cannot authorize action.
- ERROR: an operation failed; absence of a response is not a negative fact.

Use distinct enums rather than one universal status: `IdentityStatus` includes
UNKNOWN, NOT_CHECKED, MATCH, MISMATCH, INCONCLUSIVE; `DocumentStatus` includes
QUARANTINED, INCOMPLETE, INVALID, VERIFIED; `PolicyStatus` includes NOT_CHECKED,
INCOMPLETE, CONFLICT, VERIFIED, STALE; verification includes NOT_CHECKED,
INCOMPLETE, INVALID, VERIFIED, STALE, ERROR. `AssessmentVerdict` is ELIGIBLE,
INELIGIBLE or REVIEW_REQUIRED and is optional until assessment completes.
`CalculationStatus` is NOT_CHECKED, COMPLETE, NOT_APPLICABLE, STALE or ERROR.
`DecisionReadiness` is BLOCKED or READY. `Decision` is APPROVED, LIMITED or DENIED;
its absence means no final decision. Pending, out-of-scope and escalated belong
to workflow status, never to this decision enum.

## Decision proof obligations

I-01: Only an authorized session owner can read or mutate a claim.

I-02: Incoming APIs, LLMs and MCP payloads cannot set `verification_status`,
`decision_readiness`, `decision`, receipts or calculated amounts. Unknown fields
are rejected, not merged. Internal updates use typed, role-checked commands.

I-03: A decision requires `verification_status == VERIFIED`, a valid stored
assessment receipt, a finalizable ELIGIBLE/INELIGIBLE verdict and
`decision_readiness == READY`. Strings claiming these values are insufficient.

I-04: The verification fingerprint covers member and history versions, claim
revision, validated document hashes and links, service date, corpus version,
effective components, requirement set and verifier version. Receipts are issued
only by the assessor and looked up through a trusted store. A hash alone is not
proof of issuer or authorization.

I-05: An ELIGIBLE assessment verdict requires MATCH and complete validated
non-calculation proof obligations. Calculation follows this assessment; it is not
a prerequisite for issuing that verdict. Authorizing an eligible final decision
additionally requires a COMPLETE calculation bound to that assessment receipt.
An INELIGIBLE verdict requires
MATCH plus a proved denial rule and all its proof obligations; unrelated financial
checks can be NOT_APPLICABLE with a recorded reason. Missing evidence is never a
denial rule. Denial amount is absent, not an invented zero reimbursement.

I-06: The gate reads the current snapshot and issues a single-use permit scoped
to principal, session, claim, evidence revision, the exact dependency vector,
policy resolution receipt, verification receipt and calculation disposition
receipt. This is the DecisionAuthorization defined below. The decision
writer validates it and performs compare-and-swap at commit. A consumed permit
can only retrieve the same record idempotently, not emit a second decision.

I-07: A change to member, primary document, linked support, category, service date,
history, policy version or a challenged decision-relevant fact invalidates
verification, calculation, outstanding authorization and readiness atomically.
The current-decision reference is cleared in that same mutation. The prior
decision remains an immutable historical record; separate lifecycle metadata
marks it superseded, never presented as current authorization.
A plain explanation question changes the turn, not the claim revision.

I-08: Even a correctly formatted pre-existing numeric value is non-authoritative
without the current computation receipt. Calculation cannot consume user amounts
or its own previous result as validated inputs.

I-09: Before identity is MATCH, documents remain quarantined and no public claim
facts are promoted. MISMATCH never changes the current member. INCONCLUSIVE asks
for evidence or review. Identity uses an exact synthetic member ID and canonical
name; fuzzy/name-subset similarity alone cannot authorize a match.

I-10: A supporting document never replaces the primary. Its member, service event,
receipt reference and required purpose must match. Multiple plausible primaries
block automatic linking. Duplicate attachments are content-addressed per scope.

I-11: Policy proof includes all mandatory rules, dependency closure and component
provenance. Unresolved conflict, missing effective date or missing target blocks
decisions. No fallback to today's date for a missing claim service date.

I-12: Knowledge flow cannot write claim sections or mint decision permits.
Its response envelope has no new decision; any historical record is labeled and
referenced separately. A user's hypothetical date is confined to knowledge scope.

I-13: MCP error, partial pagination or absent history does not equal zero usage.
History must be complete for the member and benefit year, and is revalidated at
commit against the member-year ledger version. Cross-claim races require an atomic
reservation or a controlled stale result; per-session locking is insufficient.

I-14: Review creation uses one stable idempotency key per claim revision/reason.
Only a confirmed result creates a public case reference. A timeout has UNKNOWN
operation outcome until retried with the same key; it cannot imply success.
Human review evidence resumes through assessment rather than bypassing it.

I-15: Decimal inputs are finite, non-negative, bounded and parsed from decimal
strings. Floats and non-finite literals are rejected. Final rounding follows the
resolved policy. Output never exceeds paid amount or remaining annual allowance.

I-16: Conversation receives a minimized immutable projection, not writable state.
It has no capability to write verified facts, verification verdicts, calculation,
decision authorization or final decisions, directly or through tools/reducers.
Any amount, decision, date, rule or case reference in the answer must agree with
authorized records. No raw document text or unrestricted MCP data is exposed.

I-17: Checkpoint restore revalidates schema and dependency versions. Restoring a
checkpoint cannot restore the authority of an expired receipt. A migration failure
blocks the claim safely. Reset/delete is scoped to the authenticated owner.

## Transition rules

NOT_CHECKED -> INCOMPLETE / INVALID / ERROR / VERIFIED occurs only in the assessor.
VERIFIED -> STALE occurs on a dependency change. STALE -> NOT_CHECKED occurs when
new assessment begins. BLOCKED -> READY occurs only in the gate after validating
proof obligations; any dependency change returns it to BLOCKED. No direct
INCOMPLETE -> decision transition exists. REVIEW_REQUIRED cannot become a final
decision without new evidence and a new assessor receipt.

Graph path tests must show that verification and gate dominate every final
decision path. Runtime adversarial tests must also call the decision writer with
forged or stale inputs; topology alone is not a security boundary. See scenarios
CF-EV-W and CF-EV-X and the test matrix in the evaluation plan.

## Final P1 review: candidate and verified fact contracts

An `ExtractionCandidate` and a `VerifiedFact` are different proposed domain types
and belong to different collections. There is no cast, shared mutable record or
status toggle that turns a candidate into a verified fact.

| Contract | Required conceptual fields | Authority |
| --- | --- | --- |
| ExtractionCandidate | candidate_id, proposed_field, proposed_value, document_ref/version, source_span_ref, extractor_version, optional confidence | Untrusted interpretation; cannot satisfy decision proof obligations |
| FactValidationReceipt | validation_id, candidate/evidence refs, validator_version, checks and outcomes, claim/member scope, fact value digest | Issued by an authorized deterministic validator after required checks |
| VerifiedFact | fact_id, typed_value, fact_version, scope, evidence_refs, validation_receipt_ref | A new immutable fact record created through a validated command |

Candidate reception can persist proposals in their own compartment. Schema
validity, model confidence, repeated model agreement, a plausible number or a
matching text span alone never establishes a verified fact. The validator checks
typed value parsing, source support, document integrity/version, identity and
linkage where required, cross-field consistency and the field's validation rules.
If semantic ambiguity cannot be resolved by those checks, the field remains
unverified and requires clarification or authenticated review evidence. A reviewer
supplies attributable evidence; an LLM cannot impersonate that reviewer.

Only a role-checked `AcceptVerifiedFact` command may create a verified record.
The command includes its validation receipt and expected dependency versions;
the state service verifies both before committing. A user correction creates a
proposal or a recorded challenge, never an overwrite of a verified value.
Pre-identity fields may be parsed in quarantine without becoming verified claim
facts. Registry and policy facts have their own authorized validation paths; a
tool response is not trusted merely because its JSON is well formed.

Downstream policy applicability, assessment and calculation read only current
verified facts and their provenance. Candidate values can be used to ask a
clarification, explicitly labeled unverified; they cannot appear as established
facts in the authorized response context.

I-18: Extraction candidates cannot enter VerifiedFactContext or satisfy a claim
proof obligation without an independently issued FactValidationReceipt and an
authorized acceptance command. Candidate and verified identities are distinct.

## Final P1 review: explicit decision authorization

`DecisionAuthorization` is the gate-issued permit already required by I-06, now
specified explicitly. It is an immutable trusted-store record, not a client token
containing self-asserted facts and not a free-form graph-state flag.

| Bound data | Purpose |
| --- | --- |
| authorization_id, issuer_role, gate_version, principal/session/claim scope | Establish issuer and permitted subject |
| evidence_revision and dependency_fingerprint | Bind the accepted facts, evidence versions and links |
| policy_resolution_receipt_id/version/digest | Bind the exact complete temporal resolution, corpus version, component provenance, reference date and resolver version |
| verification_receipt_id/version/digest and verdict | Bind assessment output, proof obligations and assessor version |
| calculation_receipt_id/version/digest and disposition | Bind verified inputs, algorithm, rounding and result, or a proved NOT_APPLICABLE disposition |
| history_version and member_year_ledger_version | Detect stale usage before authorization is committed |
| authorized_outcome_digest | Bind the allowed decision kind, payable amount if any, currency and rule references |
| issued_workflow_version and lifecycle metadata | Support atomic issuance, consumption, revocation and idempotent record lookup |

The dependency fingerprint uses canonical, schema-versioned data. Hash equality
is not issuer authentication: each receipt is fetched from the trusted store and
checked against its role-owned issuer and scope. The calculation receipt references
the verification and policy receipts; all three must reference the same evidence
revision and compatible dependency vector. Mixing individually valid receipts
from different runs, claims or policy resolutions is invalid.

For a verified denial, the calculation boundary records a validated
NOT_APPLICABLE disposition tied to the proved denial and its verification/policy
receipts. A missing calculation object cannot stand in for that disposition.
REVIEW_REQUIRED and incomplete assessments never produce final authorization.

Only the gate may produce an execution context carrying an authorization_ref for
`DecisionNode` (the transactional decision writer). Its routing adapter requires
that trusted reference; READY/VERIFIED flags are summaries and cannot route to a
final decision on their own. Calling DecisionNode directly must still reject any
missing, forged, revoked, consumed-for-another-operation or stale authorization.

The writer reloads the current dependency heads and authorization, validates the
entire chain, and atomically consumes the permit while writing the decision and
the local reservation using compare-and-swap. A race between gate and writer
rejects the commit; it never repairs or silently rebinds the permit. An idempotent
retry may retrieve the same historical decision but cannot represent a superseded
record as current or create a second decision/reservation. A consumed permit's
issuance-version check belongs to the original transaction, not to that read-only
retry. The writer's own workflow advancement and reservation do not retroactively
invalidate the transaction it just committed.

I-19: Neither graph reachability nor a final decision may depend only on state
flags. An explicit gate-issued authorization must bind the current evidence,
policy resolution, verification, calculation disposition and allowed outcome;
the writer independently validates and consumes it atomically.

## Final P1 review: revision and invalidation protocol

The dependency vector names versions for member identity/plan, verified facts,
document content, primary/support links, service date, history, member-year ledger,
corpus, policy resolution and relevant validator/resolver/calculator versions.
`evidence_revision` monotonically increments for accepted decision-relevant changes
or recorded challenges. `workflow_version` increments for each committed workflow
transition. Advancing a receipt/status does not itself change evidence_revision.

All mutations go through the owning command handler with expected versions:

1. Authorize the command and validate its scope, input and expected versions.
2. Determine whether it changes a decision dependency or records a relevant challenge.
3. In one transaction, store the change, advance dependency versions and
   evidence_revision, mark verification and calculation STALE, revoke outstanding
   authorization, set readiness BLOCKED, clear current_decision_ref and record
   supersession of the previous decision in lifecycle metadata. If identity,
   scope or source support is affected, also invalidate the dependent verified
   facts; retained values cannot be consumed as current verified facts.
4. Re-resolve affected policy dependencies, reassess, recalculate or justify
   NOT_APPLICABLE, then request a new authorization. No artifact is made current
   again merely because a prior value happens to match.

Rejected commands, duplicate delivery and unrelated candidate drafts do not
advance evidence_revision. A submitted correction may record a challenge and
block the current decision before the replacement candidate is validated.
An explanation-only turn leaves evidence_revision unchanged. The conservative
initial design invalidates the entire downstream decision chain for a relevant
change; selective reuse is deferred until its dependency proof is tested.

Corpus/history refreshes and trusted rule/validator version changes use the same
dependency-head update boundary. The synthetic demo pins external snapshots;
updates are registered before affected claims continue. Load, resume, gate and
writer compare recorded versions to current heads, so a missed notification or
old checkpoint cannot revive an authorization. Unknown freshness blocks work.
Automatic invalidation means a mandatory state-service transaction, not an LLM
instruction, a best-effort background task or eventual cleanup.

A superseded decision remains an audit record, not current permission. Supersession
does not erase settled usage or implicitly reverse a reservation/payment. Any
ledger reconciliation is a separate deterministic, idempotent operation with its
own version check; affected processing blocks until reconciliation is consistent.
The portfolio has no external payment execution.

I-20: A relevant mutation and downstream invalidation are atomic. There is no
observable committed state containing new facts and an old current authorization
or decision. Freshness checks also cover external dependency versions and resume.

## Final P1 review: conversation capability boundary

`ResponseContext` is a detached, deeply immutable projection containing
current_user_message, turn_id, safe verified fact views, pending requirements,
authorized explanations and read-only calculation/decision views. It carries an
evidence/context fingerprint. It contains no writable state references, repositories,
checkpoint handle, command bus, authorization-consumption capability or mutating
MCP tools. Its decision view contains descriptive proof references, not the
gate's execution context or an executable permit.

`ResponseDraft` contains only prose, cited fact references and a proposed
conversational next action. Extra fields or attempted state patches are rejected.
Allowed actions describe what may be said or requested; they do not confer
permission to execute domain commands. Neither generated prose nor the proposed
action is merged into claim state by reducers or treated as verified evidence.

The separate turn service may store the validated response and conversation
metadata. That permission does not include verified facts, verification verdict,
calculation, decision authorization or final decision. A correction inferred from
the current user message is processed by the intake/validation path, not by the
response generator. Before emitting a response the turn service checks that its
context is still current; a relevant concurrent change discards the draft and
rebuilds the context or returns a controlled response without stale claims.

I-21: Conversation cannot write any protected decision compartment, directly or
through a shared object, tool call, returned state patch, reducer or persisted
summary. It answers the current user message using an authorized read-only view.

## P2 executable coverage and scope

The I-01 through I-21 requirements above are unchanged. P2 implements their
deterministic subset; the coverage matrix in [p2_report.md](p2_report.md) distinguishes
core enforcement from future authentication, transport, graph and response adapters.
The opening statements about no runtime refer to the historical P1 checkpoint.

`CandidateFact` and `VerifiedFact` are separate immutable records. Only promotion
registers a FactValidationReceipt and accepts its typed fact atomically. A receipt
constructor, hash, confidence value or status field is not authority. No mutation
API accepts externally constructed verified facts or decision receipts.

`evidence_revision` advances on relevant facts, documents, member data, corpus,
history and pending member-year ledger changes. `workflow_version` advances on
workflow commits. Fact receipts retain their source revision and can remain valid
across unrelated promotions when their explicit source dependencies still match.
Every policy/assessment/calculation/authorization chain binds the current revision
and the complete dependency vector. This distinction prevents successive fact
promotions from invalidating one another without allowing stale decisions.

Central invalidation removes downstream current references and revokes issued
permits in the same publication. Superseded decisions remain in the receipt store
with separate lifecycle metadata. Reserving funds invalidates other affected
pending claims atomically; later reservations do not revoke an already committed
allocation. A superseded allocation stays reserved and blocks readjudication until
explicit reconciliation, whose durable operation is deferred to P3.

Read/load, checkpoint resume, gate, writer and response projection check freshness.
Checkpoint simulation references the trusted in-memory store; it neither reloads
serialized data nor rewinds state. A consumed permit may return only its current
original record idempotently; after supersession it is rejected.

ConversationProjection contains tuples and frozen views of verified facts,
eligibility, calculation and decision, plus the current message and turn version.
It omits names, raw documents, repositories, callbacks and executable permits.
Revalidation before emission rejects an outdated or altered view. Generated prose,
output validation and response draft handling are not implemented in P2.

## P4 durable enforcement

- Session quarantine is persisted separately from claim facts. Explicit primary
  selection or unambiguous reconciliation precedes promotion. Supporting
  documents bind to the current primary using identity, receipt, event, date and
  policy-required document kind. Removing a primary removes its bound support
  from the claim in the same transaction.
- The integration service stores validated response evidence with scoped request
  provenance. A complete page chain is required before publishing history.
  Deliberate source activation atomically invalidates dependent state.
- The durable adapter rehydrates receipts through the trusted store. Scoped
  checkpoint and permit lookups check current heads. Decisions, reservations
  and permit consumption share the same SQLite commit.
- Review retries reuse the stored request. A confirmed case reference is
  available only for its scope, reason and evidence revision. Review retains
  its own operation lifecycle and leaves adjudication to the decision core.

The P4 trust model assumes access control over the local process and files.
The [P4 report](p4_report.md) records tested invariants and remaining limits.

## P5 orchestration and emission

- The caller supplies the trusted scope outside the user message and model schemas.
  A foreign member reference reaches only the response nodes. A model proposal
  alone cannot initiate a text-only workflow action.
- The compiled graph places assessment, calculation disposition and gate before
  every decision write. The P2 writer rechecks permit lineage and freshness at
  commit. The runtime exercises a change between gate and writer.
- Knowledge reads a separate query context through the P3 registry. The
  hypothetical date and retrieved passages never enter the claim calculation.
- A model selects authorized answer blocks. Verified facts, monetary amounts,
  citations and review references come from the detached projection and trusted
  service results. The validator checks current versions before emission.
- SQLite is authoritative across restarts. Turn traces and drafts are transient.
  The scope-bound conversation memory contains intent and typed context without
  raw turn or document content. Updating it confers no decision authority.

## P6 HTTP enforcement

- A random browser capability and a server-generated session ID identify the
  authorized scope. A foreign browser receives the same absence response for
  session, trace and turn operations. The local demo assumes control of the
  machine and does not authenticate people for public access.
- HTTP validates media type, limit, schema and origin. Document filenames are
  never storage paths. Each mutation invokes the existing P5 graph.
- The HTTP adapter compares both publication versions again inside the domain
  repository lock. Responses belonging to older revisions are retained as
  historical entries without their superseded financial claims.
- The public inspector includes approved values only from the current decision.
  Traces show stage names, timings, safe reasons and revisions without raw model
  or MCP data.
