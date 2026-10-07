# P3 retrieval architecture

**RETRIEVAL FINDS EVIDENCE. RETRIEVAL DOES NOT DECIDE.**
**The LLM interprets. Deterministic systems validate and decide.**
No LLM is called in P3. Existing P2 core source files and APIs are unchanged.

```mermaid
flowchart TD
    S[Authored Markdown and structured metadata] --> P[Parse and validate]
    P --> N[Normalize authoritative events]
    N --> R[Validated policy registry]
    P --> C[Section chunking]
    C --> B[BM25]
    C --> D[Local MiniLM embeddings]
    B --> F[Reciprocal Rank Fusion]
    D --> F
    F --> E[Untrusted evidence candidates]
    E --> V[Exact registry reconciliation]
    R --> V
    V --> CL[Structural normative closure]
    CL --> A[Authoritative policy evidence]
    R --> T[P2 temporal resolver and mandatory rules]
    A --> T
    T --> K[Read-only knowledge evidence bundle]
    T --> PR[P2 registered policy receipt in claim scope]
    PR --> Q[Existing verification calculation gate writer]
```

## Search and authority

BM25 uses NFKC normalization, casefold, Unicode word tokens and intact hyphenated
or underscored identifiers plus their components. It has no stemming, stop-word
list or language-specific aliases. Defaults are k1=1.5 and b=0.75; positive-score
hits only, configurable top-k, deterministic chunk-ID tie breaking. Exact IDs
are searchable without becoming an authority shortcut.

Dense retrieval uses the Apache-2.0
[all-MiniLM-L6-v2 model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2),
revision `c9745ed1d9f207416be6d2e6f8de32d1f16199bf`, with local
[ONNX Runtime CPU inference](https://onnxruntime.ai/docs/get-started/with-python.html).
The encoder has 384 dimensions; masked mean pooling and L2 normalization follow
the model card. Tokenization truncates at 256 wordpieces. The model is English;
multilingual behavior is not evaluated. Backend identity includes file hashes and
ONNX/tokenizer/NumPy versions. `EmbeddingBackend` is replaceable, and the deterministic
hash backend is explicitly test-only. Exact cosine search is sufficient for 21 chunks;
ANN would add approximation and operational complexity without a scale requirement.

RRF adds `1/(60 + rank)` for each source occurrence. Candidate depth is 10 per
method, with final top-k=5 in evaluation. Missing occurrences contribute zero;
raw score scales are never averaged. Traces retain original hits/scores/ranks and
each contribution. Source metadata never modifies ranking or policy precedence.

No reranker was implemented. Hybrid Recall@5 improved over both individual methods
on the measured small corpus. A cross-encoder would add another model, CPU pass,
memory use and dependency surface. No reranker experiment was executed and no
quality/latency benefit is claimed. A later ablation on a larger, independently
labeled set could justify it; this is a complexity decision, not proof that
reranking cannot help. BM25 still has the strongest measured Recall@1.

## Reconciliation, closure and temporal integration

`RetrievalEvidenceCandidate` is distinct from P2 facts and receipts. Reconciliation
requires exact equality with the canonical registry chunk, including prose, source
type, authority, dates and fingerprints. Stale/forged payloads fail. FAQ remains
informational, even if its score exceeds every normative source.

Closure traverses explicit relationships in both directions to a fixed point,
including base, amendments, replacement, revocation and restoration. Directed
cycles are rejected at registry construction; visited sets bound expansion.
The receipt carries seed sections, traversed relations, included sections/policies,
section provenance, event effective intervals, corpus and closure fingerprints.
Closure is historical structural membership, never a statement of applicability.

Only registry-issued evidence objects are accepted by the P3 resolver interface.
Copies/hashes do not convey issuance authority. Weak references avoid retaining
all past requests. This is an in-process capability convention, like P2; arbitrary
Python with access to internal objects is outside the trust model.

The resolver uses the complete authoritative registry, including independent
mandatory components absent from top-k. `mandatory_registry_sections` distinguishes
this deterministic lookup from retrieval closure in the knowledge bundle. Retrieval
quality metrics are measured BEFORE this complement, avoiding inflated recall.

Knowledge assembly requires explicit date, plan and benefit for temporal resolution;
it does not infer them from prose or default to today's date. Missing retrieval,
missing authoritative seeds, incomplete context and normative gaps remain explicit.
It produces data only, with no answer generator or claim mutation capability.

The trusted `resolve_claim_policy` adapter activates the registry through existing
`Repository.update_corpus` and invokes `AssessmentService.resolve_policy` under
the existing lock. It derives scope/date/benefit from verified P2 facts, not the
knowledge query. Corpus changes invalidate old receipts/permits through P2's
unchanged API. Retrieval cannot pass values into calculation or the gate. Even
empty retrieval can coexist with a complete deterministic registry lookup; that
does not mint verified facts, eligibility or decision authority.

## Trace privacy and operational boundaries

Detailed typed results/bundles serialize for explicit debugging and evaluations.
They contain query/corpus text and must not be emitted as default telemetry.
`safe_summary` and `safe_trace` omit raw query/text and the query fingerprint
(short-query hashes can be dictionary-attacked), retaining identifiers, ranks,
closure and resolution status. No automatic telemetry sink is installed.

The loaded registry/index are an immutable logical snapshot. Editing files on
disk requires intentional reload/rebuild; there is no file watcher. The claim
adapter handles corpus activation/invalidation but introduces no durable storage,
transport authentication, graph, agent, service, OCR or payment operation.
