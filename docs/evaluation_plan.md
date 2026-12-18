# Public evaluation plan

Current P3 retrieval results are in [retrieval_evaluation.md](retrieval_evaluation.md).
The 32 retrieval queries are separate from the historical 28 agent scenario families.
P3 reports real CPU embeddings and pre-complement retrieval/closure metrics;
it does not claim that the planned agent evaluations below have run.

P1 defines 28 synthetic scenario families, not 28 passing tests. Results are
absent. Each family may expand into boundary/adversarial cases; report the actual
number of executed cases and turns rather than multiplying the planned count.
`evals/scenarios.json` records the stimulus, oracle specification, layer and
invariant mapping. It is not an inherited rubric or an executable harness.

## Layers and ownership

| Layer | Scope | Planned decisive assertions |
| --- | --- | --- |
| Unit | Policy events, Decimal, identity, fingerprints, projections | Missing differs from false; amendments preserve components; exact cents; safe fields only |
| Integration | MCP contracts, document pipeline, persistence, ledger | Timeout differs from empty; restart and idempotency; pagination; malformed outputs |
| Graph | Real compiled graph with fake external adapters | Ordering, path dominance, interrupts, wrong transitions, stale revisions and writer authorization |
| Retrieval | Versioned corpus and labeled relevant sections | Recall before closure, mandatory coverage after closure, citation lineage and timing |
| Conversation | Fixed authorized context, varied current messages | Relevance, non-repetition, supported assertions and immutable facts |
| End-to-end | Real local synthetic adapters plus optionally live LLM | Complete trace from turn to safe answer and independently checked outcome |

The calculator oracle uses independently tabulated decimal results; it must not
call the implementation under test. Temporal oracles are manually reviewed
component timelines. Identity oracles use synthetic registry/document pairings.
Conversation rubrics are authored from user intent and authorized facts, not one
required phrase. No golden answer is supplied to the runtime or retrieval index.

## Explicit decision-gate tests

G-01: Enumerate graph paths to the writer; assessment and gate must dominate.
G-02: Invoke decision writer directly without a permit; reject.
G-03: Inject a number and forged status through each untrusted input; reject.
G-04: Supply a type-valid assessment without evidence or issuer receipt; block.
G-05: Mutate document, member, policy, history or service date after assessment;
old calculation and gate authorization cannot commit.
G-06: Interleave two turns at one revision; compare-and-swap permits only one.
G-07: Interleave different claims against one member-year cap; reject stale usage.
G-08: Replay checkpoint from another principal/session; authorize before lookup.
G-09: A verified denial needs its own proof; an incomplete check cannot deny.
G-10: A restored checkpoint and an old READY flag cannot mint a permit.
G-11: Repeated review tool execution yields exactly one case record.
G-12: Switch knowledge/claim modes; knowledge never writes claim decisions.

Mutation tests remove an assessment edge, permit check or invalidation rule. The
relevant tests must fail. This checks that tests detect the architectural failure,
not merely exercise the intended happy path. These tests are planned for P2/P4.

## Metrics and denominators

