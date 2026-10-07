# P3 — Synthetic Policy Intelligence & Hybrid Retrieval

Execution/review record: 2026-10-07. All changes remain uncommitted for human review.
P4 was not implemented. Nothing was pushed, remotely configured or published.

## 1. Executive Summary

Implemented deterministic policy ingestion, a validated authoritative registry,
BM25, real local dense retrieval, RRF, normative closure, exact reconciliation,
knowledge evidence bundles, temporal/P2 integration, index lifecycle and quantitative
retrieval evaluation. Retrieval finds evidence; retrieval does not decide. The LLM
interprets; deterministic systems validate and decide. No LLM is used in P3.

The initial audit read every requested document and inspected the actual P2 fact,
revision, invalidation, policy, verification, calculation, gate, writer and projection
code. Python is 3.12.5; pyproject retains >=3.11. P2 began with 125 passing tests.
`ingest/` and `app/rag/` were placeholders; the registry plan and normalized fixtures
were already synthetic. The old roadmap assigned integrations to P3 and retrieval
to P4. This user's explicit scope supersedes it; documentation now records the change.

The plan was defined before implementation: finalize public synthetic sources;
separate parsing/normalization/chunking; implement registry and independent indices;
add closure/reconciliation/P2 adapter; measure retrieval and verify safety. No private
implementation or original challenge file was used as an input.

## 2. Files Created

The exact created/modified inventory and SHA-256 digests are in [p3_files.json](p3_files.json).
Created groups:

- `policies/corpus/`: eight Markdown policy documents with structured front matter.
- `ingest/`: `schema.py`, `parser.py`, `normalize.py`, `chunking.py`, `build.py`.
- `app/policy/`: `registry.py`, `retrieval_boundary.py`.
- `app/rag/`: `codec.py`, `contracts.py`, `sparse.py`, `dense.py`, `hybrid.py`,
  `lifecycle.py`, `knowledge.py`, `evaluation.py`.
- `evals/retrieval/`: 32-query dataset, measured results and explicit real-model test.
- `tests/retrieval/`: fixtures and ingestion/registry, search/lifecycle, safety/metric tests.
- `scripts/`: explicit model downloader, real retrieval evaluator and public-tree scanner.
- `requirements-retrieval.lock` and P3 architecture, ingestion, evaluation, sanitization
  and report documents. Model/index/cache artifacts are excluded local outputs.

## 3. Files Modified

README, pyproject, package/policy/ingestion/test navigation, roadmap, architecture,
state-invariant, evaluation-plan and public-sanitization documents now distinguish
implemented P3 behavior from future scope. P1/P2 historical reports, drafts,
normalized fixtures, existing tests and core Python source remain unchanged.
No P2 boundary was bypassed or cosmetically refactored. No protection was disabled.

## 4. Synthetic Corpus

Eight public synthetic documents, 21 stable sections and 20 normalized normative
events describe Velmora Cooperative, LumenKit, Sprout/Canopy and fictional XCU.
Charter: membership, finances, delegation and review. Catalog: three benefit rules.
Evidence: primary and supporting-document requirements. Exclusions: excluded
purposes. Learning update: full catalog amendment. Tool share: specific partial
copay amendment. Evidence cycle: replacement, revocation and restoration. Guide:
three informational FAQ sections with zero normative authority.

The P1 authorship declarations and P2 source-bound normalization were inspected.
P3 builds on those public texts, never private challenge material. Conflicting
overlap is demonstrated by deliberately invalid synthetic test variants that the
registry rejects; the normal corpus has a deliberate revocation gap, not hidden
contradictory authority. General and specific rules coexist with explicit precedence.

## 5. Policy Document Schema

Strict JSON front matter inside Markdown, with document/policy identity, version,
title, synthetic origin/publication intent, authority/source type, issue/effective
dates and explicit events. Events bind stable sections, named components, scope,
action and exact policy/section/event targets. Duplicate JSON keys are rejected.
`action + target` represents relation metadata without redundant arrays. See
[schema and provenance](policy_ingestion.md).

## 6. Ingestion Pipeline

