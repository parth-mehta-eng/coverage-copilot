.PHONY: help install data ingest run test lint typecheck eval clean

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Create the venv and install dev dependencies
	python -m venv .venv
	.venv/bin/pip install -e ".[dev]"

data:  ## Download CMS coverage exports into data/raw/ (public domain, ~70MB)
	python -m backend.app.ingest.download

ingest:  ## Parse exports and load chunks + embeddings into Postgres
	python -m backend.app.ingest.load

run:  ## Start the API on :8000
	uvicorn backend.app.main:app --reload

test:  ## Run the test suite with coverage
	pytest

lint:  ## Lint and format-check
	ruff check .
	ruff format --check .

typecheck:  ## Strict type check
	mypy

eval:  ## Run the eval suite and regenerate the README ablation table
	python -m evals.run --all
	python -m evals.report --write-readme

clean:
	rm -rf .pytest_cache .ruff_cache .coverage htmlcov dist *.egg-info
