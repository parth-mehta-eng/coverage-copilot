from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://coverage:coverage@localhost:5433/coverage"
    anthropic_api_key: str = ""

    # Retrieval is deliberately over-fetched and then reranked down to top_k. ADR 0001 makes
    # chunks variable-length, so short criteria blocks rank poorly on raw vector similarity
    # and need a second pass to surface.
    candidate_pool: int = 50
    top_k: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()
