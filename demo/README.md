# Terminal demo

Run these commands from the repository root with the virtual environment active.
Use a fresh workspace path for a new demonstration.

```text
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --attach synthetic_data/documents/CF-DOC-VEXA-RECEIPT.json
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --identify
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --attach synthetic_data/documents/CF-DOC-VEXA-ATTEND.json --trace
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --message "Quanto receberei?"
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --message "Por que o valor não é integral?"
python -m demo.claimflow --workspace .local/demo-vexa --session vexa --message "Qual política de coparticipação do Canopy para ferramentas em 2032-09-11?"
```

The first turn quarantines the attachment. The second requests the attendance
record. The third records the decision through the gate, with **112.80 XCU**
authorized for these fixtures. Each command starts another process and resumes
the same SQLite case. The policy question uses its own date, benefit and plan.

Launch without a turn argument for an interactive session. Use `:identificar`,
`:retomar`, `:anexo PATH` and `:substituir PATH` for explicit commands. The CLI
supports the equivalent flags `--identify`, `--continue-claim`, `--attach`
and `--replace-primary`. Review uses a separate local SQLite file. The trace shows
stages, evidence references, revisions, invalidation, decisions and model attempts.

The default mode uses `SimulatedProvider` with deterministic fixture embeddings.
Pass `--minilm-dir .local/models/minilm` to use existing local MiniLM weights with
the same retrieval pipeline. Pass `--provider ollama` to opt into a configured
Ollama endpoint. The adapter reads `CLAIMFLOW_MODEL_ENDPOINT`, `CLAIMFLOW_MODEL`
and an optional `CLAIMFLOW_MODEL_TIMEOUT` in seconds. `--model-extraction`
enables proposed fields from the provider for the normalized fixture schema.
The repository supplies synthetic fixtures and the default offline mode.
See [P5 report](../docs/p5_report.md).
