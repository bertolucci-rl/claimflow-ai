# Independent MCP and data plan

`claimflow_mcp` is a future small server over locally owned synthetic fixtures.
Default demo transport is stdio; a later local HTTP adapter may use independent
scoped credentials. There is no private endpoint, inherited tool schema or live
credential. P1 contains specifications and seeds, not a running server.

| Tool | Input | Validated output | Effects |
| --- | --- | --- | --- |
| get_member | member_id, as_of_date | member ID, display name, plan, active interval, registry version | Read only |
| get_claim_history | member_id, benefit_year, optional cursor | scoped entries, currency, completeness, next cursor, history version | Read only |
| open_review_case | claim_ref, revision, reason_code, evidence_refs, idempotency_key | review_case_ref, OPEN status, accepted revision | Idempotent synthetic write |

Transport identity/scope is server-owned context, never a trusted user-supplied
member assertion. Inputs and outputs reject extra fields and enforce types,
bounded lengths, enum values and matching member scope. A history result is
usable only after all pages arrive and consistency/version checks succeed.
Errors are distinct: NOT_FOUND, UNAUTHORIZED, TIMEOUT, UNAVAILABLE, INVALID_RESPONSE,
CONFLICT and UNKNOWN_WRITE_OUTCOME. No exception maps to a fabricated member,
empty history, approval or confirmed review reference.

Read operations may retry transient failures with bounded backoff. Writes retry
only with the same idempotency key; changed arguments under that key are rejected.
The server maintains a durable uniqueness record. If a response is lost after
write success, replay returns the original reference. Opening review never
adjudicates the claim or changes the payment ledger. No payment tool is planned.

The app's local decision ledger overlays committed reservations on complete MCP
history and deduplicates by claim reference. Decision commit checks the observed
history version and member-year reservation version. This defines demo concurrency
without pretending the three MCP tools provide an external payment transaction.

Review references use a typed CF-REVIEW namespace. Only references returned by
the tool and stored for this claim may appear publicly. A user-provided string
that looks like a reference remains untrusted. PII filters must consider field
provenance as well as shape; they must neither redact every legitimate protocol
nor allow an arbitrary sensitive identifier through a protocol-shaped field.

## Planned member scenarios

Vexa: active, empty history. Oru: membership ended before a later claim. Nemi:
Canopy plan comparison. Talvi: prior settled claim. Zeru: annual allowance partly
used. Ivalo: receipt with another member's identity. Kivu: incomplete identity.
Rexo: missing plan in registry response. Umi: unavailable history. Welo: high-cost
adaptation review. These are scenario roles, not special-case runtime logic.

## MCP reference

Tool schemas and structured tool results will follow the selected SDK/protocol
version. Compatibility and capability negotiation must be tested in P3.
[Official MCP tools specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools).
