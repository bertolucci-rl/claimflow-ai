# Sanitized audit inventory

The audit inspected a local predecessor as read-only reference. The public
inventory intentionally uses opaque audit IDs: original names, paths, people,
private URLs, corpus titles, hashes and commit messages are excluded here.
A private path-to-ID manifest was retained outside this project for owner review.
No private mapping or source extraction belongs in this repository.

## Scope and evidence

129 project artifacts were classified individually in `audit_inventory.json`.
The scope includes tracked artifacts, environment-file presence, local settings
and untracked logs. Virtual environment dependencies, Git internals and generated
bytecode are excluded from semantic classification; Git history was read to
separate the initial package from subsequent additions. Sixteen supplied documents
were text-extracted for local analysis. The environment secret values were not
printed or used. No predecessor program, test suite, evaluator or integration was
executed. Static analysis is not a fresh reproduction of reported evaluation
failures. No complete final evaluation report was available in the audited files;
the two reported failures are owner-provided feedback, supported by code inspection.

History establishes when a file appeared, not ownership or permission to publish.
Initial package assets were clearly distinguishable from later application layers.
Even a later authored file can contain supplied rules, constants, schemas and
examples. Therefore no existing code file is approved for direct reuse.

## Classification

| Category | File count | Treatment |
| --- | --- | --- |
| SAFE_TO_REUSE | 0 | Generic concepts only; no file-level permission inferred |
| REWRITE | 68 | Application mechanisms, ingestion, tests and infrastructure boundaries |
| REMOVE | 60 | Supplied documents/data/evaluator/server/contracts, derived indexes, logs and credentials |
| UNCERTAIN | 1 | Untracked assistant-local settings; excluded until provenance is known |

Every file has an ID and category in the JSON inventory. REMOVE means exclude
from the new project, not delete from the predecessor. UNCERTAIN defaults to no
reuse. Existing local modifications and logs were preserved.

## Module-level assessment

| Family | Observed mechanism | Classification and redesign |
| --- | --- | --- |
| Shared state and agent contracts | Typed state, structured proposals, explicit handoffs | REWRITE: owned submodels, commands and revision-bound receipts |
| Supervisor graph/service | Four-node StateGraph, projected payloads, in-memory checkpoints and shared operation lock | REWRITE: separate assessor/gate/writer; durable scoped checkpoints and per-claim concurrency |
| Triage/context routing | LLM intent plus domain-specific continuation markers | REWRITE: current-turn semantic interpretation with constrained routing |
| Document agent/pipeline | Byte decoding, text/OCR, structured extraction, SafeDocumentView, primary/support links and reconciliation | REWRITE: restricted evidence store, field allowlists, exact synthetic identity and independently validated links |
| Policy specialist | Retrieval, temporal resolution, interpretation, parameter binding and calculation orchestration in a large module | REWRITE: split resolution, verification, calculation and explanation |
| Normative parser/resolver | Events, partial components, shadowing and dependency errors | REWRITE: explicit authored event registry; no inherited parser patterns or rules |
| Retrieval | BM25, dense search, RRF, structural reranking, category complements and closure | REWRITE: generic mechanics preserved conceptually; fresh schema and catalog |
| Calculator | Pure Decimal function, validation and rounding | REWRITE: independent formula, synthetic units and explicitly selected rounding |
| Guardrails | Session scope, output invariants and identifier regexes | REWRITE: authorization plus minimized projections; provenance-aware protocol handling |
| MCP client | Typed normalization and distinct transport/tool errors | REWRITE: new tools, schemas and local synthetic adapter |
| Supplied MCP server | Ready-made server and supplied member fixtures | REMOVE completely; do not fork it |
| API/provider contracts | Supplied HTTP schema and gateway adapter with later runtime wiring | REMOVE supplied contracts/adapter; independently design API and provider port |
| Ingestion/persistence | Structured chunking, checksums, persisted index and migration | REWRITE mechanics; REMOVE all existing derived artifacts |
| Tests | Unit/graph/integration coverage with private taxonomy, fixtures and constants | REWRITE independent tests; no inherited expected answers |
| Evaluation/training package | Supplied conversations, scoring scripts, answer keys and model gateway coupling | REMOVE; independently authored public evaluation plan |
| Runtime/build config | Container packaging and environment integration | REWRITE from future dependency lock; REMOVE original endpoint/credential values |
| Documents/data/logs | Original source prose, attachments, personas, cached text and traces | REMOVE even where the original data itself was fictional |
| Local assistant settings | Origin and embedded permissions not established | UNCERTAIN; not read as authority and not copied |

## Engineering capital worth preserving

Conceptually SAFE_TO_REUSE: explicit handoff contracts, pure deterministic
calculations, Decimal, evidence provenance, session isolation, structured model
outputs, pre-identity quarantine, subsequent reconciliation, primary/support
document linkage, sparse+dense retrieval with fusion, dependency closure,
component-level temporal composition, bounded integration errors and layered
tests. These are general mechanisms. New implementations need review, tests and
appropriate attribution to any actual third-party code or dependencies used.

## Architectural evidence and limitations

The graph has preflight checks and the finalizer requires a normative payload;
it would be inaccurate to claim that no checks exist. However, assessment and
calculation are bundled inside the policy specialist, mutable state carries money,
and the finalizer lacks a separately owned, revision-bound verification receipt
and decision permit. This supports the stronger proposed fail-closed boundary;
it does not establish that every run of the previous implementation is unsafe.

Response construction is concentrated in finalizer helpers with branches on
reason codes, current-message markers and prior decisions. That confirms the
coupling behind the reported conversational problem. Some existing tests exercise
distinct responses and current-turn questions, but do not prove broad relevance.
The future evaluator will vary intent while holding workflow state constant.

Additional redesign concerns: in-memory persistence is not restart durability;
one global operation lock serializes unrelated sessions; fuzzy name-token matching
cannot serve as strong identity verification; a sanitized model retaining free
text needs stronger projection checks; a protocol regex needs field provenance;
the small graph's language-model policy module has too many responsibilities.
