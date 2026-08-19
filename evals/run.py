"""Runs the retrieval eval across the naive and reranked tiers, writes evals/results/baseline.json.

Determination accuracy and the agentic tier are not here - they need an LLM step that doesn't
exist yet (see README's Architecture section). This measures the thing that's actually built:
does the right citation come back, and does reranking improve on naive vector search.
"""

import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.core.db import session_scope
from backend.app.retrieval.rerank import rerank
from backend.app.retrieval.search import vector_search
from evals.dataset import load_scenarios
from evals.models import ScenarioOutcome, TierReport
from evals.score import first_hit_rank

DATASET_PATH = Path("evals/datasets/retrieval_v1.json")
RESULTS_PATH = Path("evals/results/baseline.json")


def run() -> dict[str, TierReport]:
    settings = get_settings()
    scenarios = load_scenarios(DATASET_PATH)

    naive_outcomes: list[ScenarioOutcome] = []
    reranked_outcomes: list[ScenarioOutcome] = []

    with session_scope() as session:
        for scenario in scenarios:
            start = time.monotonic()
            candidates = vector_search(session, scenario.query, top_k=settings.candidate_pool)
            naive_elapsed = time.monotonic() - start
            naive_outcomes.append(
                ScenarioOutcome(
                    scenario_id=scenario.id,
                    hit_rank=first_hit_rank(candidates[: settings.top_k], scenario),
                    latency_seconds=naive_elapsed,
                )
            )

            start = time.monotonic()
            reranked = rerank(scenario.query, candidates, top_k=settings.top_k)
            reranked_elapsed = time.monotonic() - start + naive_elapsed
            reranked_outcomes.append(
                ScenarioOutcome(
                    scenario_id=scenario.id,
                    hit_rank=first_hit_rank(reranked, scenario),
                    latency_seconds=reranked_elapsed,
                )
            )

    return {
        "naive": TierReport(tier="naive", outcomes=naive_outcomes),
        "reranked": TierReport(tier="reranked", outcomes=reranked_outcomes),
    }


def write_results(reports: dict[str, TierReport]) -> None:
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        tier_name: {
            "tier": report.tier,
            "outcomes": [asdict(o) for o in report.outcomes],
        }
        for tier_name, report in reports.items()
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="run every configured tier")
    parser.parse_args()

    results = run()
    write_results(results)

    for name, report in results.items():
        print(
            f"{name:>10}  hit@1={report.hit_rate_at(1):.2f}  hit@3={report.hit_rate_at(3):.2f}  "
            f"mrr={report.mean_reciprocal_rank():.3f}  "
            f"latency={report.mean_latency_seconds() * 1000:.0f}ms"
        )
