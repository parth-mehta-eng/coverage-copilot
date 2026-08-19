from dataclasses import dataclass

from backend.app.core.citations import CitationAnchor


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """One candidate, independent of how it was found - vector search, rerank, or agent hop.

    Decoupled from CoverageChunk (the ORM row) so retrieval/rerank/agent code never needs a
    live SQLAlchemy session to pass results around, and the eval harness can score a result
    without importing the DB layer at all.
    """

    anchor: CitationAnchor
    text: str
    quantifier: str | None
    score: float
