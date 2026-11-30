from app.common.repository import BaseRepository

from .models import Inventory


class InventoryRepository(BaseRepository[Inventory]):
    model = Inventory
