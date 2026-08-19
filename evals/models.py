from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Scenario:
    id: str
    query: str
    expected_document_id: str
    expected_text_contains: str
    notes: str


@dataclass(frozen=True, slots=True)
class ScenarioOutcome:
    scenario_id: str
    hit_rank: int | None  # 1-indexed position of the first correct citation, None if absent
    latency_seconds: float


@dataclass(frozen=True, slots=True)
class TierReport:
    tier: str
    outcomes: list[ScenarioOutcome]

    def hit_rate_at(self, k: int) -> float:
        if not self.outcomes:
            return 0.0
        hits = sum(1 for o in self.outcomes if o.hit_rank is not None and o.hit_rank <= k)
        return hits / len(self.outcomes)

    def mean_reciprocal_rank(self) -> float:
        if not self.outcomes:
            return 0.0
        return sum(1.0 / o.hit_rank if o.hit_rank else 0.0 for o in self.outcomes) / len(
            self.outcomes
        )

    def mean_latency_seconds(self) -> float:
        if not self.outcomes:
            return 0.0
        return sum(o.latency_seconds for o in self.outcomes) / len(self.outcomes)
