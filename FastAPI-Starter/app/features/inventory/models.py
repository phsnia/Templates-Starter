from sqlalchemy import CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.ids import new_uuid
from app.infra.database import Base, TimestampMixin


class Inventory(TimestampMixin, Base):
    __tablename__ = "inventory"
    # No FK constraints, to mirror the existing brew_lite schema. The service checks that
    # the product and warehouse exist (via their services, never their models).
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", name="product_warehouse"),
        CheckConstraint("quantity >= 0", name="quantity_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="reserved_non_negative"),
        CheckConstraint("reserved_quantity <= quantity", name="reserved_lte_quantity"),
        Index("idx_inventory_product", "product_id"),
        Index("idx_inventory_warehouse", "warehouse_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36))
    warehouse_id: Mapped[str] = mapped_column(String(36))
    quantity: Mapped[int] = mapped_column(default=0, server_default="0")
    reserved_quantity: Mapped[int] = mapped_column(default=0, server_default="0")
