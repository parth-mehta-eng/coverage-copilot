import pytest

from evals.models import ScenarioOutcome, TierReport


def _report(hit_ranks: list[int | None], latency: float = 0.1) -> TierReport:
    outcomes = [
        ScenarioOutcome(scenario_id=str(i), hit_rank=r, latency_seconds=latency)
        for i, r in enumerate(hit_ranks)
    ]
    return TierReport(tier="test", outcomes=outcomes)


class TestHitRateAt:
    def test_counts_hits_within_k(self) -> None:
        report = _report([1, 3, None, 5])
        assert report.hit_rate_at(3) == 0.5  # ranks 1 and 3 qualify, 4 total

    def test_empty_outcomes_is_zero_not_a_crash(self) -> None:
        assert _report([]).hit_rate_at(1) == 0.0

    def test_all_hits_at_generous_k_is_one(self) -> None:
        assert _report([1, 2, 3]).hit_rate_at(10) == 1.0


class TestMeanReciprocalRank:
    def test_computes_mean_of_reciprocal_ranks(self) -> None:
        # 1/1 + 1/2 + 0 (miss) = 1.5, over 3 scenarios
        report = _report([1, 2, None])
        assert report.mean_reciprocal_rank() == pytest.approx(0.5)

    def test_empty_outcomes_is_zero(self) -> None:
        assert _report([]).mean_reciprocal_rank() == 0.0


class TestMeanLatency:
    def test_averages_across_outcomes(self) -> None:
        report = _report([1, 1], latency=0.2)
        assert report.mean_latency_seconds() == pytest.approx(0.2)
