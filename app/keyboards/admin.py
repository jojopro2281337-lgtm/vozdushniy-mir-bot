from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.catalog_data import Category, Product


class AdminCallback(CallbackData, prefix="admin"):
    action: str
    order_id: int = 0
    status: str = "-"
    category_id: str = "-"
    product_id: str = "-"


STATUS_LABELS: dict[str, str] = {
    "new": "🆕 Новый",
    "confirmed": "✅ Подтверждён",
    "assembling": "🧺 Собирается",
    "delivering": "🚚 Доставляется",
    "done": "🟢 Выполнен",
    "canceled": "❌ Отменён",
}

STATUS_BUTTONS: tuple[tuple[str, str], ...] = (
    ("✅ Подтвердить", "confirmed"),
    ("🧺 Собирается", "assembling"),
    ("🚚 Доставляется", "delivering"),
    ("🟢 Выполнен", "done"),
    ("❌ Отменить", "canceled"),
)

ORDER_FILTERS: tuple[tuple[str, str], ...] = (
    ("Все", "-"),
    ("🆕 Новые", "new"),
    ("✅ Подтверждённые", "confirmed"),
    ("🧺 Собираются", "assembling"),
    ("🚚 Доставляются", "delivering"),
    ("🟢 Выполненные", "done"),
    ("❌ Отменённые", "canceled"),
)


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📦 Новые заказы", callback_data=AdminCallback(action="new").pack())],
            [InlineKeyboardButton(text="📋 Последние заказы", callback_data=AdminCallback(action="recent").pack())],
            [InlineKeyboardButton(text="💰 Статистика", callback_data=AdminCallback(action="stats").pack())],
            [InlineKeyboardButton(text="📤 Экспорт заказов CSV", callback_data=AdminCallback(action="export").pack())],
            [InlineKeyboardButton(text="🎈 Каталог товаров", callback_data=AdminCallback(action="catalog").pack())],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data=AdminCallback(action="main").pack())],
        ]
    )


def order_status_keyboard(order_id: int) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=text,
                callback_data=AdminCallback(action="status", order_id=order_id, status=status).pack(),
            )
        ]
        for text, status in STATUS_BUTTONS
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text="Написать клиенту",
                callback_data=AdminCallback(action="order_write", order_id=order_id).pack(),
            ),
            InlineKeyboardButton(
                text="Позвонить клиенту",
                callback_data=AdminCallback(action="order_call", order_id=order_id).pack(),
            ),
        ]
    )
    rows.append([InlineKeyboardButton(text="Последние заказы", callback_data=AdminCallback(action="recent").pack())])
    rows.append([InlineKeyboardButton(text="Админ-панель", callback_data=AdminCallback(action="menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def recent_orders_keyboard(orders: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"Открыть №{order['id']}",
                callback_data=AdminCallback(action="open", order_id=int(order["id"])).pack(),
            )
        ]
        for order in orders
    ]
    rows.append([InlineKeyboardButton(text="Фильтр по статусу", callback_data=AdminCallback(action="recent_filters").pack())])
    rows.append([InlineKeyboardButton(text="Админ-панель", callback_data=AdminCallback(action="menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_filters_keyboard(active_status: str = "-") -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for text, status in ORDER_FILTERS:
        prefix = "• " if status == active_status else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{prefix}{text}",
                    callback_data=AdminCallback(action="recent_filter", status=status).pack(),
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="Админ-панель", callback_data=AdminCallback(action="menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_catalog_categories_keyboard(categories: tuple[Category, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=category.title,
                callback_data=AdminCallback(action="catalog_category", category_id=category.id).pack(),
            )
        ]
        for category in categories
    ]
    rows.append([InlineKeyboardButton(text="Добавить товар", callback_data=AdminCallback(action="product_add").pack())])
    rows.append([InlineKeyboardButton(text="Админ-панель", callback_data=AdminCallback(action="menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_add_product_categories_keyboard(categories: tuple[Category, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=category.title,
                callback_data=AdminCallback(action="product_add", category_id=category.id).pack(),
            )
        ]
        for category in categories
    ]
    rows.append([InlineKeyboardButton(text="Админ-панель", callback_data=AdminCallback(action="menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_products_keyboard(category_id: str, products: tuple[Product, ...]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{'✅' if product.is_active else '🚫'} {product.title} · {product.price_label}",
                callback_data=AdminCallback(
                    action="product_open",
                    category_id=category_id,
                    product_id=product.id,
                ).pack(),
            )
        ]
        for product in products
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text="Добавить товар в категорию",
                callback_data=AdminCallback(action="product_add", category_id=category_id).pack(),
            )
        ]
    )
    rows.append([InlineKeyboardButton(text="Назад к категориям", callback_data=AdminCallback(action="catalog").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_product_keyboard(product: Product) -> InlineKeyboardMarkup:
    toggle_text = "Скрыть товар" if product.is_active else "Показать товар"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Изменить цену",
                    callback_data=AdminCallback(action="product_price", product_id=product.id).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text=toggle_text,
                    callback_data=AdminCallback(action="product_toggle", product_id=product.id).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="Изменить фото",
                    callback_data=AdminCallback(action="product_photo", product_id=product.id).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="Назад к товарам",
                    callback_data=AdminCallback(action="catalog_category", category_id=product.category_id).pack(),
                )
            ],
        ]
    )
