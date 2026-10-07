# Ingestion boundary

P3 implements strict Markdown/JSON parsing, authoritative normalization and separate
section chunking over `policies/corpus/`. Missing or inconsistent metadata fails.
`python -m ingest.build` exposes build/load/validate/rebuild. See
[ingestion documentation](../docs/policy_ingestion.md). Optional public-model
download is explicit and separate from corpus ingestion or offline inference.
