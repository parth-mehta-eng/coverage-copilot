"""Naive vector search - the "naive RAG" tier of the eval harness's ablation table."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.citations import CitationAnchor
from backend.app.ingest.embed import encode_query
from backend.app.ingest.models import CoverageChunk
from backend.app.retrieval.models import RetrievedChunk


def vector_search(
    session: Session, query: str, top_k: int = 50, source: str | None = None
) -> list[RetrievedChunk]:
    """Cosine similarity search. `source` restricts to 'ncd' or 'lcd' when the caller knows it."""
    query_vector = encode_query(query)
    distance = CoverageChunk.embedding.cosine_distance(query_vector)

    stmt = select(CoverageChunk, distance.label("distance"))
    if source is not None:
        stmt = stmt.where(CoverageChunk.source == source)
    stmt = stmt.order_by("distance").limit(top_k)

    results: list[RetrievedChunk] = []
    for chunk, distance_value in session.execute(stmt).all():
        results.append(
            RetrievedChunk(
                anchor=CitationAnchor(chunk.document_id, tuple(chunk.section_path), chunk.ordinal),
                text=chunk.text,
                quantifier=chunk.quantifier,
                score=1.0 - distance_value,
            )
        )
    return results
