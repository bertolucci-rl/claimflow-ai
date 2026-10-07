"""Deterministic BM25, Unicode words plus intact hyphenated/underscored identifiers."""

import math
import re
import unicodedata
from collections import Counter

from app.domain.types import SafetyError
from app.rag.contracts import Chunk, RetrievalQuery, RetrievedChunk

TOKENIZER_VERSION = "nfkc-casefold-identifiers-v1"


def tokenize(text: str) -> tuple[str, ...]:
    words = re.findall(r"\w+(?:[-]\w+)*", unicodedata.normalize("NFKC", text).casefold())
    # Preserve exact IDs and expose components for short natural-language queries.
    return tuple(
        t
        for w in words
        for t in ((w, *re.split(r"[-_]", w)) if "-" in w or "_" in w else (w,))
        if t
    )


def validate_chunks(chunks: tuple[Chunk, ...]) -> None:
    if not chunks or len({c.chunk_id for c in chunks}) != len(chunks):
        raise SafetyError("Empty index or duplicate chunk IDs")


class BM25:
    def __init__(self, chunks: tuple[Chunk, ...], k1: float = 1.5, b: float = 0.75) -> None:
        validate_chunks(chunks)
        if not math.isfinite(k1) or k1 <= 0 or not math.isfinite(b) or not 0 <= b <= 1:
            raise SafetyError("Invalid BM25 configuration")
        self.chunks, self.k1, self.b = chunks, k1, b
        self.terms = tuple(Counter(tokenize(c.text)) for c in chunks)
        self.lengths = tuple(sum(t.values()) for t in self.terms)
        self.average = sum(self.lengths) / len(chunks) or 1.0
        self.df: Counter[str] = Counter(t for terms in self.terms for t in terms)

    def search(self, query: RetrievalQuery) -> tuple[RetrievedChunk, ...]:
        query = RetrievalQuery.model_validate(query.model_dump())
        terms = set(tokenize(query.text))
        scored: list[tuple[Chunk, float]] = []
        for chunk, counts, length in zip(self.chunks, self.terms, self.lengths, strict=True):
            score = 0.0
            for term in sorted(terms):
                frequency = counts.get(term, 0)
                if frequency:
                    inverse = math.log(
                        1 + (len(self.chunks) - self.df[term] + 0.5) / (self.df[term] + 0.5)
                    )
                    score += (
                        inverse
                        * frequency
                        * (self.k1 + 1)
                        / (frequency + self.k1 * (1 - self.b + self.b * length / self.average))
                    )
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda row: (-row[1], row[0].chunk_id))
        return tuple(
            RetrievedChunk(chunk=c, method="bm25", raw_score=s, rank=i)
            for i, (c, s) in enumerate(scored[: query.top_k], 1)
        )
