# Synthetic MCP contracts

`claimflow_mcp` serves locally authored synthetic fixtures over UTF-8 stdio.
The client negotiates MCP 2025-11-25. The server advertises typed input and
output schemas through `tools/list` and supplies structured results.

| Tool | Input | Validated output | Effects |
| --- | --- | --- | --- |
| get_member | Member ID and reference date | Registry record, status and versioned provenance | Read only |
| get_claim_history | Member ID, benefit year, optional cursor and page size | Scoped entries, currency, completeness, next cursor and versioned provenance | Read only |
| open_review_case | Principal, session, claim, member, revision, one reason, evidence references and idempotency key | Protocol, OPEN status, correlated request and creation time | Idempotent synthetic write |

The trusted launcher supplies the authorized scope when starting the server.
Review arguments must match all four scope fields. Read arguments must match the
member. The application validates response schema, request correlation and the
pinned source revision. Only complete, consistent history is published.
Member lookup distinguishes FOUND, NOT_FOUND, INACTIVE and PARTIAL. History
distinguishes complete empty results, unavailable data and malformed responses.
Tool errors carry a code and disposition. Lost or uncorrelated write responses
can produce UNKNOWN_WRITE_OUTCOME. Review confirmation requires the saved request
and a valid correlated result for the current revision.

The stdio client bounds each tool call. The caller controls retries. The app
persists a stable request before calling the review tool and reuses it on retry.
The server guarantees a unique case per scoped claim revision and reason in
SQLite. Changed arguments under the same key produce IDEMPOTENCY_CONFLICT.
Replay returns the original reference and creation timestamp. Case creation
records a review operation with no authority over assessment or payment.

In P5 the graph confirms the member of the authorized scope before lookup. It
fetches history for the verified service year and checks the evidence revision
again before applying the result. A turn that asks for review status reads
the scoped confirmation. The review branch opens a case only after assessment.

The app's local decision ledger overlays committed reservations on complete MCP
history and deduplicates by claim reference. Decision commit checks the observed
history version and member-year reservation version. This defines demo concurrency
without pretending the three MCP tools provide an external payment transaction.

Review references use a typed CF-REVIEW namespace. Only references returned by
the tool and stored for this claim may appear publicly. A user-provided string
that looks like a reference remains untrusted. PII filters must consider field
provenance as well as shape; they must neither redact every legitimate protocol
nor allow an arbitrary sensitive identifier through a protocol-shaped field.

## Synthetic member scenarios

Vexa: active, empty history. Oru: membership ended before a later claim. Nemi:
Canopy plan comparison. Talvi: prior settled claim. Zeru: annual allowance partly
used. Ivalo: receipt with another member's identity. Kivu: incomplete identity.
Rexo: missing plan in registry response. Umi: unavailable history. Welo: high-cost
adaptation review. These are scenario roles, not special-case runtime logic.

## Protocol references

The implementation covers the lifecycle, stdio and tools needed by the local demo.
See the [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
and [tool contracts](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
