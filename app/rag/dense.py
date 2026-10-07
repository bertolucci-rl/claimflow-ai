"""Replaceable embedding interface, exact cosine search and local ONNX MiniLM."""

import importlib
import math
from pathlib import Path
from typing import Protocol

from app.domain.types import SafetyError
from app.rag.codec import digest, text_hash
from app.rag.contracts import Chunk, RetrievalQuery, RetrievedChunk
from app.rag.sparse import validate_chunks

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"


class EmbeddingBackend(Protocol):
    @property
    def identity(self) -> str: ...
    @property
    def dimension(self) -> int: ...
    @property
    def model_name(self) -> str: ...
    @property
    def model_version(self) -> str: ...
    def encode(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]: ...


def normalize_vector(vector: tuple[float, ...], dimension: int) -> tuple[float, ...]:
    if len(vector) != dimension or any(not math.isfinite(x) for x in vector):
        raise SafetyError("Invalid embedding dimensions or values")
    norm = math.sqrt(sum(x * x for x in vector))
    if norm == 0 or not math.isfinite(norm):
        raise SafetyError("Zero or overflowing embedding norm")
    return tuple(x / norm for x in vector)


class DenseIndex:
    def __init__(
        self,
        chunks: tuple[Chunk, ...],
        backend: EmbeddingBackend,
        vectors: tuple[tuple[float, ...], ...] | None = None,
    ) -> None:
        validate_chunks(chunks)
        self.chunks, self.backend = chunks, backend
        raw = backend.encode(tuple(c.text for c in chunks)) if vectors is None else vectors
        if len(raw) != len(chunks):
            raise SafetyError("Embedding count mismatch")
        self.vectors = tuple(normalize_vector(v, backend.dimension) for v in raw)

    def search(self, query: RetrievalQuery) -> tuple[RetrievedChunk, ...]:
        query = RetrievalQuery.model_validate(query.model_dump())
        encoded = self.backend.encode((query.text,))
        if len(encoded) != 1:
            raise SafetyError("Query embedding count mismatch")
        q = normalize_vector(encoded[0], self.backend.dimension)
        scores = [
            (c, sum(a * b for a, b in zip(q, v, strict=True)))
            for c, v in zip(self.chunks, self.vectors, strict=True)
        ]
        scores.sort(key=lambda row: (-row[1], row[0].chunk_id))
        return tuple(
            RetrievedChunk(chunk=c, method="dense", raw_score=float(s), rank=i)
            for i, (c, s) in enumerate(scores[: query.top_k], 1)
        )


class MiniLMBackend:
    """No network in constructor/inference. Files must be downloaded explicitly."""

    dimension = 384
    model_name = MODEL_ID
    model_version = MODEL_REVISION

    def __init__(self, model_dir: Path) -> None:
        import hashlib
        import json

        manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
        if manifest["model"] != MODEL_ID or manifest["revision"] != MODEL_REVISION:
            raise SafetyError("Wrong model revision")
        hashes = {}
        for name in ("model.onnx", "tokenizer.json"):
            hashes[name] = hashlib.sha256((model_dir / name).read_bytes()).hexdigest()
            if hashes[name] != manifest["files"][name]:
                raise SafetyError("Corrupted model artifact")
        # Lazy optional dependencies keep all ordinary tests offline/lightweight.
        ort = importlib.import_module("onnxruntime")
        tokenizers = importlib.import_module("tokenizers")
        self._np = importlib.import_module("numpy")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self._session = ort.InferenceSession(
            str(model_dir / "model.onnx"), opts, providers=["CPUExecutionProvider"]
        )
        self._tokenizer = tokenizers.Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=256)
        self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self.identity = digest(
            {
                "backend": "onnx-mean-l2/v1",
                "model": MODEL_ID,
                "revision": MODEL_REVISION,
                "files": hashes,
                "onnxruntime": ort.__version__,
                "tokenizers": tokenizers.__version__,
                "numpy": self._np.__version__,
            }
        )

    def encode(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        result: list[tuple[float, ...]] = []
        for start in range(0, len(texts), 16):
            tokens = self._tokenizer.encode_batch(list(texts[start : start + 16]))
            np = self._np
            ids = np.array([t.ids for t in tokens], dtype=np.int64)
            mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
            feeds = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.array([t.type_ids for t in tokens], dtype=np.int64),
            }
            output = self._session.run(
                None, {i.name: feeds[i.name] for i in self._session.get_inputs()}
            )[0]
            means = (output * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1)[:, None]
            for row in means:
                result.append(normalize_vector(tuple(float(x) for x in row), self.dimension))
        return tuple(result)


class DeterministicTestBackend:
    """Offline contract fixture only; forbidden in the quantitative evaluation CLI."""

    identity = "test-only-hash/v1"
    dimension = 16
    model_name = "test-only-hash"
    model_version = "v1"

    def encode(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        return tuple(
            tuple(float(int(text_hash(text)[i : i + 4], 16) + 1) for i in range(0, 64, 4))
            for text in texts
        )
