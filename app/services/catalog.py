from __future__ import annotations

from app.database.repositories import CatalogRepository
from app.services.catalog_data import CATEGORIES, Category, Product


class CatalogService:
    def __init__(self, catalog_repository: CatalogRepository) -> None:
        self.catalog_repository = catalog_repository

    async def list_categories(self) -> tuple[Category, ...]:
        return await self.catalog_repository.list_categories()

    async def get_category(self, category_id: str) -> Category | None:
        categories = await self.catalog_repository.list_categories()
        return next((category for category in categories if category.id == category_id), None)

    async def list_products(
        self,
        category_id: str | None = None,
        include_inactive: bool = False,
    ) -> tuple[Product, ...]:
        return await self.catalog_repository.list_products(category_id, include_inactive)

    async def get_product(self, product_id: str) -> Product | None:
        return await self.catalog_repository.get_product(product_id)


__all__ = ["CATEGORIES", "Category", "Product", "CatalogService"]
