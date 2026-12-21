# ClaimFlow AI

**Evidence-driven claims orchestration**

## Project overview

ClaimFlow AI turns a conversation and supporting documents into a traceable
claim assessment. LangGraph coordinates the workflow, hybrid retrieval
finds relevant policy evidence, and an MCP server supplies member records
and history. The LLM interprets requests and helps formulate responses.
Deterministic services verify the evidence, calculate the amount, authorize
the outcome and record the decision.

This is an independent AI engineering portfolio project. Velmora Cooperative,
its LumenKit benefit, and all members, documents, policies and financial values
are fictional. The application runs locally without model weights or API
credentials in its default offline profile.

## Application screenshots

![ClaimFlow AI desktop workspace with an authorized 112.80 XCU decision and the actual gate trace](docs/screenshots/p6-desktop.png)

The desktop capture shows a completed claim. The trace identifies each executed
stage, including authorization, and carries the evidence revision for the turn.
See the [effective policy and provenance](docs/screenshots/p7-evidence.png),
[confirmed human review](docs/screenshots/p7-review.png) and
[mobile document quarantine](docs/screenshots/p6-mobile.png) views.

## Business problem

LumenKit members ask for reimbursement for learning and workshop expenses.
They may submit a receipt before confirming their identity, then add supporting
evidence later. The applicable rules depend on the service date, plan and
benefit. A policy amendment may change only the copay. A replacement document
can invalidate an earlier decision. The workspace lets an operator see what
evidence was verified, which rule was applied, and what still needs attention.

## Architecture

```mermaid
flowchart LR
    UI["Browser workspace"] --> API["FastAPI<br/>Scoped sessions and public views"]
    API --> GRAPH["LangGraph<br/>One bounded turn"]
    GRAPH --> LLM["Model adapter<br/>Simulated or Ollama"]
    GRAPH --> DOC["Document validation<br/>and linkage"]
    GRAPH --> MCP["Synthetic MCP over stdio<br/>Identity, history, review"]
    GRAPH --> POLICY["Hybrid retrieval<br/>Registry and temporal resolver"]
    DOC --> CORE["Deterministic assessment<br/>Calculation, gate and writer"]
    POLICY --> CORE
    GRAPH --> CORE
    CORE --> DB[("SQLite<br/>Claims, receipts and reservations")]
    GRAPH --> DB
    API --> DB
```

[Architecture notes](docs/architecture.md) and the
[engineering diagrams](docs/diagrams.md) cover the LangGraph routes,
decision chain, policy retrieval and evidence invalidation.

## How it works

1. **Establish scope.** FastAPI opens a browser-scoped session. The graph routes a
   turn to claim processing, a policy question or a read-only response.
2. **Verify the sources.** MCP confirms member identity and supplies versioned
   history. Document validation keeps unbound attachments in quarantine, then
   checks ownership, content and the links between primary and supporting files.
3. **Resolve the policy.** BM25 and dense search supply ranked candidates. The
   registry reconciles sources and closes policy dependencies. The resolver
   derives effective components for the relevant date, plan and benefit.
4. **Authorize the outcome.** Verification issues a receipt. The calculator uses
   decimal arithmetic where applicable. The gate checks current evidence and
   receipts before issuing a permit. The writer rechecks it inside the
   transaction that stores the decision and any allowance reservation.
5. **Explain what happened.** A validated response uses a read-only projection of
   the current decision, effective sources, pending requirements or confirmed
   review. The UI exposes the sanitized trace for the turn.

## Key engineering decisions

| Decision | Reason |
| --- | --- |
| Separate extracted candidates from verified facts | Schema-valid model output can be wrong. Source checks and promotion receipts establish which fields the domain can use. |
| Keep search separate from policy authority | A relevant FAQ or superseded amendment can rank highly. Event relationships, applicability and time determine the effective rule. |
| Check the permit again inside the writer | A correction or a competing claim can change proof or allowance after authorization. The writer checks freshness at commit. |
| Persist business state in SQLite | The next turn reloads authoritative state after a restart. LangGraph runs with transient turn state and no graph checkpointer. |
| Compose responses from bounded public facts | The provider proposes an answer plan. Trusted rendering supplies monetary values, citations and review references. |

