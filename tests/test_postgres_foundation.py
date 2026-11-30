import os
import secrets
from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, delete, func, inspect, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from meterly.api.dependencies import WorkspaceDependency
from meterly.config import Settings
from meterly.db import Database
from meterly.errors import ApiError
from meterly.main import create_app
from meterly.models import Customer, Meter, Quota, UsageEvent, Workspace
from meterly.seed import DEMO_WORKSPACES, provision_demo
from meterly.services.readiness import check_readiness

pytestmark = pytest.mark.postgres


@pytest.fixture
def pg_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    raw_url = os.environ.get("METERLY_TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip("Set METERLY_TEST_DATABASE_URL to run real PostgreSQL foundation checks")
    schema = f"meterly_test_{uuid4().hex}"
    base_url = make_url(raw_url)
    engine = create_engine(base_url, hide_parameters=True)
    with engine.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    url = base_url.update_query_dict({"options": f"-csearch_path={schema}"})
    connection_url = url.render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", connection_url)
    try:
        yield Settings(database_url=SecretStr(connection_url), _env_file=None)
    finally:
        # Only the unique schema created by this fixture is removed, never public/user tables.
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        engine.dispose()


@pytest.fixture
def migrated_database(pg_environment: Settings) -> Iterator[Database]:
    command.upgrade(Config(str(pg_environment.alembic_config)), "head")
    database = Database(pg_environment)
    try:
        yield database
    finally:
        database.close()


@pytest.fixture
def demo_keys() -> dict[str, str]:
    return {label: secrets.token_urlsafe(32) for label in DEMO_WORKSPACES}


def test_migrations_readiness_and_model_alignment(pg_environment: Settings) -> None:
    config = Config(str(pg_environment.alembic_config))
    database = Database(pg_environment)
    try:
        with pytest.raises(ApiError) as unready:
            check_readiness(database.engine, pg_environment.alembic_config)
        assert unready.value.status == 503
        command.upgrade(config, "head")
        check_readiness(database.engine, pg_environment.alembic_config)
        command.check(config)
        assert set(inspect(database.engine).get_table_names()) == {
            "alembic_version",
            "workspaces",
            "customers",
            "meters",
            "usage_events",
            "quotas",
        }
        with database.engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = 'incompatible'"))
        with pytest.raises(ApiError):
            check_readiness(database.engine, pg_environment.alembic_config)
        with database.engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = '0001'"))
        command.downgrade(config, "base")
        assert inspect(database.engine).get_table_names() == ["alembic_version"]
        command.upgrade(config, "head")
        check_readiness(database.engine, pg_environment.alembic_config)
    finally:
        database.close()


def test_seed_is_repeatable_and_authentication_scopes_overlapping_ids(
    migrated_database: Database,
    pg_environment: Settings,
    demo_keys: dict[str, str],
) -> None:
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
        assert session.scalar(select(func.count()).select_from(Workspace)) == 2
        assert session.scalar(select(func.count()).select_from(Customer)) == 4
        assert session.scalar(select(func.count()).select_from(Meter)) == 4
        for workspace in session.scalars(select(Workspace)):
            assert workspace.api_key_hash not in demo_keys.values()
            assert len(workspace.api_key_hash) == 64
    application = create_app(pg_environment)

    @application.get("/_test/auth", include_in_schema=False)
    def protected(workspace: WorkspaceDependency) -> dict[str, UUID]:
        return {"workspace_id": workspace.id}

    with TestClient(application) as client:
        assert client.get("/ready").status_code == 200
        for label, api_key in demo_keys.items():
            response = client.get(
                "/_test/auth",
                headers={
                    "X-API-Key": api_key,
                    "X-Workspace-ID": str(uuid4()),
                },
            )
            assert response.status_code == 200
            assert response.json() == {"workspace_id": str(DEMO_WORKSPACES[label])}
        for headers in ({}, {"X-API-Key": "invalid"}):
            assert client.get("/_test/auth", headers=headers).status_code == 401
        duplicates = [("X-API-Key", value) for value in demo_keys.values()]
        assert client.get("/_test/auth", headers=duplicates).status_code == 401
    with pytest.raises(ValueError), migrated_database.sessions.begin() as session:
        provision_demo(session, {label: secrets.token_urlsafe(32) for label in DEMO_WORKSPACES})


def test_ledger_constraints_tenant_relationships_and_immutability(
    migrated_database: Database,
    demo_keys: dict[str, str],
) -> None:
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
    workspace_a = DEMO_WORKSPACES["workspace_a"]
    workspace_b = DEMO_WORKSPACES["workspace_b"]
    event = {
        "workspace_id": workspace_a,
        "event_id": "e1",
        "customer_id": "c1",
        "meter_code": "requests",
        "quantity": 5,
        "occurred_at": datetime.now(UTC),
    }
    with migrated_database.sessions.begin() as session:
        session.execute(insert(UsageEvent).values(**event))
        session.execute(insert(UsageEvent).values(**{**event, "workspace_id": workspace_b}))
        row = session.get(UsageEvent, (workspace_a, "e1"))
        assert row is not None and row.accepted_at.tzinfo is not None
        invalid_events = [
            event,
            {**event, "event_id": "e2", "customer_id": "b_only"},
            {**event, "event_id": "e3", "meter_code": "b_jobs"},
            {**event, "event_id": "e4", "quantity": 0},
            {**event, "event_id": "e5", "quantity": 1_000_000_001},
        ]
        for invalid in invalid_events:
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(insert(UsageEvent).values(**invalid))
        for mutation in (
            update(UsageEvent).values(quantity=10),
            delete(UsageEvent),
            delete(Customer).where(Customer.workspace_id == workspace_a),
        ):
            with pytest.raises(IntegrityError), session.begin_nested():
                session.execute(mutation)
        assert session.scalar(select(func.sum(UsageEvent.quantity))) == 10
        assert session.scalar(text("SHOW transaction_isolation")) == "read committed"


@pytest.mark.parametrize("limit_value", [-1, 9_007_199_254_740_992])
def test_quota_bounds_are_enforced_by_postgresql(
    migrated_database: Database,
    demo_keys: dict[str, str],
    limit_value: int,
) -> None:
    with migrated_database.sessions.begin() as session:
        provision_demo(session, demo_keys)
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(
                insert(Quota).values(
                    workspace_id=DEMO_WORKSPACES["workspace_a"],
                    customer_id="c1",
                    meter_code="requests",
                    limit_value=limit_value,
                )
            )
        session.execute(
            insert(Quota).values(
                workspace_id=DEMO_WORKSPACES["workspace_a"],
                customer_id="c1",
                meter_code="requests",
                limit_value=0,
            )
        )
