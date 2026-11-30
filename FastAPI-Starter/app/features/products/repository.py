from app.common.repository import BaseRepository

from .models import Product


class ProductRepository(BaseRepository[Product]):
    model = Product