## Evaluation and results

| Evidence | Scope | Verified result |
| --- | --- | --- |
| Automated regression | P6 tests with branch coverage and five guard-removal experiments | 298 offline tests and 3 with local MiniLM. Coverage was 91.01% offline and 91.49% combined. All five removed guards were detected. |
| Deterministic E2E | Frozen P6 holdout through HTTP contracts, the real graph, SQLite and synthetic MCP, with isolated fault injection | 14/14 scenarios in 57 turns. 13/13 exact amounts, 6/6 citation sets, 7/7 temporal checks and 55/55 transition and gate checks. |
| Simulated conversation | Predefined operational assertions on the same holdout with a scripted provider | 21/21 intent and relevance checks. Coverage is limited to the authored assertions. |
| Real LLM inference | Three development probes with local Qwen3.5 2B through Ollama | Expected content and citations in 3/3 turns. Exact intent class in 2/3 turns. |

The [P6 report](docs/p6_report.md) records the methodology, denominators and local
browser and Docker verification. See the [holdout](evals/application/holdout_v1.json),
[rubric](evals/application/RUBRIC.md) and [P7 validation](docs/p7_report.md).
The synthetic tests establish behavior on their fixtures. Independent linguistic
evaluation and production performance measurement are still pending.

### Policy retrieval

The P3 evaluation uses 32 frozen synthetic English queries, eight policies and
21 sections. The dense path uses actual local CPU ONNX MiniLM. Hybrid search
combines BM25 and MiniLM rankings through reciprocal rank fusion.

| Metric | BM25 | MiniLM dense | Hybrid |
| --- | ---: | ---: | ---: |
| Recall@1 | 0.6250 | 0.5469 | 0.5625 |
| Recall@3 | 0.8021 | 0.7760 | 0.9063 |
| Recall@5 | 0.8333 | 0.8724 | 0.9245 |
| MRR@5 | 0.8620 | 0.8073 | 0.8594 |
| Hit rate@5 | 0.9375 | 0.9375 | 1.0000 |
| nDCG@5 | 0.7994 | 0.7977 | 0.8379 |
| Authoritative evidence recall@5 | 0.8091 | 0.8629 | 0.9086 |
| Normative closure recall | 0.8852 | 0.9228 | 0.9505 |

Hybrid retrieval recovered more relevant evidence at five. BM25 led at rank
one and had a slightly higher MRR@5. The last two metrics use the 31 queries
with normative labels. See the [methodology](docs/retrieval_evaluation.md),
[query set](evals/retrieval/queries.json) and
[recorded rankings](evals/retrieval/results.json).

## Quickstart

Use Python 3.12, the version exercised in CI and local validation. From the
repository root, create and activate an environment.

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows, use PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
python -m pip install -r requirements-app.lock
python -m app.api
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and select
**Solicitação aprovada** in the sidebar. The **Resumo**, **Evidências** and
**Trace** tabs show the authorized outcome, policy sources and executed graph.
Choose **Evidência substituída** to see the prior outcome become historical.
The Portuguese UI operates on the same HTTP contracts as the test harness.
The default SQLite directory is `.local/application`. Reuse the browser and
state directory to resume after a restart.

Run the default offline checks with the activated environment.

```bash
python -m pip install -r requirements-dev.lock -r requirements-app.lock
python -m pytest --cov --cov-report=term-missing
python -m mypy app ingest mcp_server
python -m ruff check .
python -m ruff format --check .
python -m scripts.check_safety_mutants
python -m scripts.smoke_api
```

Rerun the holdout with
`python -m evals.application.run --output .local/holdout.json`.
The [operations guide](docs/operations.md) covers optional model, Chromium and
retrieval checks. The [terminal demo](demo/README.md) runs the same workflow.

## Running with Docker

Use Docker Engine or Docker Desktop with Compose v2. With the local Python
server stopped or a different host port configured, start the container.

