from backend.app.ingest.chunker import (
    MAX_LEAF_CHARS,
    chunk_document,
    detect_quantifier,
)

# Condensed from the real NCD 20.29 (Hyperbaric Oxygen Therapy) export. The nested <ol type="a">
# under a "following three criteria" stem is the exact structure ADR 0001 exists to protect.
HBO_HTML = """
<p><strong>A. Covered Conditions</strong></p>
<p>Program reimbursement for HBO therapy will be limited to the following conditions:</p>
<ol>
<li>Acute carbon monoxide intoxication,</li>
<li>Decompression illness,</li>
<li>Diabetic wounds of the lower extremities in patients who meet the following three criteria:
  <ol type="a">
  <li>Patient has type I or type II diabetes and has a lower extremity wound due to diabetes;</li>
  <li>Patient has a wound classified as Wagner grade III or higher; and</li>
  <li>Patient has failed an adequate course of standard wound therapy.</li>
  </ol>
</li>
</ol>
<p><strong>B. Noncovered Conditions</strong></p>
<p>All other indications not specified above are not covered.</p>
"""


def test_short_document_stays_whole() -> None:
    chunks = chunk_document("20.1", "Vitamin B12 Injections", "<p>Covered for anemia.</p>")
    assert len(chunks) == 1
    assert chunks[0].anchor.ordinal == 0
    assert chunks[0].text == "Covered for anemia."


def test_empty_document_yields_nothing() -> None:
    assert chunk_document("20.1", "Empty", "") == []


