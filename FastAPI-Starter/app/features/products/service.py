from app.common.exceptions import NotFoundError

from .models import Product
from .repository import ProductRepository
from .schemas import ProductCreate, ProductRead


class ProductService:
    def __init__(self, repo: ProductRepository) -> None:
        self._repo = repo

    async def create(self, data: ProductCreate) -> ProductRead:
        product = await self._repo.add(Product(**data.model_dump()))
        return ProductRead.model_validate(product)

    async def get_by_id(self, product_id: str) -> ProductRead:
        product = await self._repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError(f"Product {product_id} not found")
        return ProductRead.model_validate(product)

    async def list(self, skip: int, limit: int) -> list[ProductRead]:
        return [ProductRead.model_validate(p) for p in await self._repo.list(skip, limit)]