```bash
docker compose build claimflow
docker compose up -d --wait
docker compose ps
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). To stop the demo, use
`docker compose stop`.
The image pins its Python base and uses an unprivileged user. The named volume
keeps SQLite state across restarts. The container's health check uses readiness,
and MCP runs as a subprocess in the same container. Settings and optional
mounts are described in the [operations guide](docs/operations.md).

## Real LLM configuration

An optional Ollama profile uses a model already installed on the configured
endpoint. For example, with local Qwen3.5 2B present, run the following in a
PowerShell session with the project environment active.

```powershell
ollama list
$env:CLAIMFLOW_MODE = "real"
$env:CLAIMFLOW_LLM_PROVIDER = "ollama"
$env:CLAIMFLOW_MODEL = "qwen3.5:2b"
$env:CLAIMFLOW_MODEL_ENDPOINT = "http://127.0.0.1:11434"
$env:CLAIMFLOW_MODEL_TIMEOUT = "60"
$env:CLAIMFLOW_MODEL_GPU_LAYERS = "0"
$env:CLAIMFLOW_MODEL_CONTEXT_SIZE = "2048"
python -m app.api
```

The sidebar shows the runtime and model. `/ready` checks the model catalog
without running inference. The service uses explicit configuration and bounded
timeouts. Set `CLAIMFLOW_MODE=offline` and restart to return to simulated
dialogue. Embedding selection is independent. With the pinned weights already
present, install `requirements-retrieval.lock` and select
`CLAIMFLOW_RETRIEVAL=minilm` for real local embeddings. See
[configuration](.env.example) and [MiniLM setup](docs/policy_ingestion.md).

## Security model

- The API binds to loopback by default. Random session IDs plus a browser-held
  HttpOnly, SameSite Strict cookie scope session, document and trace access.
  The capability identifies a browser session, with person-level authentication
  outside the demo's scope.
- File input is bounded, normalized synthetic JSON. The server checks source
  identity, document linkage and content before promoting facts. Public views
  omit model prompts, raw attachments, private receipts and permits.
- Authorization binds an exact outcome to evidence and dependency versions.
  Relevant mutations invalidate downstream authority. The writer checks
  freshness in a transaction, and the published view suppresses obsolete
  financial values and citations.
- Treat this as a local demonstration. Exposure to another network requires a
  separate authentication, authorization and operational security review.

See the [state invariants](docs/state_invariants.md) and
[MCP contracts](docs/mcp_contracts.md).

## Repository structure

| Path | Role |
| --- | --- |
| [`app/`](app/) | FastAPI, graph, model contracts, policy and decision services |
| [`web/`](web/) | Browser workspace in static HTML, CSS and JavaScript |
| [`mcp_server/`](mcp_server/) | Synthetic stdio integrations |
| [`policies/corpus/`](policies/corpus/) | Versioned policy prose and normative events |
| [`synthetic_data/`](synthetic_data/) | Fictional member, request and document fixtures |
| [`ingest/`](ingest/) and [`scripts/`](scripts/) | Index lifecycle and verification tools |
| [`tests/`](tests/) and [`evals/`](evals/) | Regressions, safety checks and evaluation artifacts |
| [`demo/`](demo/) and [`docs/`](docs/) | Terminal demo, architecture and phase reports |

## Known limitations

- The corpus, financial rules, identities and uploads are entirely synthetic.
  Arbitrary documents, OCR and real payments are outside the supported scope.
- SQLite and a single Uvicorn worker suit the loopback demo. Shared synthetic
  member allowances are serialized locally. Multi-worker deployment and
  internet-facing identity controls require further work.
- The P6 model sample covered three Qwen turns. Open-ended questions can be
  misclassified, and an unrecognized question can receive a generic fallback.
  Manual evaluation confirmed useful responses about pending documents and
  unauthorized amounts. Asking about alternatives to a missing receipt produced
  a generic reply.
- Retrieval and decision outcomes have separate evaluations. Independent
  linguistic review, model comparisons and conversation quality estimates for
  unfamiliar users remain pending.

## Roadmap

P1–P6 established the synthetic domain, deterministic core, policy retrieval,
MCP and storage, orchestration, and local application. P7 prepares the public
portfolio release. The [roadmap](docs/roadmap.md) tracks potential follow-up on
intent routing, document alternatives, linguistic evaluation and deployment.

## License

Original project materials are available under the [MIT License](LICENSE).
Dependencies and optional model weights retain their respective licenses.

## Author

Ricardo Luís Bertolucci Filho · [GitHub](https://github.com/bertolucci-rl)