def _padded(html: str) -> str:
    # Force the structural path; the median NCD is far below MAX_LEAF_CHARS on its own.
    return html + "<p>" + ("filler clinical narrative. " * (MAX_LEAF_CHARS // 20)) + "</p>"


def test_nested_criterion_keeps_its_parent_condition() -> None:
    chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", _padded(HBO_HTML))
    wagner = next(c for c in chunks if "Wagner grade III" in c.text)

    joined = " ".join(wagner.context_path)
    assert "Diabetic wounds of the lower extremities" in joined
    assert "A. Covered Conditions" in joined


def test_nested_criterion_records_conjunctive_quantifier() -> None:
    chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", _padded(HBO_HTML))
    wagner = next(c for c in chunks if "Wagner grade III" in c.text)

    # Losing this is how a sufficient condition gets reported as a necessary one.
    assert wagner.quantifier == "all"


def test_embedding_input_carries_context_and_quantifier() -> None:
    chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", _padded(HBO_HTML))
    wagner = next(c for c in chunks if "Wagner grade III" in c.text)

    text = wagner.to_embedding_input()
    assert "[all of the following must hold]" in text
    assert text.endswith(wagner.text)


def test_covered_and_noncovered_headings_do_not_bleed() -> None:
    chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", _padded(HBO_HTML))
    noncovered = next(c for c in chunks if "All other indications" in c.text)

    assert "B. Noncovered Conditions" in noncovered.context_path
    assert "A. Covered Conditions" not in noncovered.context_path


def test_anchors_are_unique_within_a_document() -> None:
    chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", _padded(HBO_HTML))
    assert len({c.anchor for c in chunks}) == len(chunks)


class TestDetectQuantifier:
    def test_all_of_the_following(self) -> None:
        assert detect_quantifier("meets all of the following:") == "all"

    def test_numbered_criteria_reads_as_conjunctive(self) -> None:
        assert detect_quantifier("patients who meet the following three criteria:") == "all"

    def test_any_of_the_following(self) -> None:
        assert detect_quantifier("meets any of the following:") == "any"

    def test_plain_stem_has_no_quantifier(self) -> None:
        assert detect_quantifier("limited to the following conditions:") is None


class TestNullMarkers:
    def test_na_document_yields_nothing(self) -> None:
        assert chunk_document("20.32", "Section", "<p>NA</p>") == []

    def test_n_slash_a_with_period_yields_nothing(self) -> None:
        assert chunk_document("200.3", "Section", "<p>N/A.</p>") == []

    def test_null_marker_leaf_is_dropped_but_siblings_survive(self) -> None:
        html = _padded("<p><strong>A. Criteria</strong></p><p>N/A</p><p>Real criterion text.</p>")
        texts = [c.text for c in chunk_document("20.1", "T", html)]
        assert "Real criterion text." in texts
        assert not any(t.strip().upper() in {"NA", "N/A"} for t in texts)


class TestCoalescing:
    SHORT_LIST = """
    <p><strong>Risk Factors</strong></p>
    <p>The following are considered:</p>
    <ol><li>Age;</li><li>Sex;</li><li>Stroke;</li></ol>
    """

    def test_short_siblings_merge_into_one_chunk(self) -> None:
        chunks = chunk_document("20.37", "Risk", _padded(self.SHORT_LIST))
        merged = [c for c in chunks if "Age;" in c.text]
        assert len(merged) == 1
        # All three criteria survive in one retrievable chunk rather than three unsearchable ones.
        assert "Sex;" in merged[0].text
        assert "Stroke;" in merged[0].text

    def test_coalescing_keeps_ordinals_dense_and_unique(self) -> None:
        chunks = chunk_document("20.37", "Risk", _padded(self.SHORT_LIST))
        ordinals = [c.anchor.ordinal for c in chunks]
        assert ordinals == list(range(len(chunks)))

    def test_long_chunks_are_never_merged(self) -> None:
        long_a = "A" * 200
        long_b = "B" * 200
        html = _padded(f"<p><strong>H</strong></p><p>{long_a}</p><p>{long_b}</p>")
        texts = [c.text for c in chunk_document("20.1", "T", html)]
        assert long_a in texts
        assert long_b in texts

    def test_siblings_under_different_context_do_not_merge(self) -> None:
        html = _padded(
            "<p><strong>A. Covered</strong></p><p>Age;</p>"
            "<p><strong>B. Noncovered</strong></p><p>Sex;</p>"
        )
        chunks = chunk_document("20.1", "T", html)
        age = next(c for c in chunks if "Age;" in c.text)
        assert "Sex;" not in age.text


class TestLeafSizeCap:
    def test_huge_unstructured_paragraph_is_capped(self) -> None:
        # Some LCDs use <br> rather than <li> to fake a list, producing one flat run with no
        # sentence-ending punctuation to split on - the real L33444 failure mode.
        bullet_run = " • ".join(
            f"finding number {i} with no terminal punctuation" for i in range(200)
        )
        html = f"<p><strong>H</strong></p><p>{bullet_run}</p>"
        chunks = chunk_document("L99999", "T", html)
        assert all(len(c.text) <= MAX_LEAF_CHARS for c in chunks)

    def test_capped_pieces_still_carry_context(self) -> None:
        bullet_run = " • ".join(
            f"finding number {i} with no terminal punctuation" for i in range(200)
        )
        html = f"<p><strong>H</strong></p><p>{bullet_run}</p>"
        chunks = chunk_document("L99999", "T", html)
        assert all(c.context_path for c in chunks)

    def test_single_unstructured_paragraph_over_the_cap_is_still_capped(self) -> None:
        # No <li>/<ol> at all - the structural path finds one leaf (the whole <p>), which still
        # needs exploding. Pins that exploding happens regardless of which path produced the leaf.
        text = "word " * (MAX_LEAF_CHARS // 5 + 50)
        chunks = chunk_document("20.1", "T", f"<p>{text}</p>")
        assert len(text) > MAX_LEAF_CHARS
        assert all(len(c.text) <= MAX_LEAF_CHARS for c in chunks)

    def test_normal_sized_leaves_pass_through_unmodified(self) -> None:
        chunks = chunk_document("20.1", "T", _padded(HBO_HTML))
        wagner = next(c for c in chunks if "Wagner grade III" in c.text)
        assert wagner.text == "Patient has a wound classified as Wagner grade III or higher; and"


class TestSingleThresholdRegression:
    """Pins the actual production bug: the real NCD 20.29 is 4060 chars flattened - short enough
    that the old, separate SPLIT_THRESHOLD_CHARS (6000) sent it down the whole-document shortcut,
    long enough that it then exceeded MAX_LEAF_CHARS (1800) and got blindly sentence-packed with
    zero context reconstruction. The "Wagner grade III" criterion this test file was built around
    silently lost its governing conditions in production while every unit test here passed, because
    _padded() only ever tested sizes past the *old* higher threshold. One threshold now decides
    both "does this need splitting" and "does this need structure" - see the note in chunker.py.
    """

    def test_document_in_the_old_blind_spot_still_gets_context_and_quantifier(self) -> None:
        # ~3.1k chars flattened: over MAX_LEAF_CHARS, comfortably under the old 6000 threshold -
        # exactly NCD 20.29's real shape.
        html = _padded(HBO_HTML)
        assert MAX_LEAF_CHARS < len(html) < 6000

        chunks = chunk_document("20.29", "Hyperbaric Oxygen Therapy", html)
        wagner = next(c for c in chunks if "Wagner grade III" in c.text)

        assert wagner.quantifier == "all"
        assert "Diabetic wounds of the lower extremities" in " ".join(wagner.context_path)
