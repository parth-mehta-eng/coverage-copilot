from pathlib import Path

import pytest

from evals.models import ScenarioOutcome, TierReport
from evals.report import BEGIN_MARKER, END_MARKER, render_table, write_readme


def _reports() -> dict[str, TierReport]:
    naive = TierReport(
        tier="naive",
        outcomes=[
            ScenarioOutcome(scenario_id="a", hit_rank=1, latency_seconds=0.05),
            ScenarioOutcome(scenario_id="b", hit_rank=None, latency_seconds=0.05),
        ],
    )
    reranked = TierReport(
        tier="reranked",
        outcomes=[
            ScenarioOutcome(scenario_id="a", hit_rank=1, latency_seconds=0.15),
            ScenarioOutcome(scenario_id="b", hit_rank=1, latency_seconds=0.15),
        ],
    )
    return {"naive": naive, "reranked": reranked}


class TestRenderTable:
    def test_includes_both_tiers(self) -> None:
        table = render_table(_reports())
        assert "naive" in table
        assert "reranked" in table

    def test_reflects_scenario_count(self) -> None:
        table = render_table(_reports())
        assert "2 hand-labeled scenarios" in table

    def test_empty_reports_does_not_crash(self) -> None:
        assert render_table({}) is not None


class TestWriteReadme:
    def test_replaces_content_between_markers(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        readme = tmp_path / "README.md"
        readme.write_text(
            f"# Title\n\nSome intro.\n\n{BEGIN_MARKER}\nold table\n{END_MARKER}\n\nMore text.\n",
            encoding="utf-8",
        )
        import evals.report as report_module

        monkeypatch.setattr(report_module, "README_PATH", readme)

        write_readme("new table content")

        content = readme.read_text(encoding="utf-8")
        assert "new table content" in content
        assert "old table" not in content
        assert "Some intro." in content
        assert "More text." in content

    def test_missing_markers_raises(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        readme = tmp_path / "README.md"
        readme.write_text("# Title\n\nNo markers here.\n", encoding="utf-8")
        import evals.report as report_module

        monkeypatch.setattr(report_module, "README_PATH", readme)

        with pytest.raises(SystemExit):
            write_readme("table")
