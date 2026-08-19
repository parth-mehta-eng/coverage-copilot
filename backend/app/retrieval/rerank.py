"""Cross-encoder reranking - the "reranked" tier of the eval harness's ablation table.

ADR 0001's chunks are short and variable-length by design (a leaf plus context, not a fixed
window), which gives bi-encoder cosine similarity less signal per chunk than a uniform window
would. A cross-encoder scores (query, chunk) jointly rather than comparing two independent
embeddings, which is the standard fix - at the cost of one model pass per candidate, so it runs
only over vector_search's top candidate_pool, not the whole corpus.
"""

from dataclasses import replace
from functools import lru_cache

from sentence_transformers import CrossEncoder

from backend.app.retrieval.models import RetrievedChunk

RERANK_MODEL = "BAAI/bge-reranker-base"


@lru_cache
def _model() -> CrossEncoder:
    model: CrossEncoder = CrossEncoder(RERANK_MODEL)
    return model


def rerank(query: str, candidates: list[RetrievedChunk], top_k: int = 8) -> list[RetrievedChunk]:
    if not candidates:
        return []

    pairs = [(query, candidate.text) for candidate in candidates]
    scores = _model().predict(pairs)

    scored = [
        replace(candidate, score=float(score))
        for candidate, score in zip(candidates, scores, strict=True)
    ]
    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_k]
