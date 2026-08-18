import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings
from backend.app.core.db import Base


def _test_database_url() -> str:
    """Tests get their own database, never the one `make ingest` writes real data into.

    Sharing a database with dev/CI data is how a test's cleanup step (or a future one) ends up
    deleting real ingested rows - see the 2026-08-18 incident where a session-scoped drop_all
    against the shared dev DB wiped a completed 23,400-chunk load. Isolation by database name,
    not by discipline about what cleanup code does, is what actually prevents a repeat.
    """
    url = make_url(get_settings().database_url)
    # str(url) masks the password as a literal "***" - that masked string would then be sent
    # as the actual password, which is exactly what happened here the first time.
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


def _ensure_database_exists(url: str) -> None:
    target = make_url(url)
    admin_engine = create_engine(target.set(database="postgres"))
    with admin_engine.connect() as conn:
        conn = conn.execution_options(isolation_level="AUTOCOMMIT")
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session")
def _db_engine():
    """Skip DB-backed tests cleanly when Postgres isn't reachable.

    Local runs without `docker compose up` still exercise the rest of the suite; CI always has
    the pgvector service container from ci.yml, so the full path runs there unconditionally.
    """
    test_url = _test_database_url()
    try:
        _ensure_database_exists(test_url)
        engine = create_engine(test_url)
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
    except Exception as exc:
        pytest.skip(f"Postgres not reachable at {test_url}: {exc}")
    Base.metadata.create_all(engine)
    yield engine


@pytest.fixture
def db_session(_db_engine) -> Session:
    session_factory = sessionmaker(bind=_db_engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
        session.close()
