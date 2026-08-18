from backend.app.core.citations import CitationAnchor


def test_anchor_renders_human_readable_reference() -> None:
    anchor = CitationAnchor("L33797", ("Coverage Indications", "Limitations"), 3)
    assert anchor.render() == "L33797 § Coverage Indications > Limitations ¶3"


def test_anchors_are_hashable_for_set_scoring() -> None:
    a = CitationAnchor("L33797", ("Coverage Indications",), 1)
    b = CitationAnchor("L33797", ("Coverage Indications",), 1)
    assert {a, b} == {a}
