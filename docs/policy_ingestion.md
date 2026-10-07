# P3 policy ingestion

Implemented on 2026-10-07. All policy content is independently authored synthetic
Velmora Cooperative / LumenKit material. The public P1 drafts and P2 normalized
fixtures are preserved as historical regression inputs. Only `policies/corpus/*.md`
enters the P3 pipeline; neither evaluation labels nor drafts enter retrieval.

## Format and authorship

Eight Markdown documents use JSON front matter delimited by `---json` and `---`.
JSON avoids YAML implicit date/boolean coercion and needs no extra parser dependency.
Strict Pydantic schemas reject unknown fields. Source text is UTF-8 with CRLF
normalized to LF. Document fingerprints include metadata and prose.

Document metadata includes schema version, document/policy IDs, title, version,
source type, authority level, issue date, half-open effective interval, synthetic
origin, publication intent and explicit normative events. An event includes stable
event/section IDs, rule key, action, interval, optional plan/benefit, affected
components, typed component values and an optional structured target identifying
policy, section and event. `action + target` is the canonical relation encoding;
there are no redundant `amends/replaces/revokes/restores` arrays to drift apart.
`## section_id` headings are stable normative addresses. `policy_id/section_id`
and named component keys survive chunking changes.

The P3 learning amendment restates both cap and covered plans to demonstrate a
full AMEND. This is the only intentional semantic-encoding difference from P2's
cap-only amendment; resolved benefits remain the same. The separate Canopy tool
patch demonstrates PARTIAL_AMEND. Historical P1/P2 files are unchanged.

## Separate transformations

1. `ingest.parser`: envelope, schema, source period and section validation.
2. `ingest.normalize`: explicit event metadata to immutable P2 `PolicyCorpus`.
3. `PolicyRegistry`: target, scope, topology, restoration and temporal integrity.
4. `ingest.chunking`: prose to section-bound retrieval chunks.
5. `app.rag.lifecycle`: lexical/dense index construction and atomic persistence.

No text extraction, embeddings or scores establish structured rule values. Prose
and metadata are authored together, but arbitrary semantic equivalence between
them is not mechanically proven; human review remains necessary. Duplicate
policies/events/sections, unmodeled normative sections and invalid targets fail.
Registry construction checks the finite two-plan/three-benefit domain at every
effective start/end. Ambiguous overlap fails explicitly. Intentional missing
components during revocation remain resolvable INCOMPLETE states, not corpus errors.
RESTORE requires a prior compatible revocation in the historical target chain.

## Chunking and reproducibility

Version `section-words-v1:120:20` uses at most 120 whitespace-separated words and
20-word overlap, never crossing a section. The title, policy ID and section ID
prefix each chunk. IDs include section identity and word offset; the offset is
only a retrieval locator, never normative identity. This corpus produces 21 chunks
from 21 short sections. Event IDs and component IDs preserve structured linkage.

Each chunk retains document and section fingerprints, source filename, authority,
source type, issue/effective dates and a fingerprint of the full chunk payload.
Named event periods are retained separately when a section contains several events.
Corpus identity hashes sorted `(policy_id, source_fingerprint)` pairs, independently
of filesystem ordering or index build timestamp. Changed source bytes require a
new registry/index fingerprint; line-ending normalization is intentional.

The index is a single schema-validated JSON snapshot containing chunks, vectors
and a manifest. It records model/revision/backend identity, dimension, corpus
fingerprint, chunking/tokenizer versions, BM25 parameters, counts, payload hash
and build time. Stable inputs plus an injected build time reproduce test bytes.
CPU floating point is not guaranteed bit-identical across hardware/runtime versions.
Model runtime versions enter backend identity. No pickle or executable index format.

Build refuses an existing index. Load/validate reject stale fingerprints, wrong
dimensions, changed metadata, duplicate chunks and corruption. Rebuild is explicit.
A temporary file is flushed then atomically replaced; abandoned temporary files
fail closed and require operator inspection. Concurrent writers/durable distributed
index publication are outside this phase.

## Commands

Run from the repository root with Python 3.12.5 (tested Windows environment):

```text
python -m pip install -r requirements-dev.lock
python -m pip install -r requirements-retrieval.lock
python -m scripts.download_embedding_model
python -m ingest.build build
python -m ingest.build load
python -m ingest.build validate
python -m ingest.build rebuild
```

Only the explicit downloader requires network access. Default model/index locations
are ignored under `.local/`; model files total about 91 MB and are not deliverables.
The pinned model snapshot is public; no corpus/query is uploaded. Missing model
files or optional dependencies are explicit failures, never fake-vector fallbacks.
