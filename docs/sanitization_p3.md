# P3 public-tree sanitization

Executed on 2026-10-07 against the public preparation working tree, including
new policy front matter/prose, retrieval tests, synthetic labels, measured result
rankings, dependency pins and documentation. See [P3 file manifest](p3_files.json)
for changed-file identities and hashes.

## Executed checks

`python -m scripts.scan_public_tree` enumerates Git-tracked and non-ignored
untracked files, reads their current bytes and checks filenames/artifact suffixes,
UTF-8, JSON syntax, recognizable key/token formats, private-key blocks, credentials
embedded in URLs, personal absolute paths and private-network endpoints. It reports
only paths and rule IDs, never matched secrets. Exact local scan output is retained
under ignored `.local/sanitization-p3.json` and can be regenerated.

The final scan covered **149 public working-tree files with zero findings**.
The verification record is in [p3_report.md](p3_report.md). URL hosts are
technical documentation/model sources and were reviewed in that context; none is
a private application endpoint. No populated environment file, private prompt,
training artifact, original evaluation file or challenge document was added.

The eight P3 policies derive only from the independently authored public P1/P2
foundation. The 32 retrieval queries were newly authored before evaluation, and
carry explicit synthetic origin/publication-intent metadata. No original source
was used to implement the pipeline or construct the dataset. Names, policy IDs,
rules, dates and values remain within the declared fictional universe.

Original P1/P2 fixtures and core source are unchanged. New corrupt-metadata,
conflict and injection examples are authored synthetic test variants. The optional
model downloader contacts only the public model repository/CDN and sends no query,
policy corpus, claim data or evaluation labels.

## Limits

The original private comparison dictionary, credential values, source hashes and
16-word phrase corpus are not present in this public workspace; those stronger
P1 comparisons were NOT repeated. The scanner can accept an explicitly supplied
external comparison list, but none was used for this run. Static pattern scans
cannot prove absence of copied paraphrases, ownership, trademark clearance or
runtime information leakage. Authorship review remains a separate human judgment.

Git internals/history, installed third-party packages, model binaries, vector
snapshots, caches and local test artifacts are excluded by scope. The ONNX model
and indices are ignored under `.local/` and were not added to Git. The scan is not
a dependency vulnerability/security audit, full license-notice review or permission
to publish. Recheck the actual release tree if later publication is authorized.

No commit, push, history rewrite, remote creation or publication was performed.
