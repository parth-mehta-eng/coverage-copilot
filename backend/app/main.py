from fastapi import FastAPI

from backend.app.core.config import get_settings

app = FastAPI(
    title="coverage-copilot",
    description=(
        "Decision support over public Medicare coverage determinations. Not medical advice."
    ),
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    get_settings()
    return {"status": "ok"}
