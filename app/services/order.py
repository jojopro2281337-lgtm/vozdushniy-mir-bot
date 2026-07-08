from __future__ import annotations

from typing import Any

from app.database.repositories import OrderData, OrderRepository
from app.services.cart import Cart


DELIVERY_FEE = 350
PICKUP_PREPAYMENT = 500
DELIVERY_PREPAYMENT = 850


def calculate_delivery_fee(fulfillment_type: str) -> int:
    return DELIVERY_FEE if fulfillment_type == "delivery" else 0


def calculate_prepayment(fulfillment_type: str) -> int:
    return DELIVERY_PREPAYMENT if fulfillment_type == "delivery" else PICKUP_PREPAYMENT


def calculate_total(cart: Cart, fulfillment_type: str) -> int:
    return cart.subtotal + calculate_delivery_fee(fulfillment_type)


def cart_to_order_items(cart: Cart) -> list[dict[str, Any]]:
    return [
        {
            "product_id": item.product.id,
            "title": item.product.title,
            "price": item.product.price,
            "quantity": item.quantity,
            "total": item.total,
        }
        for item in cart.items
    ]


class OrderService:
    def __init__(self, order_repository: OrderRepository) -> None:
        self.order_repository = order_repository

    async def create_order(
        self,
        tg_user_id: int,
        cart: Cart,
        form_data: dict[str, Any],
    ) -> int:
        fulfillment_type = form_data["fulfillment_type"]
        order = OrderData(
            tg_user_id=tg_user_id,
            customer_name=form_data["customer_name"],
            phone=form_data["phone"],
            fulfillment_type=fulfillment_type,
            address=form_data.get("address"),
            delivery_date=form_data["delivery_date"],
            delivery_time=form_data["delivery_time"],
            comment=form_data.get("comment"),
            items=cart_to_order_items(cart),
            subtotal=cart.subtotal,
            delivery_fee=calculate_delivery_fee(fulfillment_type),
            total=calculate_total(cart, fulfillment_type),
            prepayment=calculate_prepayment(fulfillment_type),
        )
        return await self.order_repository.create(order)
