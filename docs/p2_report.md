# P2 — Typed Domain Core & Decision Safety

Implementation review record, 2026-09-25. No P3 work, commit, push, remote change,
publication or deployment is part of this phase.

## 1. Executive summary

P2 implements a graph-independent typed deterministic core. An extracted value
cannot authorize a decision: independent source validation issues a fact receipt,
temporal resolution binds applicable policy, assessment establishes eligibility,
calculation records exact arithmetic, the gate issues a scoped permit and the writer
atomically consumes it. Corrections revoke downstream authority. Conversation has
only an immutable projection. This is a tested portfolio core, not production software.

## 2. Files created

See [p2_files.json](p2_files.json) for the exact created/modified file manifest and
content digests. New modules are in `app/domain`, `documents`, `policy`, `verification`,
`calculation`, `decision`, `state`, `runtime` and `conversation`. New supporting files
include `policies/normalized.json`, the dependency lock, two scripts, deterministic
tests, this report and the P2 sanitization report. The final manifest excludes itself
to avoid recursive hashing; caches, the virtual environment and VCS internals are
not deliverables.

## 3. Files modified

README, pyproject, ignore rules and package/test/policy navigation describe actual
P2 behavior. Architecture, invariant, evaluation, policy, sanitization and roadmap
documents receive explicit P2 notes. Original P1 policy drafts, synthetic member
seeds, scenario catalog, audit evidence and P1 report/manifest are preserved.
No implementation was copied from the predecessor project.

## 4. Domain contracts

Frozen dataclasses with immutable nested tuples represent scope, member context,
documents, candidate/verified facts, dependency versions, receipts and projections.
Distinct enums represent facts, identity, verification, policy, calculation,
readiness, outcomes, lifecycle and escalation. None is reduced to a boolean status.
Strict Pydantic models reject coercion and unknown input fields; boundaries revalidate
even objects created through unchecked model_copy. Domain interfaces have no Any.
Pydantic is used for boundary validation, not as a universal domain base class.

## 5. Candidate → verified promotion

Candidate registration changes workflow metadata only. Promotion requires the
registered primary and source version, exact supported field/page, MATCH identity,
valid currency/type/domain and cross-field date checks. Unknown/ambiguous categories
remain unverified. The trusted fixture adapter supplies independent source fields;
an LLM must never supply both evidence authority and the candidate.

Promotion atomically registers FactValidationReceipt and a distinct VerifiedFact.
Receipt IDs, issuer, scope, source references, method, typed value, timestamp and
dependencies are retained. Rejected promotion raises a controlled error and leaves
the trusted state unchanged; P2 has no separate rejection audit-event service.
Public model construction alone never registers authority. Clock and ID factories
are injectable for deterministic tests.

## 6. Revision model

Evidence revisions monotonically advance on material changes or challenges;
workflow versions advance on candidate/receipt/turn commits. Callers supply an
expected evidence revision for material claim commands. A shared repository lock
serializes compare/check/publication. Workflow-only explanations do not expire an
otherwise valid permit. Fact receipts may retain earlier source revisions if their
source dependencies are unchanged; downstream decision receipts must bind the exact
current evidence revision. Resume validates a trusted checkpoint handle and heads.

## 7. Dependency and invalidation model

The canonical versioned fingerprint covers scope, revision and an ordered dependency
vector: member, primary linkage, document content, verified fact records, challenges,
corpus, service-year history, ledger and core version. Receipt references additionally
bind the exact resolution/assessment/calculation chain. Hash equality is not issuer
authentication; the in-memory store recognizes only the exact issued record.

One central invalidation plan advances revision, preserves facts with unaffected
source dependencies, clears derived current references, revokes permits, blocks
readiness and marks old decisions superseded. Policy/history refresh uses this
boundary. Reservations invalidate other affected pending claims in the same atomic
publication. Read/resume/gate/writer checks detect missed external notifications.
Unrelated member claims and explanation turns are retained. Downstream derivations
are conservatively invalidated together, as allowed by P1; selective reuse is deferred.

## 8. Temporal policy resolver

BASE, AMEND, PARTIAL_AMEND, REPLACE, REVOKE and RESTORE operate on named structured
components. Half-open service-date intervals, explicit target lineage, scope and
authorized precedence determine the result. There is no LLM, retrieval score, filename
order or largest-ID fallback. Results retain per-component source chains, transformations,
discarded candidates/reasons, missing components and conflicts.

