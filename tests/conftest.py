"""Shared pytest fixtures.

Integration tests run against real PostgreSQL. Set ``TEST_DATABASE_URL`` to an
existing server; otherwise a bundled PostgreSQL server (pgserver) is started for
the test session. A unique database is created and migrated with Alembic.
"""

from __future__ import annotations

import os
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path

import pgserver
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[1]


def _as_sqlalchemy_url(raw: str) -> URL:
    if raw.startswith("postgresql://"):
        raw = "postgresql+psycopg://" + raw.removeprefix("postgresql://")
    return make_url(raw)


def _admin_engine(url: URL) -> Engine:
    return create_engine(url.set(database="postgres"))


@pytest.fixture(scope="session")
def test_database_url() -> Iterator[URL]:
    server: pgserver.PostgresServer | None = None
    data_dir: str | None = None
    base_raw = os.environ.get("TEST_DATABASE_URL")
    if base_raw is None:
        data_dir = tempfile.mkdtemp(prefix="specductor-pg-")
        server = pgserver.get_server(data_dir)
        base_raw = server.get_uri()

    base_url = _as_sqlalchemy_url(base_raw)
    database_name = f"specductor_test_{uuid.uuid4().hex[:10]}"
    admin = _admin_engine(base_url)
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    admin.dispose()

    database_url = base_url.set(database=database_name)
    config = Config(str(ROOT / "alembic.ini"))
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url.render_as_string(hide_password=False)
    try:
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous

    try:
        yield database_url
    finally:
        admin = _admin_engine(database_url)
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'))
        admin.dispose()
        if server is not None:
            server.cleanup()


@pytest.fixture()
def engine(test_database_url: URL) -> Iterator[Engine]:
    engine = create_engine(test_database_url, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE inbox_messages, outbox_messages, approval_requests, "
                "execution_events, execution_sessions, execution_requests, "
                "execution_capability_policy, execution_actor_permissions, "
                "configuration_profiles, audit_records, "
                "project_repository_associations, project_profile_selections, "
                "project_slugs, repositories, projects RESTART IDENTITY CASCADE"
            )
        )
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def session(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
