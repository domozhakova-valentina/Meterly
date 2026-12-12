from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

IDENTIFIER_PATTERN = "^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
UNIT_PATTERN = "^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    api_key_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(f"customer_id ~ '{IDENTIFIER_PATTERN}'", name="customer_id_format"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True
    )
    customer_id: Mapped[str] = mapped_column(String(128), primary_key=True)


class Meter(Base):
    __tablename__ = "meters"
    __table_args__ = (
        CheckConstraint(f"meter_code ~ '{IDENTIFIER_PATTERN}'", name="meter_code_format"),
        CheckConstraint(f"unit ~ '{UNIT_PATTERN}'", name="unit_format"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True
    )
    meter_code: Mapped[str] = mapped_column(String(128), primary_key=True)
    unit: Mapped[str] = mapped_column(String(64))


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "customer_id"],
            ["customers.workspace_id", "customers.customer_id"],
            name="fk_usage_events_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "meter_code"],
            ["meters.workspace_id", "meters.meter_code"],
            name="fk_usage_events_meter",
            ondelete="RESTRICT",
        ),
        CheckConstraint(f"event_id ~ '{IDENTIFIER_PATTERN}'", name="event_id_format"),
        CheckConstraint("quantity BETWEEN 1 AND 1000000000", name="quantity_range"),
        Index(
            "ix_usage_events_reporting",
            "workspace_id",
            "customer_id",
            "meter_code",
            "occurred_at",
            "event_id",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(128))
    meter_code: Mapped[str] = mapped_column(String(128))
    quantity: Mapped[int] = mapped_column(BigInteger)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Quota(Base):
    __tablename__ = "quotas"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "customer_id"],
            ["customers.workspace_id", "customers.customer_id"],
            name="fk_quotas_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "meter_code"],
            ["meters.workspace_id", "meters.meter_code"],
            name="fk_quotas_meter",
            ondelete="RESTRICT",
        ),
        CheckConstraint("limit_value BETWEEN 0 AND 9007199254740991", name="limit_range"),
    )

    workspace_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    meter_code: Mapped[str] = mapped_column(String(128), primary_key=True)
    limit_value: Mapped[int] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
