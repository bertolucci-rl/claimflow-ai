"""python -m ingest.build {build,load,validate,rebuild} --model-dir ..."""

import argparse
from pathlib import Path

from app.policy.registry import PolicyRegistry
from app.rag import lifecycle
from app.rag.dense import MiniLMBackend
from ingest.parser import parse_directory


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "load", "validate", "rebuild"))
    parser.add_argument("--corpus", type=Path, default=Path("policies/corpus"))
    parser.add_argument("--index", type=Path, default=Path(".local/retrieval/index.json"))
    parser.add_argument("--model-dir", type=Path, default=Path(".local/models/minilm"))
    args = parser.parse_args()
    registry = PolicyRegistry(parse_directory(args.corpus))
    backend = MiniLMBackend(args.model_dir)
    if args.operation in {"build", "rebuild"}:
        lifecycle.build(args.index, registry, backend, rebuild=args.operation == "rebuild")
    else:
        lifecycle.validate(args.index, registry, backend)
    print(f"{args.operation}: {registry.fingerprint}; {len(registry.chunks)} chunks")


if __name__ == "__main__":
    main()