Partial changes preserve independent components. Replacement requires full named
scope. Revocation and expiry leave gaps; restoration explicitly names the historical
snapshot. Invalid topology, unauthorized delegation or malformed parameters fail
closed. FAQ content is excluded. Normalized fixtures come exclusively from P1 and
are reproducible from its registry, with normalized source hashes and section IDs.

## 9. Verification and eligibility

Assessment consumes registered verified facts, member identity, primary/support
links, complete authoritative rules and complete member-year history. Missing history
is not zero. It issues separate document and verification receipts with typed reasons,
receipt references, used allowance and eligibility verdict. ELIGIBLE assessment
precedes calculation. Proven ineligibility can finalize only with its explicit
NOT_APPLICABLE calculation disposition; missing evidence cannot produce denial.
Review-required cases never receive a final authorization.

## 10. Calculation engine

Only Decimal enters the pure engine. Strings normalize at validation boundaries;
floats, non-finite/negative values, excess scale and unsupported currency/rounding
are rejected. Money is bounded technically and has at most two decimals; copay
has at most six. Local precision is 40 and rounding is final ROUND_HALF_EVEN.

For synthetic XCU: B=min(paid,item_cap), N=B*(1-copay),
R=max(0,annual_cap-used), result=round_half_even(min(N,R),0.01).
The trace records eligible amount, each reduction, remaining allowance before/after,
caps and final amount. Settled history plus active reservations are deduplicated by
claim ID; reversals are excluded. The pure calculator creates no decision authority.
The service issues CalculationReceipt only after current finalizable assessment.

## 11. DecisionAuthorization

The immutable stored permit binds issuer, principal/session/claim/member scope,
evidence revision, full dependency fingerprint, document/policy/verification/calculation
receipt IDs, workflow issuance version and exact outcome/amount/currency digest.
Constructed or copied permits are untrusted. Lifecycle is ISSUED, CONSUMED or REVOKED.

## 12. DecisionGate

The gate validates every receipt against the store, issuer, revision, dependency
heads and exact lineage. MATCH, complete policy, verified document/assessment and
the appropriate calculation disposition are mandatory. Readiness flags summarize
this result and cannot substitute for proof. No graph implementation is needed to
test premature/direct calls.

## 13. DecisionWriter

write(scope, authorization) accepts no independent outcome. It rechecks the current
chain and permit under the transaction lock, writes an immutable record, consumes
authorization and reserves member-year allowance in one publication. Retry returns
the same current record; stale/revoked/foreign/forged authorization is rejected.
Supersession preserves audit history and reservation, and blocks automatic readjudication.
Explicit financial reconciliation remains a separate P3 concern.

## 14. Read-only conversation boundary

ConversationProjection contains the current message, turn version, safe fact views,
eligibility, calculation/decision views, reason codes and descriptive allowed actions.
Nested records are frozen; collections are tuples. There are no raw documents,
member names, writers, stores, callbacks, patches or consumable authorizations.
validate_projection rechecks context immediately before future emission. No LLM
generator, reducer, response draft parser or factual prose evaluator exists yet.

## 15. Tests added

Tests cover supported/rejected promotion, identity mismatch/inconclusive, immutable
provenance, stale revisions, checkpoints, exception-before-publication, temporal
boundaries and invalid topology, delegation, exact money/caps/rounding, missing and
mixed receipts, forged outcomes, direct premature calls, replay, supersession,
pre-existing unverified amounts, dependency drift and nested projection mutation.
A real two-thread race permits only one allocation against the observed ledger version.
Hypothesis exercises financial bounds/monotonicity, event ordering and mutation sequences.
Fixture tests reproduce normalized policy bytes and validate source hashes.

## 16. Test results

125 tests passed, no failures/errors/skips. Coverage is 92.35% including branches
over application code (package initializer docstrings excluded); configured minimum
is 85%. Gate coverage includes all its statements. Coverage measures execution,
not correctness of every possible input.

The final isolated run used `python -m pytest --basetemp=.local/p2-pytest --cov
--cov-report=term-missing -q` after creating the `.local` directory. The sandbox
could not access the platform's existing default pytest temporary root. A separate
run under coverage also exposed Hypothesis's default 200 ms timing deadline;
functional properties now use deterministic generation and no timing assertion.
All examples remain enabled. These environment/timing failures are recorded here,
not counted as passing runs.

Five targeted mutants were detected: removing candidate source support, assessment
status, revision binding, atomic authorization invalidation or response immutability.
This is a small explicit guard-removal suite, not an exhaustive mutation score.
There are no skipped tests and no reported E2E/LLM benchmark results.

## 17. Type and lint results

