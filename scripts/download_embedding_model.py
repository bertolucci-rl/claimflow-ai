"""Explicit download of a fixed public model snapshot; never uploads corpus/query data."""

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

from app.rag.dense import MODEL_ID, MODEL_REVISION


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path(".local/models/minilm"))
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    files = {}
    for remote, name in (("onnx/model.onnx", "model.onnx"), ("tokenizer.json", "tokenizer.json")):
        path = args.destination / name
        url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{remote}"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        path.write_bytes(data)
        files[name] = hashlib.sha256(data).hexdigest()
        print(f"Downloaded {name}: {len(data)} bytes")
    (args.destination / "manifest.json").write_text(
        json.dumps({"model": MODEL_ID, "revision": MODEL_REVISION, "files": files}, indent=2)
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
