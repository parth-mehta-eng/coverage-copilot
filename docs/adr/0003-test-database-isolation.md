# ADR 0003 — Tests get their own database, never the dev database

Status: accepted
Date: 2026-08-18

## Context

The first version of `backend/tests/conftest.py` pointed its DB fixture at
`get_settings().database_url` directly - the same connection string `make ingest` writes real
data into, both defaulting to the `coverage` database on the compose-provisioned Postgres
instance. The fixture was session-scoped and ran `Base.metadata.drop_all(engine)` at teardown.

That fixture ran concurrently with a real `python -m backend.app.ingest.load` invocation that had
just finished loading all 1,198 CMS documents (23,400 chunks, ~35 minutes of CPU-bound embedding).
When the test session ended, its teardown dropped `coverage_chunks` - the table the load job had
just populated. The load process itself exited 0; nothing about the failure was visible until a
follow-up query against the "loaded" data returned `UndefinedTable`.

## Decision

Tests connect to `{database}_test`, derived from `DATABASE_URL` at fixture setup, created on
demand if it doesn't exist. Per-test row cleanup (delete all rows after each test) stays, since
that's what actually keeps tests independent of each other; the destructive `drop_all` at session
teardown is removed entirely rather than made conditional - a test suite should never hold a code
path capable of dropping schema in a database it doesn't own.

## A second bug found while implementing the fix

The first implementation of the test-database URL used `str(url.set(database=...))`. SQLAlchemy's
`URL.__str__` masks the password as the literal string `***` by default - a display safeguard for
logging, not a serialization method. That masked string was then handed to `create_engine` as the
actual connection string, so the password field genuinely contained the three characters `***`,
and every test-DB connection failed authentication. `render_as_string(hide_password=False)` is the
correct call when the string will be used to connect, not printed.

## Consequences

Isolation now holds by construction - even if a future test reintroduces a `drop_all` or a
`DELETE` with no `WHERE` clause, it lands on `coverage_test`, not `coverage`. The dev/CI database
name and the test database name are never the same string, so no environment misconfiguration can
silently point tests at real data by omission.

Cost: `_ensure_database_exists` needs a connection to the server's `postgres` maintenance database
with `CREATE DATABASE` privileges, which the compose-provisioned superuser role already has. CI is
unaffected - `ci.yml`'s service container gets its `_test` sibling database created the same way,
with no workflow changes required.

The concrete cost of not catching this sooner: a full 23,400-chunk load (~35 minutes of CPU-bound
embedding) had to be re-run once the fix landed.