mypy strict targets Python 3.11 syntax/types across 37 application source files;
no errors. Ruff lint and format checks cover authored code and tests. Runtime
validation uses CPython 3.12.5 on Windows; Python 3.11 execution and other platforms
have not been verified. The development lock pins installed transitive versions,
but does not contain artifact hashes or lock the optional wheel build backend.

## 18. P1 invariant coverage

| Invariants | P2 enforcement and practical boundary |
| --- | --- |
| I-01 | Principal/session/claim/member scope equality; real authentication is P3 |
| I-02 | Strict input models, no public receipt/state patch API; trusted Python composition owns service capabilities |
| I-03–I-06 | Receipt chain, eligibility before arithmetic, explicit gate permit, atomic writer and idempotent current-record lookup |
| I-07–I-08 | Central invalidation, immutable historical records, no numerical shortcut |
| I-09 | Pre-identity promotion blocked; exact ID and canonical full name; no fuzzy fallback |
| I-10 | Explicit primary, support identity/receipt/event/date checks; ambiguous uploaded-primary reconciliation is P3 |
| I-11 | Complete required components, authoritative temporal lineage, conflicts/gaps fail closed |
| I-12 | No knowledge writer exposed; actual knowledge flow/graph absent |
| I-13 | Complete history required; member-year reservations/deduplication and race tests; MCP pagination/transport is P3 |
| I-14 | Human-review verdict blocks finalization; review-case creation/idempotency is P3 |
| I-15 | Bounded exact Decimal arithmetic, final policy rounding and financial properties |
| I-16 | Minimized immutable facts/calculation/decision projection; generated prose validation is later |
| I-17 | Trusted in-memory checkpoint head validation; serialization, migrations and durable reset/delete absent |
| I-18 | Distinct candidate and verified types; registered deterministic promotion receipt |
| I-19 | Gate-owned authorization, exact chain binding and graph-independent writer validation |
| I-20 | Atomic invalidation/publication, member-year head updates, stale load/resume checks and supersession |
| I-21 | Detached immutable response views, no writer capability, stale emission check |

No P1 invariant was removed or relaxed. Missing external-layer enforcement is
explicitly deferred, not represented as a production guarantee.

## 19. Sanitization results

See [sanitization_p2.md](sanitization_p2.md) for the actual scan scope and findings.
No private implementation, endpoint, prompt, fixture or evaluator was imported.
The original project was treated as read-only; P2 execution used the public skeleton
and an isolated staging copy. VCS operations are read-only inspection only.

## 20. Known limitations

- Single-process memory store; no durable restart, distributed transactions or payments.
- Receipt trust is in-process registration, not a serialized signature or hostile-code sandbox.
- Normalized synthetic source fields are trusted fixture inputs, not OCR or authenticity proof.
- Only the authored one-item XCU benefit domain is supported. Unknown policy semantics fail closed.
- Ambiguous primary reconciliation, reused receipt discovery across claims, real document decoding,
  integration failures/pagination and all ten member integration roles remain P3 work.
- A superseded reservation is retained and blocks readjudication; there is no automatic release API.
- No web authentication, MCP review operation, actual graph, RAG or conversational generation.
- No measured conversational relevance, PII leakage or end-to-end success rate.
- Dependency/platform execution and license review are narrower than a production release audit.

## 21. Architectural decisions and trade-offs

Frozen dataclasses keep domain code independent; Pydantic validates runtime input.
Frozen structures must be deeply immutable: there are no mutable maps in projections.
One in-memory lock/root publication gives simple, testable transaction semantics
before a durable adapter. Conservative downstream invalidation favors safety;
source-independent facts remain reusable under explicit dependency checks.
Policy expiry does not implicitly restore old rules. Missing evidence produces
pending/review, not a denial or approved zero. No generated text drives a verdict.

Implementation references: [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/),
[Decimal](https://docs.python.org/3/library/decimal.html) and
[Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html).
Dependencies supply libraries only; the domain implementation is newly authored.

## 22. Human review

Review the deterministic contracts, synthetic policy normalization/expiry semantics,
invariant coverage and in-memory trust model before P3. License choice and dependency
notice review remain prerequisites to later publication. No blocking P1 contradiction
was identified. No automatic commit or phase advancement is requested or performed.

## 23. Recommended P3 scope

Implement synthetic member/history/review adapters, fixture document decoding and
candidate provenance, explicit ambiguous-link/duplicate-receipt handling, authenticated
scope binding, durable repository/ledger with versioned reconstruction, idempotent
reconciliation and restart/failure tests. Preserve the P2 receipt chain as the sole
decision boundary. Leave full graph, retrieval and conversational generation to
their planned phases. Stop here for human review.
