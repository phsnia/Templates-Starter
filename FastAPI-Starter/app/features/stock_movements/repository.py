from app.common.repository import BaseRepository

from .models import StockMovement


class StockMovementRepository(BaseRepository[StockMovement]):
    model = StockMovement
