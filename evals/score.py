from backend.app.retrieval.models import RetrievedChunk
from evals.models import Scenario


def is_hit(chunk: RetrievedChunk, scenario: Scenario) -> bool:
    """A hit requires both the right document AND the right passage within it.

    Document-id-only matching would pass for any chunk of a 33-chunk document, which is not
    what "the system found the criterion" means - see ADR 0001 on why citation accuracy, not
    just document-level relevance, is the metric this system is built around.
    """
    return (
        chunk.anchor.document_id == scenario.expected_document_id
        and scenario.expected_text_contains.lower() in chunk.text.lower()
    )


def first_hit_rank(results: list[RetrievedChunk], scenario: Scenario) -> int | None:
    for rank, chunk in enumerate(results, start=1):
        if is_hit(chunk, scenario):
            return rank
    return None
