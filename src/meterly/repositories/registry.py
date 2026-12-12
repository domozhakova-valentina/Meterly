from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from meterly.models import Customer, Meter


def find_customer(session: Session, workspace_id: UUID, customer_id: str) -> Customer | None:
    return session.get(Customer, (workspace_id, customer_id))


def find_meter(session: Session, workspace_id: UUID, meter_code: str) -> Meter | None:
    return session.get(Meter, (workspace_id, meter_code))


def insert_customer(session: Session, workspace_id: UUID, customer_id: str) -> bool:
    created_id = session.scalar(
        insert(Customer)
        .values(workspace_id=workspace_id, customer_id=customer_id)
        .on_conflict_do_nothing(index_elements=[Customer.workspace_id, Customer.customer_id])
        .returning(Customer.customer_id)
    )
    return created_id is not None


def insert_meter(session: Session, workspace_id: UUID, meter_code: str, unit: str) -> bool:
    created_code = session.scalar(
        insert(Meter)
        .values(workspace_id=workspace_id, meter_code=meter_code, unit=unit)
        .on_conflict_do_nothing(index_elements=[Meter.workspace_id, Meter.meter_code])
        .returning(Meter.meter_code)
    )
    return created_code is not None
