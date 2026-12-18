"""Local terminal demo. Default simulated mode makes no model calls over the network."""

import argparse
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.agents.provider import OllamaProvider
from app.agents.simulated import SimulatedProvider
from app.conversation.contracts import TurnInput, TurnResult
from app.domain.context import ClaimScope
from app.orchestration.graph import ClaimFlow
from app.policy.registry import PolicyRegistry
from app.rag.dense import DenseIndex, DeterministicTestBackend, MiniLMBackend
from app.rag.hybrid import HybridRetriever
from app.rag.sparse import BM25
from app.runtime.synthetic import open_synthetic_runtime
from ingest.parser import parse_directory


def display(result: TurnResult, *, trace: bool) -> None:
    print(result.message)
    if result.citations:
        print("Fontes:", ", ".join(result.citations))
    if trace:
        print(json.dumps(asdict(result), ensure_ascii=True, indent=2))


def interactive(flow: ClaimFlow, scope: ClaimScope, *, trace: bool) -> None:
    print(
        "Digite uma mensagem ou use :identificar, :retomar, :anexo ARQUIVO, :substituir ARQUIVO, :sair."
    )
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if line == ":sair":
            return
        if not line:
            continue
        command, _, argument = line.partition(" ")
        try:
            if command in {":anexo", ":substituir"}:
                request = TurnInput(
                    attachments=(Path(argument).read_bytes(),),
                    replace_primary=command == ":substituir",
                )
            elif line == ":identificar":
                request = TurnInput(confirm_member=True)
            elif line == ":retomar":
                request = TurnInput(continue_claim=True)
            else:
                request = TurnInput(message=line)
            display(flow.turn(scope, request), trace=trace)
        except (OSError, ValueError) as error:
            print(f"Turno indisponível ({type(error).__name__}). Confira o arquivo e a sessão.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True)
    parser.add_argument("--member", default="CF-MEMBER-VEXA")
    parser.add_argument("--claim")
    parser.add_argument("--workspace", type=Path, default=Path(".local/p5-demo"))
    parser.add_argument("--message", default="")
    parser.add_argument("--attach", type=Path, action="append", default=[])
    parser.add_argument("--identify", action="store_true")
    parser.add_argument("--continue-claim", action="store_true")
    parser.add_argument("--replace-primary", action="store_true")
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--provider", choices=("simulated", "ollama"), default="simulated")
    parser.add_argument("--model-extraction", action="store_true")
    parser.add_argument("--minilm-dir", type=Path)
    args = parser.parse_args()
    provider = (
        SimulatedProvider() if args.provider == "simulated" else OllamaProvider.from_environment()
    )
    backend = MiniLMBackend(args.minilm_dir) if args.minilm_dir else DeterministicTestBackend()
    registry = PolicyRegistry(parse_directory(Path("policies/corpus")))
    retriever = HybridRetriever(
        BM25(registry.chunks), DenseIndex(registry.chunks, backend), registry.fingerprint
    )
    scope = ClaimScope(
        "synthetic-demo", args.session, args.claim or "demo-" + args.session, args.member
    )
    args.workspace.mkdir(parents=True, exist_ok=True)
    print(f"Modo conversacional {provider.name} | embeddings {backend.model_name}")
    with open_synthetic_runtime(
        registry,
        database=args.workspace / "claims.sqlite",
        dataset=Path("synthetic_data/integrations.json"),
        review_database=args.workspace / "reviews.sqlite",
    ) as runtime:
        flow = ClaimFlow(
            runtime,
            registry,
            retriever,
            provider,
            reference_date=date(2032, 4, 7),
            model_extraction=args.model_extraction,
        )
        flow.start(scope)
        if (
            args.message
            or args.attach
            or args.identify
            or args.replace_primary
            or args.continue_claim
        ):
            request = TurnInput(
                message=args.message,
                attachments=tuple(p.read_bytes() for p in args.attach),
                confirm_member=args.identify,
                continue_claim=args.continue_claim,
                replace_primary=args.replace_primary,
            )
            display(flow.turn(scope, request), trace=args.trace)
        else:
            interactive(flow, scope, trace=args.trace)


if __name__ == "__main__":
    main()
