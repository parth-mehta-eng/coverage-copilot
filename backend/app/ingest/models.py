from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.db import Base
from backend.app.ingest.embed import EMBEDDING_DIM


class CoverageChunk(Base):
    """One retrievable leaf, mirroring CitationAnchor + Chunk from the ingest pipeline.

    (source, document_id, ordinal) is the citation anchor's tuple identity, stored as separate
    columns rather than a composite key so it can be indexed and queried directly.
    """

    __tablename__ = "coverage_chunks"
    __table_args__ = (
        UniqueConstraint("source", "document_id", "ordinal", name="uq_chunk_anchor"),
        Index(
            "ix_coverage_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(8))
    document_id: Mapped[str] = mapped_column(String(32))
    section_path: Mapped[list[str]] = mapped_column(ARRAY(String))
    ordinal: Mapped[int]
    quantifier: Mapped[str | None] = mapped_column(String(8))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
