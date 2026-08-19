from pathlib import Path

from evals.dataset import load_scenarios

DATASET_PATH = Path("evals/datasets/retrieval_v1.json")


class TestLoadScenarios:
    def test_loads_the_committed_dataset(self) -> None:
        scenarios = load_scenarios(DATASET_PATH)
        assert len(scenarios) > 0

    def test_every_scenario_has_required_fields(self) -> None:
        for scenario in load_scenarios(DATASET_PATH):
            assert scenario.id
            assert scenario.query
            assert scenario.expected_document_id
            assert scenario.expected_text_contains

    def test_scenario_ids_are_unique(self) -> None:
        scenarios = load_scenarios(DATASET_PATH)
        ids = [s.id for s in scenarios]
        assert len(ids) == len(set(ids))
