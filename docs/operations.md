# ClaimFlow AI local operations

## Install and start

Use the project virtual environment from the repository root. On Windows,
`python -m venv .venv` creates it and `.\.venv\Scripts\Activate.ps1` activates
it in PowerShell. On Linux use `source .venv/bin/activate`.

```text
python -m pip install -r requirements-app.lock
python -m app.api
```

An environment created by uv without pip can install with
`uv pip install --python .venv/Scripts/python.exe -r requirements-app.lock`
on Windows. The defaults are local loopback on port 8000 and
`.local/application` for SQLite. Open `http://127.0.0.1:8000` or the URL
printed by Uvicorn. The
browser application and assets are served by the same process. `/openapi.json`
contains the HTTP schemas. The default interactive Swagger page at `/docs`
uses its standard CDN assets.

## Use the workspace

Select a scenario for approval, pre-identification quarantine, incomplete
evidence, human review, policy lookup or evidence replacement. The scenario
buttons send the same HTTP operations that the manual inputs use. For a manual
case, choose Vexa and attach the receipt or attendance JSON from
`synthetic_data/documents`. Confirm identity and supply both files to evaluate
the claim. Each scenario generates independent synthetic receipt references.
The normalized JSON upload limit is 65,536 bytes. The message limit is 2,000
characters and its full JSON body limit is 16,384 bytes.

Use **Visão geral**, **Evidências** and **Trace** to distinguish verified facts,
candidate fields, effective policy provenance, evaluation and the current
authorized decision. The trace belongs to its turn and revision. Only a gate
stage followed by the writer establishes a decision. An issued review protocol
describes an open review. When evidence advances, earlier replies are labeled
historical and their previous amount and citations are withheld.

## Configuration

Export the values you need from [.env.example](../.env.example) in your shell.
Docker Compose also reads its local environment file for interpolation.

| Setting | Effect |
| --- | --- |
| `CLAIMFLOW_MODE` | `offline` runs simulated dialogue. `real` selects the configured Ollama endpoint. |
| `CLAIMFLOW_MODEL`, `CLAIMFLOW_MODEL_ENDPOINT`, `CLAIMFLOW_LLM_PROVIDER` | Installed model name, server base URL and adapter (`ollama`). |
| `CLAIMFLOW_LLM_API_KEY` | Optional bearer credential for an authorized compatible endpoint. Supply it through the server environment. |
| `CLAIMFLOW_MODEL_TIMEOUT`, `CLAIMFLOW_MCP_TIMEOUT` | Per-attempt Ollama and stdio tool timeouts in seconds. |
| `CLAIMFLOW_MODEL_GPU_LAYERS`, `CLAIMFLOW_MODEL_CONTEXT_SIZE` | Optional Ollama hardware and context settings. Set GPU layers to 0 for CPU inference. |
| `CLAIMFLOW_MODEL_EXTRACTION` | Enable proposed fields from the model. Promotion still checks the fixture source. |
| `CLAIMFLOW_RETRIEVAL`, `CLAIMFLOW_MINILM_PATH` | Choose `fixture` or `minilm` and the path to local verified model files. |
| `CLAIMFLOW_STATE_ROOT`, `CLAIMFLOW_DATASET`, `CLAIMFLOW_CORPUS` | Local SQLite folder, pinned integration dataset and policy corpus. |
| `CLAIMFLOW_BIND`, `CLAIMFLOW_PORT`, `CLAIMFLOW_LOG_LEVEL` | Uvicorn binding and log level. Keep the host binding on loopback. |

Use `ollama list` to check installed local models. Set the base URL to the
authorized Ollama service and configure its installed model before selecting
`real`. Readiness checks the model catalog without inference. The app loads
weights only from the configured local MiniLM directory. Install the optional
`requirements-retrieval.lock` for MiniLM. To obtain weights explicitly, see
the [P3 retrieval guide](retrieval_architecture.md). Application startup has no
automatic download.

For example, this PowerShell session uses an already installed Qwen model
through loopback. Cold starts may require a longer model timeout.

```powershell
$env:CLAIMFLOW_MODE = "real"
$env:CLAIMFLOW_MODEL = "qwen3.5:2b"
$env:CLAIMFLOW_MODEL_ENDPOINT = "http://127.0.0.1:11434"
$env:CLAIMFLOW_MODEL_TIMEOUT = "60"
$env:CLAIMFLOW_MODEL_GPU_LAYERS = "0"
$env:CLAIMFLOW_MODEL_CONTEXT_SIZE = "2048"
python -m app.api
```

## Docker

```text
docker compose build claimflow
docker compose up -d --wait
docker compose logs claimflow
docker compose stop
```

Compose maps the host port to loopback and passes model settings at runtime.
The built image uses a pinned CPython slim base and runs with UID 10001.
The named volume retains claim and review SQLite files. Reuse the same Compose
project and browser to resume. The built-in health check calls readiness.
MCP stays in the same container as a subprocess.

For optional MiniLM, set `CLAIMFLOW_DOCKER_MINILM=1` before the build and
`CLAIMFLOW_RETRIEVAL=minilm` at startup. Compose mounts the host
`.local/models` directory read-only. Populate it explicitly before this run.

## Validate

```text
python -m pip install -r requirements-dev.lock -r requirements-app.lock
python -m pytest --cov --cov-report=term-missing
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
python -m scripts.check_safety_mutants
python -m scripts.smoke_api
python -m evals.application.run --output .local/p6-evaluation.json
python -m pytest evals/retrieval -m minilm
```

For browser verification, install `requirements-browser.lock` and run
`python -m scripts.check_browser` with an installed Chromium. The script
works with the local Chrome installation and does not download a browser.
Run `python -m evals.application.local_model --model MODEL` only when that
local Ollama model is already available. The optional inference sample makes
three conversational probes over HTTP contracts.

## Recover from common failures

- **Readiness unavailable.** Check the configured corpus, dataset, SQLite
  directory and retrieval dependencies. In real mode, confirm the configured
  model exists in the endpoint's model catalog.
- **History or model timeout.** Retry with Retomar or a narrower question. A
  missing history cannot produce an approval. Increase a timeout after checking
  the subprocess or endpoint.
- **Session missing after restart.** Use the same state directory, origin and
  browser profile. A separate browser profile uses a separate local capability.
- **Attachment rejected.** Confirm the normalized synthetic JSON format and
  size. Corrected records require an explicit replacement operation.
- **Container unavailable.** Start the local Docker daemon, inspect the Compose
  logs and check for another process using the configured host port.

The application is a local synthetic demo. Its cookie separates browser session
contents and grants no identity assurance about a person. The accounting rules
intentionally share a synthetic member's annual allowance across valid claims.
A public deployment would require authentication, retention controls, TLS and
independent security review. Keep authentic member information and documents out
of the demo.
