# claimflow_mcp

Run from the repository root with the project virtual environment active.

```text
python -m mcp_server.claimflow_mcp --principal synthetic-owner --session synthetic-session --claim CF-CLAIM-VEXA --member CF-MEMBER-VEXA
```

The process uses `synthetic_data/integrations.json` and keeps review cases in
`.local/reviews.sqlite` by default. Override these paths with `--dataset` and
`--review-db`. A client sends an `initialize` request for MCP 2025-11-25,
`notifications/initialized` and then `tools/list` or `tools/call`. Each message is
one UTF-8 line. The trusted launcher selects the scope for the process.

The application entry point is `app.runtime.synthetic.open_synthetic_runtime`.
See the [MCP contracts](../docs/mcp_contracts.md) and
[runtime integration test](../tests/integration/test_p4_runtime.py).
