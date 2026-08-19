import json
from pathlib import Path

from evals.models import Scenario


def load_scenarios(path: Path) -> list[Scenario]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        Scenario(
            id=s["id"],
            query=s["query"],
            expected_document_id=s["expected_document_id"],
            expected_text_contains=s["expected_text_contains"],
            notes=s.get("notes", ""),
        )
        for s in data["scenarios"]
    ]
