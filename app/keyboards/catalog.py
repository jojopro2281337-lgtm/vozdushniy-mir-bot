from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.catalog import Category, Product


class CatalogCallback(CallbackData, prefix="catalog"):
    action: str
    item_id: str = "-"


def categories_keyboard(categories: tuple[Category, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=category.title,
                callback_data=CatalogCallback(action="category", item_id=category.id).pack(),
            )
        ]
        for category in categories
    ]
    rows.append([InlineKeyboardButton(text="Корзина", callback_data="cart:show")])
    rows.append([InlineKeyboardButton(text="В главное меню", callback_data=CatalogCallback(action="main").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def products_keyboard(category: Category, products: tuple[Product, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{product.title} · {product.price_label}",
                callback_data=CatalogCallback(action="product", item_id=product.id).pack(),
            )
        ]
        for product in products
    ]
    rows.append([InlineKeyboardButton(text="Назад", callback_data=CatalogCallback(action="categories").pack())])
    rows.append([InlineKeyboardButton(text="Корзина", callback_data="cart:show")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_keyboard(product: Product) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Добавить в корзину",
                    callback_data=CatalogCallback(action="add", item_id=product.id).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="Назад",
                    callback_data=CatalogCallback(action="category", item_id=product.category_id).pack(),
                ),
                InlineKeyboardButton(text="Корзина", callback_data="cart:show"),
            ],
            [InlineKeyboardButton(text="В главное меню", callback_data=CatalogCallback(action="main").pack())],
        ]
    )


def product_added_keyboard(category_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Корзина", callback_data="cart:show")],
            [
                InlineKeyboardButton(
                    text="Продолжить покупки",
                    callback_data=CatalogCallback(action="category", item_id=category_id).pack(),
                )
            ],
            [InlineKeyboardButton(text="В главное меню", callback_data=CatalogCallback(action="main").pack())],
        ]
    )
