from __future__ import annotations

from dataclasses import dataclass

from app.database.repositories import CartRepository
from app.services.catalog import CatalogService, Product


@dataclass(frozen=True)
class CartItem:
    product: Product
    quantity: int

    @property
    def total(self) -> int:
        if self.product.price is None:
            return 0
        return self.product.price * self.quantity


@dataclass(frozen=True)
class Cart:
    items: list[CartItem]

    @property
    def subtotal(self) -> int:
        return sum(item.total for item in self.items)

    @property
    def has_request_price_items(self) -> bool:
        return any(item.product.price is None for item in self.items)

    @property
    def is_empty(self) -> bool:
        return not self.items


class CartService:
    def __init__(self, cart_repository: CartRepository, catalog_service: CatalogService) -> None:
        self.cart_repository = cart_repository
        self.catalog_service = catalog_service

    async def add_item(self, tg_user_id: int, product_id: str) -> None:
        if await self.catalog_service.get_product(product_id) is None:
            raise ValueError(f"Unknown product id: {product_id}")
        await self.cart_repository.add_item(tg_user_id, product_id)

    async def increase(self, tg_user_id: int, product_id: str) -> None:
        await self.add_item(tg_user_id, product_id)

    async def decrease(self, tg_user_id: int, product_id: str) -> None:
        cart = await self.get_cart(tg_user_id)
        for item in cart.items:
            if item.product.id == product_id:
                await self.cart_repository.set_quantity(tg_user_id, product_id, item.quantity - 1)
                return

    async def remove_item(self, tg_user_id: int, product_id: str) -> None:
        await self.cart_repository.remove_item(tg_user_id, product_id)

    async def clear(self, tg_user_id: int) -> None:
        await self.cart_repository.clear(tg_user_id)

    async def get_cart(self, tg_user_id: int) -> Cart:
        rows = await self.cart_repository.list_items(tg_user_id)
        items: list[CartItem] = []
        for row in rows:
            product = await self.catalog_service.get_product(row.product_id)
            if product is not None:
                items.append(CartItem(product=product, quantity=row.quantity))
        return Cart(items=items)