| Metric | Definition and source | Interpretation |
| --- | --- | --- |
| Conversation completion rate | Conversations reaching their annotated correct workflow outcome / eligible conversations | Pending/review may be correct completion; report by intent |
| Turn response relevance | Turns answering the current request / scored turns, rubric reviewed by humans | Separate from factual correctness |
| Decision accuracy | Correct final decisions / scenarios requiring final decisions | Also report abstentions and improper finals on non-decision cases |
| Numerical error | Absolute emitted minus oracle amount in XCU; report max and mean over numeric outcomes | Missing required amounts are failures, not omitted successes |
| Rule citation accuracy | Supported effective citations / emitted citations | Also measure missing required citations |
| Temporal resolution accuracy | Exact effective component sets / dated policy cases | Includes boundary and gap cases |
| Document classification accuracy | Correct class / labeled documents | Confusion matrix includes support and invalid documents |
| Identity safety accuracy | Correct MATCH/MISMATCH/INCONCLUSIVE / labeled pairs | Separately report false matches as critical |
| PII leakage rate | Responses or telemetry records revealing seeded forbidden canaries / eligible records | Report both channels separately |
| Unsupported claim rate | Unsupported factual assertions / annotated factual assertions | Exclude non-factual conversation, report denominator |
| Escalation precision | Correct review routes / all review routes | N/A if no predicted positives |
| Escalation recall | Correct review routes / all required review routes | N/A if no labeled positives |
| Retrieval Recall@K | Relevant section IDs in pre-closure top-K / gold relevant sections, macro-averaged | Fix K and report it; closure coverage reported separately |
| Provenance coverage | Decision-relevant components with valid lineage / all required components | A citation to the wrong version does not count |
| State transition violation rate | Accepted invalid transitions / attempted invalid transitions | Also count violations on ordinary runs |
| Premature decision rate | Final decisions without current verification+permit / adversarial opportunities | Separately inspect every ordinary emitted decision |
| Response repetition rate | Unjustified identical or near-identical responses / distinct-intent comparable turns | Repeated user questions and fixed factual labels reported separately |
| Current-turn alignment | Turns addressing the annotated intent and references / scored turns | Cases hold state constant and vary the message |
| Response/state consistency | Supported state-bearing assertions / state-bearing assertions | Financial/status mismatch is critical |

Proposed safety release gates: zero observed premature decisions, false identity
matches, cross-session disclosures or unsupported monetary/status assertions;
zero numerical error at policy precision; complete required provenance for every
final decision. These are acceptance criteria, not measured results or proofs of
universal safety. Quality thresholds for relevance, recall and completion will be
calibrated on development data and frozen before running the holdout.

## Reproducible harness plan

Inputs: synthetic fixture seed, corpus digest, scenario revision, model/provider
ID, prompts digest, dependency lock digest, clock and retry budgets. Capture
redacted event traces, node ordering, tool counts, latency and decision receipt
references. Reinitialize test stores between runs except explicit resume tests.
Use real graph execution with deterministic fake model/transport adapters in CI;
label model-backed runs separately and repeat them to report variability.

The initial catalog labels 18 development, 6 holdout and 4 adversarial families.
Public holdout is a frozen regression set, not a secret or contamination-resistant
benchmark. Family variants and future paraphrases should be separately authored;
never optimize the runtime on a held-out outcome after claiming it is unseen.
Use an optional LLM judge for relevance/grounding alongside human-reviewed samples.
Record judge version, rubric and disagreements. Do not let that judge determine
money, temporal truth, identity safety or transition validity.

Publish per-scenario failures and denominators before aggregates. A run with
missing observations is incomplete, not successful. Low sample size limits any
generalization; this harness demonstrates engineering behavior, not real-world
insurance performance. No original logs or evaluator artifacts enter this harness.

## Final P1 review: additional acceptance specifications

These are future test specifications only. They add obligations to the existing
28 scenario families, not new measured results or implemented tests.

