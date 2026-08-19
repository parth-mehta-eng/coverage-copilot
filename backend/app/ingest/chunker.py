"""Chunk CMS coverage HTML into leaf criteria blocks that carry their governing context.

See ADR 0001, including the 2026-08-18 revision. The corpus has no heading tags, so the
parent chain is reconstructed from <strong> pseudo-headings and list nesting rather than parsed.
"""

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from backend.app.core.citations import CitationAnchor

# A document whose flattened text fits in one chunk stays whole; anything longer goes through
# per-element structural chunking. This used to be a separate, larger threshold (6000 chars,
# "most documents don't need splitting") on the theory that short-of-6000 documents were fine
# left unstructured. That was wrong: NCD 20.29's indication field is 4060 chars flattened - under
# the old threshold, so it took the whole-doc shortcut, then got blindly sentence-packed by
# _explode_oversized because 4060 > MAX_LEAF_CHARS anyway. The nested "Wagner grade III" criterion
# ADR 0001 was written to protect never went through _context_for at all: 422 of 1198 real
# documents (35% of the corpus) fell in that same gap between the two thresholds. One threshold -
# "does this need to be split at all" - both decisions now use the same answer.
MAX_LEAF_CHARS = 1800

# Leaves shorter than this carry no standalone retrieval signal ("Sex;", "Stroke;"). They are
# real criteria, not noise, so they are merged with their siblings rather than dropped.
COALESCE_BELOW_CHARS = 40

# CMS uses these as "this section is intentionally blank". They are not criteria.
_NULL_MARKERS = {"na", "n/a", "n/a.", "na.", "none", "none.", "not applicable"}

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")

_QUANTIFIER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("all", re.compile(r"\ball of the following\b", re.I)),
    ("all", re.compile(r"\bfollowing (?:two|three|four|five|\d+) criteria\b", re.I)),
    ("all", re.compile(r"\beach of the following\b", re.I)),
    ("any", re.compile(r"\b(?:any|one|either) of the following\b", re.I)),
    ("any", re.compile(r"\bat least one of the following\b", re.I)),
]


def detect_quantifier(stem: str) -> str | None:
    """Return 'all' or 'any' when a stem states how its sub-criteria combine.

    Stored as a field rather than left implicit in prose, because losing the conjunction is the
    specific failure ADR 0001 exists to prevent.
    """
    for label, pattern in _QUANTIFIER_PATTERNS:
        if pattern.search(stem):
            return label
    return None


@dataclass(slots=True)
class Chunk:
    anchor: CitationAnchor
    text: str
    context_path: tuple[str, ...] = field(default_factory=tuple)
    quantifier: str | None = None

    def to_embedding_input(self) -> str:
        """Context chain is prepended so the embedding reflects the governed meaning."""
        parts = list(self.context_path)
        if self.quantifier:
            parts.append(f"[{self.quantifier} of the following must hold]")
        parts.append(self.text)
        return "\n".join(parts)


def _is_null_marker(text: str) -> bool:
    return text.strip().lower().rstrip(".;:") in {m.rstrip(".") for m in _NULL_MARKERS}


def _coalesce(chunks: list[Chunk]) -> list[Chunk]:
    """Merge runs of short leaves that share a context path into one retrievable chunk.

    A four-character leaf like "Sex;" is a genuine criterion but has no embedding signal of
    its own. Merging siblings preserves the criterion while giving retrieval something to
    match on. Ordinals are reassigned so anchors stay dense and unique.
    """
    merged: list[Chunk] = []
    for chunk in chunks:
        previous = merged[-1] if merged else None
        mergeable = (
            previous is not None
            and len(chunk.text) < COALESCE_BELOW_CHARS
            and len(previous.text) < COALESCE_BELOW_CHARS
            and previous.context_path == chunk.context_path
            and previous.quantifier == chunk.quantifier
        )
        if mergeable and previous is not None:
            previous.text = f"{previous.text} {chunk.text}".strip()
        else:
            merged.append(chunk)

    for ordinal, chunk in enumerate(merged):
        chunk.anchor = CitationAnchor(chunk.anchor.document_id, chunk.anchor.section_path, ordinal)
    return merged


