# Synthetic fixture foundation

Ten synthetic members and a small authored history support the local MCP server.
The member and history seeds generate `integrations.json`. The document manifest
generates normalized JSON artifacts under `documents/` with the
`SYNTHETIC - CLAIMFLOW AI` watermark. The files use fictional accounting units and
synthetic identifiers. Regenerate them with the project virtual environment.

```text
python -m scripts.build_p4_fixtures
```

`faults.plan.json` describes the roles of controlled test cases. History
availability and missing registry fields are represented explicitly in the
fixtures. The provider applies the same logic to every member.
