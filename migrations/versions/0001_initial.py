"""Create the workspace-scoped metering ledger.

Revision ID: 0001
Revises: none
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("api_key_hash", sa.CHAR(64), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workspaces"),
        sa.UniqueConstraint("api_key_hash", name="uq_workspaces_api_key_hash"),
    )
    op.create_table(
        "customers",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.String(128), nullable=False),
        sa.PrimaryKeyConstraint("workspace_id", "customer_id", name="pk_customers"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            ondelete="RESTRICT",
            name="fk_customers_workspace_id_workspaces",
        ),
        sa.CheckConstraint(
            "customer_id ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$'",
            name="ck_customers_customer_id_format",
        ),
    )
    op.create_table(
        "meters",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("meter_code", sa.String(128), nullable=False),
        sa.Column("unit", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("workspace_id", "meter_code", name="pk_meters"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            ondelete="RESTRICT",
            name="fk_meters_workspace_id_workspaces",
        ),
        sa.CheckConstraint(
            "meter_code ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$'", name="ck_meters_meter_code_format"
        ),
        sa.CheckConstraint(
            "unit ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'", name="ck_meters_unit_format"
        ),
    )
    op.create_table(
        "usage_events",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.String(128), nullable=False),
        sa.Column("customer_id", sa.String(128), nullable=False),
        sa.Column("meter_code", sa.String(128), nullable=False),
        sa.Column("quantity", sa.BigInteger(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "accepted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("workspace_id", "event_id", name="pk_usage_events"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "customer_id"],
            ["customers.workspace_id", "customers.customer_id"],
            ondelete="RESTRICT",
            name="fk_usage_events_customer",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "meter_code"],
            ["meters.workspace_id", "meters.meter_code"],
            ondelete="RESTRICT",
            name="fk_usage_events_meter",
        ),
        sa.CheckConstraint(
            "event_id ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$'",
            name="ck_usage_events_event_id_format",
        ),
        sa.CheckConstraint(
            "quantity BETWEEN 1 AND 1000000000", name="ck_usage_events_quantity_range"
        ),
    )
    op.create_index(
        "ix_usage_events_reporting",
        "usage_events",
        ["workspace_id", "customer_id", "meter_code", "occurred_at", "event_id"],
    )
    op.create_table(
        "quotas",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.String(128), nullable=False),
        sa.Column("meter_code", sa.String(128), nullable=False),
        sa.Column("limit_value", sa.BigInteger(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("workspace_id", "customer_id", "meter_code", name="pk_quotas"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "customer_id"],
            ["customers.workspace_id", "customers.customer_id"],
            ondelete="RESTRICT",
            name="fk_quotas_customer",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "meter_code"],
            ["meters.workspace_id", "meters.meter_code"],
            ondelete="RESTRICT",
            name="fk_quotas_meter",
        ),
        sa.CheckConstraint(
            "limit_value BETWEEN 0 AND 9007199254740991", name="ck_quotas_limit_range"
        ),
    )
    # The ledger has no update/delete use case, including through provisioning.
    op.execute("""
        CREATE FUNCTION reject_usage_event_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Accepted usage events are immutable' USING ERRCODE = '23000';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER usage_events_immutable BEFORE UPDATE OR DELETE ON usage_events
        FOR EACH ROW EXECUTE FUNCTION reject_usage_event_mutation()
    """)


def downgrade() -> None:
    op.drop_table("quotas")
    op.drop_table("usage_events")
    op.execute("DROP FUNCTION reject_usage_event_mutation()")
    op.drop_table("meters")
    op.drop_table("customers")
    op.drop_table("workspaces")
