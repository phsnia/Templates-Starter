from app.common.repository import BaseRepository

from .models import Warehouse


class WarehouseRepository(BaseRepository[Warehouse]):
    model = Warehouse
