import argparse
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from meterly.config import Settings
from meterly.db import Database
from meterly.demo_keys import DEFAULT_KEYS_FILE, WORKSPACE_LABELS, load_keys
from meterly.errors import ApiError
from meterly.models import Customer, Meter, Workspace
from meterly.security import digest_api_key
from meterly.services.readiness import check_readiness

DEMO_WORKSPACES: dict[str, UUID] = {
    label: uuid5(NAMESPACE_URL, f"https://meterly.local/demo/{label}") for label in WORKSPACE_LABELS
}


def provision_demo(session: Session, keys: dict[str, str]) -> None:
    """Caller owns the transaction. Repeated runs preserve keys and all domain data."""
    for label, workspace_id in DEMO_WORKSPACES.items():
        key_hash = digest_api_key(keys[label])
        session.execute(
            insert(Workspace)
            .values(
                id=workspace_id,
                name=f"Meterly demo {label}",
                api_key_hash=key_hash,
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
        workspace = session.get(Workspace, workspace_id)
        if workspace is None or workspace.api_key_hash != key_hash:
            raise ValueError("Demo workspace credentials differ; refusing implicit key rotation")
        own_customer = "a_only" if label == "workspace_a" else "b_only"
        own_meter = "a_jobs" if label == "workspace_a" else "b_jobs"
        for customer_id in ("c1", own_customer):
            session.execute(
                insert(Customer)
                .values(
                    workspace_id=workspace_id,
                    customer_id=customer_id,
                )
                .on_conflict_do_nothing(index_elements=["workspace_id", "customer_id"])
            )
        for meter_code, unit in (("requests", "request"), (own_meter, "job")):
            session.execute(
                insert(Meter)
                .values(
                    workspace_id=workspace_id,
                    meter_code=meter_code,
                    unit=unit,
                )
                .on_conflict_do_nothing(index_elements=["workspace_id", "meter_code"])
            )
            meter = session.get(Meter, (workspace_id, meter_code))
            if meter is None or meter.unit != unit:
                raise ValueError("Existing demo meter has a different unit")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision two isolated demo workspaces")
    parser.add_argument("--keys-file", type=Path, default=DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    database: Database | None = None
    try:
        keys = load_keys(args.keys_file)
        settings = Settings()
        database = Database(settings)
        check_readiness(database.engine, settings.alembic_config)
        with database.sessions.begin() as session:
            provision_demo(session, keys)
    except (OSError, ValueError, SQLAlchemyError, ApiError):
        parser.exit(1, "Provisioning failed; check credentials, database and applied migrations.\n")
    finally:
        if database is not None:
            database.close()
    print("Provisioned two demo workspaces with c1/requests; existing data and keys preserved.")


if __name__ == "__main__":
    main()