Parse -> validate metadata -> sectionize -> normalize explicit authoritative events
-> validate registry -> chunk prose -> construct indices. Normalization never reads
embeddings, similarity scores or inferred prose semantics. LF-normalized document,
section, chunk and corpus fingerprints detect changes. Deterministic tests compare
repeated output, reordered sources and line-ending variants. Authored prose versus
structured semantics still needs human semantic review.

## 7. Authoritative Registry

Supports BASE, AMEND, PARTIAL_AMEND, REPLACE, REVOKE and RESTORE. The P3 full AMEND
requires all named rule components; the learning rule restates cap and covered plans.
P2's historical fixture stays unchanged. Broken policy/section/event targets,
duplicate IDs, invalid periods, directed cycles, unsupported transformations,
unjustified restoration and ambiguous overlap fail explicitly. Validation enumerates
effective interval boundaries over the finite supported plan/benefit domain.
Known revocation gaps remain INCOMPLETE, never silent fallback to an earlier rule.

## 8. Retrieval Contracts

`RetrievalQuery`, `Chunk`, `RetrievedChunk`, `RetrievalResult`,
`RetrievalEvidenceCandidate`, `RetrievalTrace` and fusion contribution records carry
stable IDs, text, source/authority, issue/effective metadata, event periods, method,
raw score/rank, provenance and fingerprints. Input models are frozen and strict.
Similarity is never policy precedence; none of these contracts is a VerifiedFact,
eligibility verdict, calculation input or authorization.

## 9. BM25 Implementation

In-process exact BM25 with k1=1.5/b=0.75, NFKC/casefold tokenization, intact IDs
and component tokens, no hidden stemming or stop-word list. Top-k is configurable;
zero-score documents are omitted; ties use stable chunk IDs. Tests cover exact IDs,
benefit/document terms, rare tokens, short queries and absent lexical matches.

## 10. Dense Retrieval Implementation

Real local CPU ONNX all-MiniLM-L6-v2, pinned revision
`c9745ed1d9f207416be6d2e6f8de32d1f16199bf`. Masked mean pooling, 384 dimensions,
L2-normalized vectors and exact cosine search. Explicit download is about 91 MB;
files remain ignored under `.local/`. No paid API and no corpus/query upload.
The replaceable backend contract includes model/version, identity and dimensions.
Offline tests use an explicitly fake backend; evaluation uses the real model only.
Optional installed dependencies are pinned separately from the unchanged P2 lock.

## 11. Hybrid Fusion

Deterministic RRF sums reciprocal ranks with constant 60, retaining each source's
rank and contribution. Evaluation retrieves ten candidates per source and returns
five hits. Raw BM25 and cosine scores are never averaged. Duplicates, inconsistent
chunk payloads and invalid rank sequences are rejected.

## 12. Reranking Decision

Not implemented. No reranker experiment was executed and no measured improvement
is claimed. Hybrid already improves Recall@5 on this small corpus, while a second
model adds download, memory, inference and maintenance cost. A future independently
labeled ablation could justify that cost. This is an explicit complexity trade-off,
not an assertion that reranking is ineffective.

## 13. Normative Closure

Registry relationships expand seed sections bidirectionally to a fixed point,
with cycle validation and visited sets. `NormativeClosureReceipt` records seeds,
traversed edges, policies/sections, provenance, per-event intervals and fingerprint.
Future, revoked and historical members of a chain are retained for audit; membership
does not make them effective. Missing independent mandatory rules are supplied by
a separate authoritative registry lookup, not similarity expansion.

## 14. Retrieval -> Policy Safety Boundary

Candidates undergo exact registry payload/fingerprint validation. Only registry-issued
`AuthoritativePolicyEvidence` can enter the P3 resolver adapter; copying it does not
preserve issuance. Knowledge assembly verifies query/corpus trace association and
has no claim writer. FAQ cannot enter normative closure or override authority.

The trusted claim adapter calls P2 `Repository.update_corpus` and
`AssessmentService.resolve_policy`; the existing service alone issues the registered
`PolicyResolutionReceipt` from verified claim facts. A corpus change atomically
invalidates old permits through the unchanged P2 API. Verification, calculation,
gate and writer still require their entire registered receipt chain.

