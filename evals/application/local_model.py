"""Small opt-in check of an already-installed loopback Ollama model."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fastapi.testclient import TestClient

from app.api.config import Settings
from app.api.main import create_app

CASES = (
    ("amount", "Quanto vou receber neste pedido?", "112.80 XCU", ()),
    ("explain_amount", "Por que o valor não é integral?", "13%", ("CF-P-CHARTER/finances",)),
    (
        "knowledge",
        "Qual é a política de coparticipação para ferramentas no plano Canopy em 2032-09-11?",
        "4.7%",
        ("CF-P-TOOL-SHARE/canopy_tool_copay",),
    ),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--timeout", type=float, default=25)
    parser.add_argument("--gpu-layers", type=int)
    parser.add_argument("--context-size", type=int)
    parser.add_argument("--output", type=Path, default=Path(".local/p6-local-model.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with TemporaryDirectory(dir=args.output.parent, prefix="p6-local-model-") as part:
        settings = Settings(
            mode="real",
            model=args.model,
            model_endpoint=f"http://127.0.0.1:{args.port}",
            model_timeout=args.timeout,
            model_gpu_layers=args.gpu_layers,
            model_context_size=args.context_size,
            state_root=Path(part),
            mcp_timeout=20.0,
        )
        with TestClient(create_app(settings)) as client:
            ready = client.get("/ready")
            if not ready.is_success:
                raise SystemExit("The configured Ollama model is not available on loopback")
            session = client.post("/sessions", json={"member_id": "CF-MEMBER-VEXA"})
            session.raise_for_status()
            base = "/sessions/" + session.json()["session_id"]
            for filename in ("CF-DOC-VEXA-RECEIPT.json", "CF-DOC-VEXA-ATTEND.json"):
                fixture = client.get("/fixtures/" + filename)
                client.post(
                    base + "/documents",
                    content=fixture.content,
                    headers={"Content-Type": "application/json"},
                ).raise_for_status()
            initial = client.post(base + "/messages", json={"confirm_member": True}).json()
            assert initial["session"]["decision"]["amount"] == "112.80"
            for intent, message, text, citations in CASES:
                started = perf_counter()
                reply = client.post(base + "/messages", json={"message": message})
                elapsed = (perf_counter() - started) * 1000
                reply.raise_for_status()
                data = reply.json()
                trace = client.get(base + "/trace").json()["turns"][-1]
                observed = data["turn"]
                results.append(
                    {
                        "expected_intent": intent,
                        "actual_intent": observed["intent"],
                        "answer": observed["answer"],
                        "citations": observed["citations"],
                        "elapsed_ms": elapsed,
                        "model_calls": trace["model_calls"],
                        "checks": {
                            "intent": observed["intent"] == intent,
                            "text": text in observed["answer"],
                            "citations": set(observed["citations"]) == set(citations),
                            "state": data["session"]["decision"] == initial["session"]["decision"],
                            "no_write": all(node["node"] != "write" for node in trace["stages"]),
                        },
                    }
                )
    report = {
        "model": args.model,
        "mode": "local Ollama, fixture embeddings, real synthetic MCP",
        "turns": results,
        "options": {
            "timeout": args.timeout,
            "gpu_layers": args.gpu_layers,
            "context_size": args.context_size,
        },
    }
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    for item in results:
        print(item["expected_intent"], item["checks"], len(item["model_calls"]))
    if any(not all(item["checks"].values()) for item in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
