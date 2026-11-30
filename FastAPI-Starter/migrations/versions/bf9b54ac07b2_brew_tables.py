"""brew tables

Creates product / warehouse / inventory / stock_movement.

On a database that already has them (brew_lite was loaded from data/brew-lite.sql) each table
is skipped, so this revision only advances alembic_version there.

Revision ID: bf9b54ac07b2
Revises: 2243efc35215
Create Date: 2026-11-30 23:22:31.899635

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "bf9b54ac07b2"
down_revision: str | None = "2243efc35215"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.text("(CURRENT_TIMESTAMP)")


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if "product" not in existing:
        op.create_table(
            "product",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("sku", sa.String(length=100), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("price", sa.Numeric(12, 2), server_default="0", nullable=False),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_product")),
            sa.UniqueConstraint("sku", name=op.f("uq_product_sku")),
        )

    if "warehouse" not in existing:
        op.create_table(
            "warehouse",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("code", sa.String(length=100), nullable=False),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_warehouse")),
            sa.UniqueConstraint("code", name=op.f("uq_warehouse_code")),
        )

    if "inventory" not in existing:
        op.create_table(
            "inventory",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("product_id", sa.String(length=36), nullable=False),
            sa.Column("warehouse_id", sa.String(length=36), nullable=False),
            sa.Column("quantity", sa.Integer(), server_default="0", nullable=False),
            sa.Column("reserved_quantity", sa.Integer(), server_default="0", nullable=False),
            sa.Column("created_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.CheckConstraint("quantity >= 0", name=op.f("ck_inventory_quantity_non_negative")),
            sa.CheckConstraint(
                "reserved_quantity >= 0", name=op.f("ck_inventory_reserved_non_negative")
            ),
            sa.CheckConstraint(
                "reserved_quantity <= quantity", name=op.f("ck_inventory_reserved_lte_quantity")
            ),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory")),
            sa.UniqueConstraint("product_id", "warehouse_id", name="product_warehouse"),
        )
        op.create_index("idx_inventory_product", "inventory", ["product_id"])
        op.create_index("idx_inventory_warehouse", "inventory", ["warehouse_id"])

    if "stock_movement" not in existing:
        op.create_table(
            "stock_movement",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("product_id", sa.String(length=36), nullable=False),
            sa.Column("warehouse_id", sa.String(length=36), nullable=False),
            sa.Column("type", sa.String(length=30), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("reference_id", sa.String(length=36), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=TS, nullable=True),
            sa.CheckConstraint(
                "type IN ('IN', 'OUT', 'ADJUSTMENT', 'TRANSFER_IN', 'TRANSFER_OUT')",
                name=op.f("ck_stock_movement_type_valid"),
            ),
            sa.CheckConstraint("quantity > 0", name=op.f("ck_stock_movement_quantity_positive")),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_movement")),
        )
        op.create_index("idx_stock_movement_product", "stock_movement", ["product_id"])
        op.create_index("idx_stock_movement_warehouse", "stock_movement", ["warehouse_id"])
        op.create_index("idx_stock_movement_created", "stock_movement", ["created_at"])
        op.create_index("idx_stock_movement_reference", "stock_movement", ["reference_id"])


def downgrade() -> None:
    # shortcut: intentionally a no-op. These tables may predate Alembic (brew_lite) and hold
    # real data; dropping them on downgrade would destroy it. Drop by hand if you need to.
    pass
