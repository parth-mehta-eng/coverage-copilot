"""Wire download -> parse -> chunk -> embed -> upsert into one reproducible pass.

Idempotent per document: existing rows for a (source, document_id) are deleted and replaced
in the same transaction, so re-running after a chunker change doesn't leave stale ordinals
behind or duplicate a document under a shifted anchor set.
"""

import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.ingest.chunker import Chunk, chunk_document
from backend.app.ingest.embed import encode_passages
from backend.app.ingest.models import CoverageChunk
from backend.app.ingest.parsers import SourceDocument, iter_lcd_documents, iter_ncd_documents

EMBED_BATCH_SIZE = 64


@dataclass(frozen=True, slots=True)
class LoadStats:
    documents: int
    chunks: int
    elapsed_seconds: float


def _load_source(session: Session, source: str, documents: list[SourceDocument]) -> int:
    chunk_count = 0
    pending: list[tuple[str, Chunk]] = []

    for doc in documents:
        session.execute(
            delete(CoverageChunk).where(
                CoverageChunk.source == source, CoverageChunk.document_id == doc.document_id
            )
        )
        for chunk in chunk_document(doc.document_id, doc.title, doc.html):
            pending.append((doc.document_id, chunk))

    for batch_start in range(0, len(pending), EMBED_BATCH_SIZE):
        batch = pending[batch_start : batch_start + EMBED_BATCH_SIZE]
        vectors = encode_passages([c.to_embedding_input() for _, c in batch])
        for (_document_id, chunk), vector in zip(batch, vectors, strict=True):
            session.add(
                CoverageChunk(
                    source=source,
                    document_id=chunk.anchor.document_id,
                    section_path=list(chunk.anchor.section_path),
                    ordinal=chunk.anchor.ordinal,
                    quantifier=chunk.quantifier,
                    text=chunk.text,
                    embedding=vector,
                )
            )
            chunk_count += 1

    return chunk_count


def load_all(session: Session, data_dir: Path) -> LoadStats:
    start = time.monotonic()

    ncd_docs = list(iter_ncd_documents(data_dir / "ncd.zip"))
    lcd_docs = list(iter_lcd_documents(data_dir / "current_lcd.zip"))

    chunk_count = _load_source(session, "ncd", ncd_docs)
    chunk_count += _load_source(session, "lcd", lcd_docs)

    return LoadStats(
        documents=len(ncd_docs) + len(lcd_docs),
        chunks=chunk_count,
        elapsed_seconds=time.monotonic() - start,
    )


if __name__ == "__main__":
    from backend.app.core.db import init_db, session_scope

    init_db()
    with session_scope() as session:
        stats = load_all(session, Path("data/raw"))
    print(
        f"loaded {stats.documents} documents, {stats.chunks} chunks in {stats.elapsed_seconds:.1f}s"
    )
