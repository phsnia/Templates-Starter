from decimal import Decimal

from sqlalchemy import Boolean, Numeric, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.common.ids import new_uuid
from app.infra.database import Base, TimestampMixin


class Product(TimestampMixin, Base):
    __tablename__ = "product"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    sku: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    is_active: Mapped[bool | None] = mapped_column(Boolean, default=True, server_default=true())
