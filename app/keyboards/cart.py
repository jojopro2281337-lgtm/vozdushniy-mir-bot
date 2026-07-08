from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.cart import Cart


class CartCallback(CallbackData, prefix="cart"):
    action: str
    product_id: str = "-"


def cart_keyboard(cart: Cart) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in cart.items:
        rows.append(
            [
                InlineKeyboardButton(
                    text="-",
                    callback_data=CartCallback(action="decrease", product_id=item.product.id).pack(),
                ),
                InlineKeyboardButton(
                    text=f"{item.quantity} шт.",
                    callback_data=CartCallback(action="noop", product_id=item.product.id).pack(),
                ),
                InlineKeyboardButton(
                    text="+",
                    callback_data=CartCallback(action="increase", product_id=item.product.id).pack(),
                ),
                InlineKeyboardButton(
                    text="Удалить",
                    callback_data=CartCallback(action="remove", product_id=item.product.id).pack(),
                ),
            ]
        )

    if not cart.is_empty:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Очистить корзину",
                    callback_data=CartCallback(action="clear").pack(),
                )
            ]
        )
        rows.append([InlineKeyboardButton(text="Оформить заказ", callback_data="order:start")])

    rows.append([InlineKeyboardButton(text="Продолжить покупки", callback_data=CartCallback(action="catalog").pack())])
    rows.append([InlineKeyboardButton(text="В главное меню", callback_data=CartCallback(action="main").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)