def _split_oversized(text: str, max_chars: int) -> list[str]:
    """Greedily pack sentences into pieces under max_chars; hard-wrap anything still oversized.

    A single "sentence" (as delimited by punctuation) can itself exceed max_chars - CMS text
    that lists items via <br> rather than <li> reads as one run with few or no sentence breaks.
    The greedy pack alone would emit that run whole; the post-pass below guarantees the cap.
    """
    sentences = [s for s in _SENTENCE_BOUNDARY.split(text) if s]
    if not sentences:
        sentences = [text]

    pieces: list[str] = []
    current: list[str] = []
    current_len = 0
    for sentence in sentences:
        if current and current_len + len(sentence) + 1 > max_chars:
            pieces.append(" ".join(current))
            current, current_len = [], 0
        current.append(sentence)
        current_len += len(sentence) + 1
    if current:
        pieces.append(" ".join(current))

    final: list[str] = []
    for piece in pieces:
        if len(piece) <= max_chars:
            final.append(piece)
        else:
            final.extend(piece[i : i + max_chars] for i in range(0, len(piece), max_chars))
    return final


def _explode_oversized(chunks: list[Chunk]) -> list[Chunk]:
    """Apply the leaf-size cap uniformly, regardless of which path produced the chunk."""
    result: list[Chunk] = []
    for chunk in chunks:
        if len(chunk.text) <= MAX_LEAF_CHARS:
            result.append(chunk)
            continue
        for piece in _split_oversized(chunk.text, MAX_LEAF_CHARS):
            result.append(
                Chunk(
                    anchor=chunk.anchor,
                    text=piece,
                    context_path=chunk.context_path,
                    quantifier=chunk.quantifier,
                )
            )
    return result


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _stem_of(tag: Tag) -> str:
    """Text belonging to a list item itself, excluding its nested sub-lists."""
    parts = [
        child if isinstance(child, str) else child.get_text(" ")
        for child in tag.children
        if isinstance(child, str) or (isinstance(child, Tag) and child.name not in {"ol", "ul"})
    ]
    return _clean(" ".join(parts))


def chunk_document(document_id: str, title: str, html: str) -> list[Chunk]:
    """Split one coverage document into chunks carrying reconstructed context."""
    soup = BeautifulSoup(html or "", "lxml")
    full_text = _clean(soup.get_text(" "))
    if not full_text or _is_null_marker(full_text):
        return []

    # Default path: the median NCD is ~891 chars and stays whole, needing no leaf-split either.
    if len(full_text) <= MAX_LEAF_CHARS:
        whole = Chunk(
            anchor=CitationAnchor(document_id, (title,), 0),
            text=full_text,
            context_path=(title,),
        )
        return _coalesce(_explode_oversized([whole]))

    chunks: list[Chunk] = []
    ordinal = 0
    heading = title

    for element in soup.find_all(["p", "li"]):
        if not isinstance(element, Tag):
            continue

        # <strong> in a bare <p> is this corpus's substitute for a section heading.
        if element.name == "p":
            strong = element.find("strong")
            if strong is not None and _clean(strong.get_text(" ")) == _clean(element.get_text(" ")):
                heading = _clean(strong.get_text(" ")) or heading
                continue

        # A <li> that only wraps a sub-list is a stem, not a leaf; its text rides on its children.
        if element.name == "li" and element.find(["ol", "ul"]) is not None:
            continue

        text = _stem_of(element) if element.name == "li" else _clean(element.get_text(" "))
        if not text or _is_null_marker(text):
            continue

        path, quantifier = _context_for(element, title, heading)
        chunks.append(
            Chunk(
                anchor=CitationAnchor(document_id, path, ordinal),
                text=text,
                context_path=path,
                quantifier=quantifier,
            )
        )
        ordinal += 1

    return _coalesce(_explode_oversized(chunks))


def _context_for(element: Tag, title: str, heading: str) -> tuple[tuple[str, ...], str | None]:
    """Walk up enclosing list items to rebuild the governing chain and its quantifier."""
    stems: list[str] = []
    quantifier: str | None = None

    for ancestor in element.parents:
        if not isinstance(ancestor, Tag):
            continue
        if ancestor.name in {"ol", "ul"}:
            stem = _preceding_stem(ancestor)
            if stem:
                if quantifier is None:
                    quantifier = detect_quantifier(stem)
                stems.append(stem)
        elif ancestor.name == "li":
            stem = _stem_of(ancestor)
            if stem:
                if quantifier is None:
                    quantifier = detect_quantifier(stem)
                stems.append(stem)

    path = [title]
    if heading and heading != title:
        path.append(heading)
    path.extend(reversed(stems))
    return tuple(path), quantifier


def _preceding_stem(list_tag: Tag) -> str:
    """The paragraph immediately before a list usually carries its 'following...' stem."""
    previous = list_tag.find_previous_sibling()
    if isinstance(previous, Tag) and previous.name == "p":
        return _clean(previous.get_text(" "))
    return ""
