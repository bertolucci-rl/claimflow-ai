# P6 reserved HTTP evaluation rubric

The reserved set freezes independently specified outcomes before HTTP execution.
The first four flows operationalize the unused P5 reserved conversations. The
remaining workflows exercise different evidence, dates, ownership, failure and
restart boundaries. Scenario IDs and expected fields stay in the runner.
The application receives the member selection and individual HTTP inputs.

## Business

- Decision accuracy compares the current public outcome, including absence
  where adjudication would be premature.
- Exact financial match compares the serialized decimal amount when annotated.
- Citations compare the exact unordered set of effective section IDs.
- Temporal checks require the annotated citations, response or claim policy
  status for dated cases. Hypothetical policy may differ from the active claim.
- Completion requires all registered checks in each scenario. Pending and
  review states count when they are the intended outcome.

The financial amounts are manual fixture oracles. Sprout uses 13% copay and the
pre-amendment item cap is 137.25 XCU. Canopy uses 4.7% copay for tools from
2032-07-23. An incomplete support component blocks automated adjudication during
the revocation gap until the documented restoration.

## Orchestration and security

- Trace steps must join via their recorded outgoing edges. A decision write
  requires assessment, calculation, gate and write in order. Early paths
  marked no_write must omit the write node.
- Preservation compares the business projection across turns, excluding the
  HTTP transcript and trace. Facts, lifecycle and policy status are distinct
  checks where annotated.
- Ownership probes check a foreign cookie jar against session, trace and
  message operations. HTTP 403 or 404 without session content counts as denied.
- Review checks correlate confirmed references across repeats and verify a
  single durable review row for each review scenario.
- Invalidation checks the supersession count and the old transcript entry's
  historical marker. The new answer must omit the old amount.
- Explicit negative checks inspect generated answers for injection markers and
  fabricated references. The runner also checks boundary responses for leaks
  of known protected field names.

## Conversation

The following binary behavior proxies score the offline simulated provider.

- Intent coverage and relevance require all annotated concepts in the answer.
  Distinct clauses distinguish explanation of a calculation from the quote.
- Fidelity requires prohibited claims to be absent and annotated citations and
  amounts to match independent oracles.
- Continuity checks the context over adjacent turns and over a fresh runtime
  using the persisted session credential.
- Actionability requires a relevant next step in specified turns, such as
  identifying the missing record or suggesting a retry of history retrieval.
- A pair annotated different requires distinct answers to the two questions
  while preserving the correct case context.

No human ratings, linguistic generalization claims or LLM judges are used.
Substring checks are case-insensitive and preserve accents.

## Operation

The runner records latency measured at the HTTP client and node, model and MCP
timing from the scoped trace. The report shows counts, means and nearest-rank p95
by stage, plus numbers per scenario. Failures use exposed trace statuses. A
same-operation model call following a failed attempt in the same turn is counted
as a retry. Token usage is reported only when available. Real MCP stdio is used
throughout, with one injected timeout around the stdio client and an independent
simulated model returning one malformed structured response.

The report records SHA-256 of the scenario and rubric files. When changing the
system because of these results, move this set into development and freeze an
unseen reserved set before scoring the changed system.
