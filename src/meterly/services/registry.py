from uuid import UUID

from sqlalchemy.orm import Session

from meterly.errors import ApiError
from meterly.repositories import registry as repository
from meterly.schemas import Customer, Meter


def create_customer(session: Session, workspace_id: UUID, customer: Customer) -> Customer:
    if not repository.insert_customer(session, workspace_id, customer.customer_id):
        raise ApiError(409, "duplicate_customer", "Customer ID already exists.")
    session.commit()
    return customer


def get_customer(session: Session, workspace_id: UUID, customer_id: str) -> Customer:
    customer = repository.find_customer(session, workspace_id, customer_id)
    if customer is None:
        raise ApiError(404, "not_found", "Customer not found in this workspace.")
    return Customer(customer_id=customer.customer_id)


def create_meter(session: Session, workspace_id: UUID, meter: Meter) -> Meter:
    if not repository.insert_meter(session, workspace_id, meter.meter_code, meter.unit):
        raise ApiError(409, "duplicate_meter", "Meter code already exists.")
    session.commit()
    return meter


def get_meter(session: Session, workspace_id: UUID, meter_code: str) -> Meter:
    meter = repository.find_meter(session, workspace_id, meter_code)
    if meter is None:
        raise ApiError(404, "not_found", "Meter not found in this workspace.")
    return Meter(meter_code=meter.meter_code, unit=meter.unit)