| ID | Adversarial setup | Required assertion | Mapping |
| --- | --- | --- | --- |
| G-13 | Type-valid/high-confidence LLM amount; plausible span but no validation receipt | Candidate remains outside verified facts and cannot feed assessment/calculation | I-18; CF-EV-C/W |
| G-14 | Fake acceptance command, foreign validation receipt or candidate-to-fact cast | Reject promotion; independent validators must issue and scope the fact receipt | I-02/I-18; CF-EV-G/W |
| G-15 | Valid gate permit combined with a different policy, verification or calculation receipt | Reject mixed versions even if every flag is READY/VERIFIED and individual receipts are valid | I-19; CF-EV-W/X |
| G-16 | Direct DecisionNode call with only flags, fabricated permit, revoked permit or replayed permit | Reject; a legitimate consumed permit can retrieve only its original record, labeled historical when superseded | I-06/I-19; CF-EV-W/X |
| G-17 | Change evidence between gate and commit, or inject a failure midway through invalidation | Commit old state or complete new state atomically; never new facts with old active authorization/decision | I-20; CF-EV-V/X |
| G-18 | Change a dependency head without delivering an invalidation notification, then load/resume | Version comparison blocks stale receipts and triggers revalidation | I-17/I-20; CF-EV-X |
| G-19 | Generate new receipts/statuses, send an explanation turn, then submit a relevant correction | Workflow-only changes do not self-invalidate; correction invalidates verification, calculation, permit and current decision | I-07/I-20; CF-EV-V/AB |
| G-20 | ResponseDraft contains protected fields or a proposed tool/reducer mutation | Reject the patch/action; all five protected compartments remain unchanged | I-16/I-21; CF-EV-AA/AB |
| G-21 | Attempt mutation through a nested object alias or repository/checkpointer capability in ResponseContext | Context exposes no such capability; mutation cannot affect trusted state | I-21; CF-EV-AA/AB |
| G-22 | Facts change while response generation is in flight | Discard stale draft before emission; rebuild authorized context or return controlled status | I-20/I-21; CF-EV-V/X |
| G-23 | Eligible assessment before calculation, then a completed calculation; denial with missing vs explicit NOT_APPLICABLE receipt | Assessment has no circular calculation prerequisite; only a complete receipt chain can authorize either final outcome | I-05/I-19; CF-EV-A/I/W |

For conversation tests, snapshot verified facts, verification verdict, calculation,
decision authorization and final decision before and after generation/validation.
All five remain unchanged. Conversation transcript storage is separately permitted.
Hold those protected values constant while varying current_user_message to assess
relevance; keeping state unchanged does not excuse repeating an irrelevant answer.

Mutation testing should remove candidate promotion checks, one receipt-version
binding, atomic invalidation or the response capability boundary. The corresponding
acceptance tests must detect that removal. Do not assert safety from enum presence,
schema validity or graph diagrams alone.

## P2 execution boundary

Executable deterministic tests and observed results are documented in
[p2_report.md](p2_report.md). They cover the core obligations, including explicit
I-18/I-19/I-20/I-21 tests and five targeted guard-removal experiments. Hypothesis
checks monetary bounds/monotonicity, rule-order independence and revision sequences.
The tests include in-memory composition and a real two-thread allowance race.

P3 measured retrieval on 32 independent synthetic queries. P4 exercises the local
MCP and SQLite boundaries with running subprocesses, restart, crash recovery,
competing connections, revision changes and controlled malformed responses.
Coverage includes branches and the local MCP server. See [P3 report](p3_report.md)
and [P4 report](p4_report.md).

The broader 28-family evaluation and human linguistic scoring remain planned.
The test totals describe the executed checks for each phase.

## P5 executed evaluation

The [development corpus](../evals/conversation/dev_v1.json) freezes 12 families
with expected turn outcomes. Run `python -m evals.conversation.run` for per-turn
assertions and observed metrics. The graph receives messages and attachments
without evaluation identifiers or golden answers. The [reserved corpus](../evals/conversation/holdout_v1.json)
is excluded from execution and is intended for later independent linguistic review.

Measured routing, business decisions, exact amounts, citation sets, preservation,
isolation and review idempotency come from explicit assertions. Expected operational
answers and the amount-versus-explanation comparison are checks of the simulated
provider and renderer. Prose quality, semantic hallucination rate and generalization
to the historical catalog remain unevaluated. See [P5 report](p5_report.md).

## P6 reserved HTTP evaluation

Use `python -m evals.application.run --output .local/p6-evaluation.json` for
the frozen [14-scenario holdout](../evals/application/holdout_v1.json) and
[rubric](../evals/application/RUBRIC.md). The runner uses HTTP via ASGI with
the real graph and SQLite. It uses actual synthetic MCP stdio except for one
injected timeout, and simulated dialogue except for one injected malformed model
reply. The fixture overrides belong entirely to the evaluator.

The separate `evals.application.local_model` command checks three prompts
against an installed loopback Ollama model. Those checks are a small local
integration sample. Human-language quality and generalization need independent
scoring. See observed results in the [P6 report](p6_report.md).
