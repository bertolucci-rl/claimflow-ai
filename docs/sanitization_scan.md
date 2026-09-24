# P1 sanitization scan

## Scope and method

The final foundation contains 69 text files. Scans include filenames, content and
all draft JSON data. No binary documents, caches, indexes, Git metadata or runtime
logs are included. A local private comparison set of 1,934 terms was assembled
from supplied names, original document filenames, identifiers, dates, source URLs
and recognizable project markers. Two configured credential values were checked
in memory without printing or copying them into any output artifact.

Additional checks searched key/token formats, private keys, JWT-shaped strings,
personal absolute paths and unexpected URLs. All public URLs point to official
technical documentation. File hashes were compared against nontrivial source
files. Normalized sequences of 16 consecutive words were compared against locally
extracted supplied prose and inspected source/test text. Financial decimal literals
were compared independently. No private term dictionary or source hashes are
included in this public report.

## Findings and remediation

The initial scan detected one coincidental overlap between a newly proposed copay
literal and a source literal. The new copay was changed to an independently chosen
value, and every affected draft, registry entry and evaluation specification was
updated. The original value is intentionally not reproduced here.

Two remaining numeric overlaps were reviewed: `0.01` is the generic cent quantum;
`3.11` is the Python language-version floor. Neither is an inherited domain value.
These exceptions are explicit and do not waive checks on financial policy constants.

Final result: no unresolved private-marker matches, source-file hash matches,
16-word text overlaps, credential matches, suspicious endpoint matches or forbidden
artifacts were detected by these checks. No unresolved domain-number match remains.
This statement is supported by the completed local scan; it is not a runtime test.

## Structural validation

All JSON and TOML parse. All Python files are docstring-only package boundaries.
Relative Markdown links resolve. Member, policy, event and evaluation IDs are
unique within their collections; event targets and section references resolve.
There are ten members, eight policy drafts, eighteen design events and 28 planned
scenario families with no result values. The independently authored base arithmetic
example was checked using Decimal. The file manifest records content digests;
its own digest is omitted to avoid a recursive manifest.

The 129 scoped predecessor artifacts retain their initial SHA-256 values, and
its Git porcelain status is unchanged. No tests, evaluator, ingestion, model calls
or application services were run against the predecessor. Package/environment
caches and VCS internals are excluded from this content-hash claim.

## Limits and next gate

This is a bounded static scan. It cannot prove legal ownership, detect every
semantic paraphrase or clear fictional names as trademarks. It does not attest
runtime privacy, identity accuracy, graph safety or benchmark performance; those
require implementation and evaluation. Before any future publication, review
provenance and license selection, repeat the scan on the actual release tree and
inspect newly introduced binaries and generated artifacts. Private audit evidence
stays outside this project and must never be added to a public commit.

## Final P1 documentation-review scope

A subsequent architectural review changed only documentation under `docs/` and
refreshed its file manifest. It made candidate promotion, receipt binding, atomic
invalidation and conversation write restrictions explicit. No source material,
domain policies, member fixtures, prompts or application code were added.

The original scan above records the initial foundation check. The documentation
review uses a narrower validation: relative links, invariant/test references,
manifest integrity, text checks for private project markers/secret patterns and
an exact changed-file allowlist. It does not claim a new run of the original
private-source comparison corpus or any runtime security test.