## 15. Index Lifecycle

Build/load/validate/rebuild CLI and APIs are implemented. The manifest includes
schema, corpus, chunking/tokenizer versions, model/version/backend identity,
dimensions, counts, BM25 settings, payload digest and timestamp. Schema/content/
dimension mismatches fail explicitly. An existing snapshot requires explicit
rebuild. Publication uses one flushed temporary JSON file and atomic replacement;
no unsafe pickle, silent stale load or automatic fallback.

## 16. Evaluation Dataset

32 synthetic queries with structured relevant policy/section IDs, authoritative
requirements, optional support and structural closure requirements. Includes IDs,
terminology, paraphrase, short/long queries, benefits, evidence, exclusions,
amendment/revocation/restoration, history, FAQ, ambiguous wording, multiple sections,
lexical mismatch and semantic distractors. Dataset frozen before the first run.
This is separate from the 28 planned agent scenario families; no E2E result is implied.

## 17. Retrieval Metrics

Actual local model results, not simulated vectors:

| Metric | BM25 | Dense | Hybrid |
| --- | ---: | ---: | ---: |
| Recall@1 | 0.6250 | 0.5469 | 0.5625 |
| Recall@3 | 0.8021 | 0.7760 | 0.9063 |
| Recall@5 | 0.8333 | 0.8724 | 0.9245 |
| MRR@5 | 0.8620 | 0.8073 | 0.8594 |
| Hit Rate@5 | 0.9375 | 0.9375 | 1.0000 |
| nDCG@5 | 0.7994 | 0.7977 | 0.8379 |
| Provenance coverage | 1.0000 | 1.0000 | 1.0000 |
| Authoritative recall@5 | 0.8091 | 0.8629 | 0.9086 |
| Closure recall | 0.8852 | 0.9228 | 0.9505 |

Denominators: 32 queries; 31 with normative requirements for the last two metrics.
MRR is explicitly truncated to five, not an unmeasured full-ranking MRR. Timings
in the stored run average 0.238 ms BM25, 9.066 ms dense and 9.309 ms hybrid per query;
these are one local pass excluding model/index loading, not latency guarantees.
Repeated real execution reproduced all rankings and metric aggregates exactly.
Full definitions, fingerprints and limitations: [retrieval evaluation](retrieval_evaluation.md).

Hybrid does not fully recover all labeled sections for Q17, Q18, Q19, Q22, Q28
and Q29. BM25 wins Recall@1. Failures remain visible in the per-query artifact;
neither gold labels nor the corpus were optimized after observing these scores.

## 18. Adversarial Tests

Executed tests cover FAQ-only/top-ranked evidence, highly similar revoked rules,
amendment-only seeds, partial/full changes, independent components, historical and
exact-effective dates, exact IDs, stale/corrupt indices, broken targets, duplicate
chunks, conflicts, empty/oversized queries, forged/stale candidates and copied
authority. Tests verify unresolved gaps block the gate and retrieved text cannot
authorize a decision or create verified facts. P2 race, receipt and invalidation
tests remain enabled.

## 19. Test Results

Final result: **221 offline tests passed** (125 existing P2 + 96 P3), plus **one
separately executed real-model integration test passed**. No failures or skips in
the final runs. Baseline P2: 125 passed. All added default tests are offline. Real-model tests are separately
invoked from `evals/retrieval/test_model_runtime.py`, with no network during inference.
All five P2 targeted guard-removal experiments detected their unsafe mutants.
Actual build, validate, rebuild and load commands executed successfully.

Intermediate failures were fixed: JSON serialization of nested Pydantic objects;
an oversized pytest parameter ID exceeding Windows temp-path limits; and a registry
check initially placed before lineage construction. They are not counted as passing
runs. Sandbox network restrictions required explicit approved model/dependency
downloads. An initial pytest cache warning was avoided with an isolated local cache.

## 20. Coverage

