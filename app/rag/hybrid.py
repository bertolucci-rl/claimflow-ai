"""Reciprocal Rank Fusion preserves source ranks; scores never imply authority."""

from app.domain.types import SafetyError
from app.rag.codec import text_hash
from app.rag.contracts import (
    FusionContribution,
    RetrievalQuery,
    RetrievalResult,
    RetrievalTrace,
    RetrievedChunk,
)
from app.rag.dense import DenseIndex
from app.rag.sparse import BM25


def fuse(
    sparse: tuple[RetrievedChunk, ...],
    dense: tuple[RetrievedChunk, ...],
    top_k: int,
    constant: int = 60,
) -> tuple[tuple[RetrievedChunk, ...], tuple[FusionContribution, ...]]:
    if constant < 1 or top_k < 1:
        raise SafetyError("Invalid fusion settings")
    sources = []
    for hits in (sparse, dense):
        if len({h.chunk.chunk_id for h in hits}) != len(hits) or tuple(
            h.rank for h in hits
        ) != tuple(range(1, len(hits) + 1)):
            raise SafetyError("Duplicate chunks or invalid source ranks")
        sources.append({h.chunk.chunk_id: h for h in hits})
    a, b = sources
    contributions = []
    for key in sorted(a.keys() | b.keys()):
        if key in a and key in b and a[key].chunk != b[key].chunk:
            raise SafetyError("Conflicting chunk payloads")
        ar = a[key].rank if key in a else None
        br = b[key].rank if key in b else None
        contributions.append(
            FusionContribution(
                chunk_id=key,
                sparse_rank=ar,
                dense_rank=br,
                sparse_contribution=1.0 / (constant + ar) if ar else 0.0,
                dense_contribution=1.0 / (constant + br) if br else 0.0,
            )
        )
    contributions.sort(key=lambda c: (-(c.sparse_contribution + c.dense_contribution), c.chunk_id))
    hits = tuple(
        RetrievedChunk(
            chunk=(a.get(c.chunk_id) or b[c.chunk_id]).chunk,
            method="hybrid",
            raw_score=c.sparse_contribution + c.dense_contribution,
            rank=i,
        )
        for i, c in enumerate(contributions[:top_k], 1)
    )
    return hits, tuple(contributions)


class HybridRetriever:
    def __init__(
        self,
        sparse: BM25,
        dense: DenseIndex,
        corpus_fingerprint: str,
        candidate_k: int = 10,
        rrf_constant: int = 60,
    ) -> None:
        if sparse.chunks != dense.chunks or not 1 <= candidate_k <= 100 or rrf_constant < 1:
            raise SafetyError("Incompatible indices or invalid hybrid settings")
        self.sparse, self.dense = sparse, dense
        self.corpus_fingerprint = corpus_fingerprint
        self.candidate_k, self.rrf_constant = candidate_k, rrf_constant

    def search(self, query: RetrievalQuery) -> RetrievalResult:
        query = RetrievalQuery.model_validate(query.model_dump())
        expanded = query.model_copy(update={"top_k": max(query.top_k, self.candidate_k)})
        sparse, dense = self.sparse.search(expanded), self.dense.search(expanded)
        hits, contributions = fuse(sparse, dense, query.top_k, self.rrf_constant)
        return RetrievalResult(
            hits=hits,
            trace=RetrievalTrace(
                query_fingerprint=text_hash(query.text),
                corpus_fingerprint=self.corpus_fingerprint,
                sparse=sparse,
                dense=dense,
                fusion=contributions,
                rrf_constant=self.rrf_constant,
            ),
        )
