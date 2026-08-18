from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CitationAnchor:
    """Structural identity of a chunk, per ADR 0001.

    Frozen and hashable so the eval harness can score citations by set comparison rather than
    fuzzy text matching.
    """

    document_id: str
    section_path: tuple[str, ...]
    ordinal: int

    def render(self) -> str:
        return f"{self.document_id} § {' > '.join(self.section_path)} ¶{self.ordinal}"