Coverage includes branches across `app` and `ingest`; the existing 85% gate remains.
Measured coverage is **93.03% offline** and **94.12% including the separately executed
real-model test**. The latter covers 1,982/2,058 statements and 501/580 branches;
coverage combines both denominators. The JSON totals are retained in
[p3_verification.json](p3_verification.json). Coverage is execution evidence, not a
proof of correctness. Default tests do not pretend to execute ONNX inference.

## 21. Mypy / Ruff Results

Strict mypy passed for `app` and `ingest` (53 source files). Ruff lint and formatting
checks passed, as did `git diff --check`. No strictness was disabled and no P2 test
was removed. Python 3.11 and other platform execution were not performed.

## 22. Sanitization Results

The public working-tree scan covers tracked and non-ignored new files, including
corpus, fixtures and evaluation artifacts. It checks forbidden binary/runtime
artifacts, key/token patterns, credential-bearing URLs, private-network endpoints,
personal paths, UTF-8 and JSON. No private input was imported. See the exact scope,
findings and limitations in [sanitization_p3.md](sanitization_p3.md).
The final scan covered **149 public working-tree files**, with **zero findings**
under the declared patterns. Original private term sets, source hashes and phrase-comparison corpora were not
available in this public workspace and were not reconstructed or copied. Therefore
this scan does not claim a repeat of P1's private-source phrase comparison.

## 23. Known Limitations

Small English synthetic corpus; public single-author labels with no independent
holdout; imperfect retrieval; query truncation at 256 wordpieces; no semantic
prose/metadata equivalence proof; finite supported policy vocabulary; in-process
authority and P2 repository; no automatic file watching or distributed index writers.
No benchmark for production scale, memory pressure or multilingual queries.
No OCR, LLM generation, graph, MCP server, external authentication, API or deploy.
These are planned/omitted capabilities, not implemented features or skipped successes.
License choice and third-party release notices remain human publication work.

## 24. Architectural Trade-offs

JSON front matter limits parser ambiguity. Explicit authored event semantics avoid
probabilistic policy interpretation. Exact scan/search is simple at this corpus size.
RRF avoids incompatible score arithmetic. Structural closure includes historical
lineage while deterministic resolution selects applicability. Full mandatory-registry
lookup favors safety over reliance on retrieval recall; metrics separate the two.
An additive P3 adapter preserves all critical P2 source boundaries.

## 25. Human Review Questions

Review agenda, not a request to execute further work: Do prose and structured event
values express the intended synthetic rules? Are full-amendment and revoke/restore
semantics clear? Are relevance and closure labels independently defensible? Is the
explicit separation of retrieval quality from mandatory registry completeness clear?
Are public provenance, dependency notices and eventual license choice acceptable?
Should a larger dataset justify reranking in a later authorized phase?

## 26. Recommended P4 Scope

Recommend synthetic member/history/review adapters, deterministic fixture document
decoding and source linkage, ambiguous-primary/duplicate-receipt handling, scoped
authorization and durable repository/ledger reconstruction with restart/race tests.
Integrate P3 through its typed boundaries. Any graph/LLM expansion requires its own
approved scope. This is a recommendation only: stop here for human review, with
no commit, push, remote creation, publication or P4 implementation.

## Verification commands and records

```text
python -m pytest --basetemp=.local/p3-release-check -o cache_dir=.local/pytest-cache --cov --cov-report=term-missing --cov-report=json:.local/p3-coverage-offline.json -q
python -m pytest evals/retrieval/test_model_runtime.py --basetemp=.local/p3-final-real -o cache_dir=.local/pytest-cache --cov --cov-append --cov-report=term-missing --cov-report=json:.local/p3-coverage-combined.json -q
python -m mypy --cache-dir .local/mypy app ingest
python -m ruff check .
python -m ruff format --check .
python scripts/check_safety_mutants.py
python -m scripts.scan_public_tree
git diff --check
```

Measured result records and coverage totals are distinguished from planned/omitted
LLM, reranker, graph, OCR, transport, durable-state and end-to-end evaluations.
Dependency locks pin observed packages but do not provide artifact hashes or a
universal cross-platform resolution. ONNX Runtime is MIT, tokenizers and the model
declare Apache-2.0, NumPy is BSD-3-Clause; a complete distribution notice audit is
still required before any separate publication action.
