from sqlalchemy import CheckConstraint, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.ids import new_uuid
from app.infra.database import Base, CreatedAtMixin


class StockMovement(CreatedAtMixin, Base):
    __tablename__ = "stock_movement"
    __table_args__ = (
        CheckConstraint(
            "type IN ('IN', 'OUT', 'ADJUSTMENT', 'TRANSFER_IN', 'TRANSFER_OUT')",
            name="type_valid",
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index("idx_stock_movement_product", "product_id"),
        Index("idx_stock_movement_warehouse", "warehouse_id"),
        Index("idx_stock_movement_created", "created_at"),
        Index("idx_stock_movement_reference", "reference_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36))
    warehouse_id: Mapped[str] = mapped_column(String(36))
    type: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[int]
    reference_id: Mapped[str | None] = mapped_column(String(36))
    note: Mapped[str | None] = mapped_column(Text)
