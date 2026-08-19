"""Renders evals/results/baseline.json as a markdown table and splices it into README.md.

Nothing in the README's Results table is hand-typed - `make eval` regenerates both the results
file and this table from the same run, so the two can't drift out of sync with each other.
"""

import argparse
import json
from pathlib import Path

from evals.models import ScenarioOutcome, TierReport

RESULTS_PATH = Path("evals/results/baseline.json")
README_PATH = Path("README.md")
BEGIN_MARKER = "<!-- BEGIN:ABLATION -->"
END_MARKER = "<!-- END:ABLATION -->"


def _load_reports(path: Path) -> dict[str, TierReport]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        name: TierReport(
            tier=data["tier"],
            outcomes=[ScenarioOutcome(**o) for o in data["outcomes"]],
        )
        for name, data in payload.items()
    }


def render_table(reports: dict[str, TierReport]) -> str:
    n = len(next(iter(reports.values())).outcomes) if reports else 0
    lines = [
        f"Retrieval eval, {n} hand-labeled scenarios (`evals/datasets/retrieval_v1.json`). A hit "
        "requires both the right document and the right passage - see `evals/score.py`. "
        "Determination accuracy and an agentic tier are scoped but not built; see README's "
        "Architecture section.",
        "",
        "| Tier | hit@1 | hit@3 | MRR | Avg latency | Cost/query |",
        "|---|---|---|---|---|---|",
    ]
    order = ["naive", "reranked"]
    for name in order:
        report = reports.get(name)
        if report is None:
            continue
        lines.append(
            f"| {report.tier} | {report.hit_rate_at(1):.0%} | {report.hit_rate_at(3):.0%} | "
            f"{report.mean_reciprocal_rank():.3f} | "
            f"{report.mean_latency_seconds() * 1000:.0f}ms | $0 (local models) |"
        )
    return "\n".join(lines)


def write_readme(table: str) -> None:
    content = README_PATH.read_text(encoding="utf-8")
    if BEGIN_MARKER not in content or END_MARKER not in content:
        raise SystemExit(f"README.md is missing {BEGIN_MARKER}/{END_MARKER} markers")

    before, rest = content.split(BEGIN_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    new_content = f"{before}{BEGIN_MARKER}\n{table}\n{END_MARKER}{after}"
    README_PATH.write_text(new_content, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-readme", action="store_true")
    args = parser.parse_args()

    reports = _load_reports(RESULTS_PATH)
    table = render_table(reports)
    print(table)

    if args.write_readme:
        write_readme(table)
