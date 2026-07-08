from __future__ import annotations

import json
import logging
import re
from typing import Any

from aiogram import Bot, F, Router, html
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from app.database.connection import Database
from app.database.repositories import CatalogRepository, OrderRepository
from app.keyboards.admin import (
    AdminCallback,
    STATUS_LABELS,
    admin_add_product_categories_keyboard,
    admin_catalog_categories_keyboard,
    admin_menu_keyboard,
    admin_product_keyboard,
    admin_products_keyboard,
    order_filters_keyboard,
    order_status_keyboard,
    recent_orders_keyboard,
)
from app.keyboards.main import main_menu_keyboard
from app.services.catalog import CatalogService
from app.services.catalog_data import Product
from app.services.order_export import build_orders_csv
from app.states.admin_catalog import AdminCatalogStates
from config import Settings

router = Router(name="admin")
logger = logging.getLogger(__name__)


def _is_admin(user_id: int | None, settings: Settings) -> bool:
    return user_id is not None and user_id in settings.admin_ids


async def _deny_message(message: Message) -> None:
    await message.answer("🔒 <b>Раздел доступен только администратору.</b>")


async def _deny_callback(callback: CallbackQuery) -> None:
    await callback.answer("Раздел доступен только администратору.", show_alert=True)


def _status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def _fulfillment_label(value: str) -> str:
    return "Доставка" if value == "delivery" else "Самовывоз"


def _items_text(order: dict[str, Any]) -> str:
    try:
        items = json.loads(order.get("items_json") or "[]")
    except json.JSONDecodeError:
        items = []
    if not items:
        return "-"

    lines: list[str] = []
    for item in items:
        title = html.quote(str(item.get("title", "Товар")))
        quantity = int(item.get("quantity") or 0)
        price = item.get("price")
        total = item.get("total")
        price_label = "по запросу" if price is None else f"{price} ₽"
        total_label = "по запросу" if price is None else f"{total} ₽"
        lines.append(f"• {title}: {quantity} шт. x {price_label} = {total_label}")
    return "\n".join(lines)


def _order_full_text(order: dict[str, Any]) -> str:
    address = order.get("address") or "-"
    comment = order.get("comment") or "-"
    return "\n".join(
        [
            f"<b>Заказ №{order['id']}</b>",
            f"Статус: <b>{_status_label(order['status'])}</b>",
            "",
            f"Имя: {html.quote(order['customer_name'])}",
            f"Телефон: {html.quote(order['phone'])}",
            f"Получение: {_fulfillment_label(order['fulfillment_type'])}",
            f"Адрес: {html.quote(address)}",
            f"Дата/время: {html.quote(order['delivery_date'])} {html.quote(order['delivery_time'])}",
            f"Комментарий: {html.quote(comment)}",
            "",
            "<b>Товары</b>",
            _items_text(order),
            "",
            f"Товары: {order['subtotal']} ₽",
            f"Доставка: {order['delivery_fee']} ₽",
            f"Итого: <b>{order['total']} ₽</b>",
            f"Предоплата: <b>{order['prepayment']} ₽</b>",
            f"Создан: {html.quote(order['created_at'])}",
        ]
    )


def _recent_orders_text(orders: list[dict[str, Any]], status: str | None = None) -> str:
    if not orders:
        return "Заказов по выбранному фильтру пока нет."
    title = "Последние заказы"
    if status is not None:
        title = f"Последние заказы: {_status_label(status)}"
    lines = [f"<b>{title}</b>", ""]
    for order in orders:
        lines.append(
            f"№{order['id']} — {_status_label(order['status'])} — "
            f"{order['total']} ₽ — {html.quote(order['customer_name'])} — {html.quote(order['created_at'])}"
        )
    return "\n".join(lines)


def _client_status_message(order_id: int, status: str) -> str:
    label = _status_label(status)
    if status == "done":
        return f"Ваш заказ №{order_id} выполнен. Спасибо за заказ!"
    if status == "canceled":
        return f"Ваш заказ №{order_id} отменен. Если это ошибка, напишите менеджеру."
    return f"Ваш заказ №{order_id}: статус изменен на “{label}”."


def _catalog_service(database: Database) -> CatalogService:
    return CatalogService(CatalogRepository(database))


def _product_text(product: Product) -> str:
    return "\n".join(
        [
            f"<b>{html.quote(product.title)}</b>",
            f"ID: <code>{html.quote(product.id)}</code>",
            f"Категория: <code>{html.quote(product.category_id)}</code>",
            f"Статус: {'активен' if product.is_active else 'скрыт'}",
            f"Цена: {product.price_label}",
            f"Описание: {html.quote(product.description)}",
            f"Фото: {'есть' if product.photo else 'нет'}",
        ]
    )


def _make_product_id(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", title.lower()).strip("_")
    return f"custom_{slug or 'product'}"


async def _send_admin_menu(message: Message) -> None:
    await message.answer(
        "👑 <b>Админ-панель</b>\n\n"
        "Здесь можно смотреть заказы, менять статусы, выгружать CSV и управлять каталогом.",
        reply_markup=admin_menu_keyboard(),
    )


async def _show_new_orders(message: Message, database: Database) -> None:
    repository = OrderRepository(database)
    orders = await repository.list_by_status("new", limit=20)
    if not orders:
        await message.answer("📦 <b>Новых заказов нет.</b>\n\nПока всё спокойно.", reply_markup=admin_menu_keyboard())
        return
    await message.answer(f"📦 <b>Новые заказы: {len(orders)}</b>")
    for order in orders:
        await message.answer(_order_full_text(order), reply_markup=order_status_keyboard(int(order["id"])))


async def _show_recent_orders(message: Message, database: Database) -> None:
    repository = OrderRepository(database)
    orders = await repository.list_recent(limit=10)
    await message.answer(_recent_orders_text(orders), reply_markup=recent_orders_keyboard(orders))


async def _show_recent_orders_by_status(message: Message, database: Database, status: str) -> None:
    repository = OrderRepository(database)
    normalized_status = None if status == "-" else status
    orders = await repository.list_recent_filtered(normalized_status, limit=10)
    await message.answer(
        _recent_orders_text(orders, normalized_status),
        reply_markup=recent_orders_keyboard(orders),
    )
    await message.answer("🔎 <b>Фильтр заказов</b>", reply_markup=order_filters_keyboard(status))


async def _show_order(message: Message, database: Database, order_id: int) -> None:
    repository = OrderRepository(database)
    order = await repository.get_by_id(order_id)
    if order is None:
        await message.answer(f"Заказ №{order_id} не найден.", reply_markup=admin_menu_keyboard())
        return
    await message.answer(_order_full_text(order), reply_markup=order_status_keyboard(order_id))


async def _show_stats(message: Message, database: Database) -> None:
    repository = OrderRepository(database)
    counts = await repository.count_by_status()
    total_orders = await repository.count_total()
    popular_product = await repository.most_popular_product()
    popular_product_text = (
        f"{popular_product[0]} ({popular_product[1]} шт.)" if popular_product is not None else "-"
    )
    await message.answer(
        "\n".join(
            [
                "📊 <b>Статистика</b>",
                "",
                f"Всего заказов: {total_orders}",
                f"Новых заказов: {counts.get('new', 0)}",
                f"Выполненных заказов: {counts.get('done', 0)}",
                f"Отмененных заказов: {counts.get('canceled', 0)}",
                f"Выручка всего по неотмененным: {await repository.revenue_total()} ₽",
                f"Выручка сегодня по неотмененным: {await repository.revenue_today()} ₽",
                f"Средний чек по неотмененным: {await repository.average_check()} ₽",
                f"Самый популярный товар: {html.quote(popular_product_text)}",
                f"Заказов за сегодня: {await repository.count_today()}",
                f"Заказов за последние 7 дней: {await repository.count_last_7_days()}",
            ]
        ),
        reply_markup=admin_menu_keyboard(),
    )


async def _export_orders(message: Message, database: Database) -> None:
    repository = OrderRepository(database)
    orders = await repository.list_for_export()
    csv_bytes = build_orders_csv(orders)
    await message.answer_document(
        BufferedInputFile(csv_bytes, filename="orders.csv"),
        caption=f"Экспорт заказов: {len(orders)}",
    )


async def _show_order_write_action(message: Message, database: Database, order_id: int) -> None:
    repository = OrderRepository(database)
    order = await repository.get_by_id(order_id)
    if order is None:
        await message.answer(f"Заказ №{order_id} не найден.", reply_markup=admin_menu_keyboard())
        return

    username = order.get("username") or order.get("customer_username")
    if username:
        contact = str(username)
        if not contact.startswith("@"):
            contact = f"@{contact}"
    else:
        contact = f"Telegram ID: {order['tg_user_id']}"
    await message.answer(f"Контакт клиента для сообщения по заказу №{order_id}:\n<code>{html.quote(contact)}</code>")


async def _show_order_call_action(message: Message, database: Database, order_id: int) -> None:
    repository = OrderRepository(database)
    order = await repository.get_by_id(order_id)
    if order is None:
        await message.answer(f"Заказ №{order_id} не найден.", reply_markup=admin_menu_keyboard())
        return
    await message.answer(f"Телефон клиента по заказу №{order_id}:\n<code>{html.quote(order['phone'])}</code>")


async def _show_admin_catalog(message: Message, database: Database) -> None:
    categories = await _catalog_service(database).list_categories()
    await message.answer("<b>Каталог товаров</b>\nВыберите категорию:", reply_markup=admin_catalog_categories_keyboard(categories))


async def _show_admin_products(message: Message, database: Database, category_id: str) -> None:
    service = _catalog_service(database)
    category = await service.get_category(category_id)
    if category is None:
        await message.answer("Категория не найдена.", reply_markup=admin_menu_keyboard())
        return
    products = await service.list_products(category_id, include_inactive=True)
    await message.answer(
        f"<b>{html.quote(category.title)}</b>\nВсе товары, включая скрытые:",
        reply_markup=admin_products_keyboard(category_id, products),
    )


async def _show_admin_product(message: Message, database: Database, product_id: str) -> None:
    product = await _catalog_service(database).get_product(product_id)
    if product is None:
        await message.answer("Товар не найден.", reply_markup=admin_menu_keyboard())
        return
    await message.answer(_product_text(product), reply_markup=admin_product_keyboard(product))


@router.message(Command("admin"))
async def admin_command(message: Message, database: Database, settings: Settings) -> None:
    user_id = message.from_user.id if message.from_user else None
    if not _is_admin(user_id, settings):
        await _deny_message(message)
        return
    await _send_admin_menu(message)


@router.callback_query(AdminCallback.filter())
async def admin_callback(
    callback: CallbackQuery,
    callback_data: AdminCallback,
    database: Database,
    settings: Settings,
    bot: Bot,
    state: FSMContext,
) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    if not _is_admin(user_id, settings):
        await _deny_callback(callback)
        return
    if callback.message is None:
        await callback.answer("Не удалось открыть админ-панель", show_alert=True)
        return

    action = callback_data.action
    if action == "menu":
        await state.clear()
        await _send_admin_menu(callback.message)
    elif action == "main":
        await state.clear()
        await callback.message.answer("Главное меню", reply_markup=main_menu_keyboard())
    elif action == "new":
        await _show_new_orders(callback.message, database)
    elif action == "recent":
        await _show_recent_orders(callback.message, database)
    elif action == "recent_filters":
        await callback.message.answer("Выберите статус заказов:", reply_markup=order_filters_keyboard())
    elif action == "recent_filter":
        if callback_data.status != "-" and callback_data.status not in STATUS_LABELS:
            await callback.answer("Неизвестный статус", show_alert=True)
            return
        await _show_recent_orders_by_status(callback.message, database, callback_data.status)
    elif action == "stats":
        await _show_stats(callback.message, database)
    elif action == "export":
        await _export_orders(callback.message, database)
    elif action == "open":
        await _show_order(callback.message, database, callback_data.order_id)
    elif action == "order_write":
        await _show_order_write_action(callback.message, database, callback_data.order_id)
    elif action == "order_call":
        await _show_order_call_action(callback.message, database, callback_data.order_id)
    elif action == "status":
        await _update_order_status(callback, callback_data, database, bot)
        return
    elif action == "catalog":
        await _show_admin_catalog(callback.message, database)
    elif action == "catalog_category":
        await _show_admin_products(callback.message, database, callback_data.category_id)
    elif action == "product_open":
        await _show_admin_product(callback.message, database, callback_data.product_id)
    elif action == "product_toggle":
        product = await CatalogRepository(database).toggle_active(callback_data.product_id)
        if product is None:
            await callback.answer("Товар не найден", show_alert=True)
            return
        await callback.message.answer(_product_text(product), reply_markup=admin_product_keyboard(product))
    elif action == "product_price":
        await state.set_state(AdminCatalogStates.waiting_price)
        await state.update_data(product_id=callback_data.product_id)
        await callback.message.answer("Введите новую цену числом, например 1230:")
    elif action == "product_photo":
        await state.set_state(AdminCatalogStates.waiting_photo)
        await state.update_data(product_id=callback_data.product_id)
        await callback.message.answer("Отправьте фото товара или текст '-' чтобы убрать фото.")
    elif action == "product_add":
        if callback_data.category_id != "-":
            await state.update_data(category_id=callback_data.category_id)
            await state.set_state(AdminCatalogStates.add_title)
            await callback.message.answer("Введите название товара:")
        else:
            await state.set_state(AdminCatalogStates.add_category)
            categories = await _catalog_service(database).list_categories()
            await callback.message.answer(
                "Выберите категорию для нового товара:",
                reply_markup=admin_add_product_categories_keyboard(categories),
            )
    else:
        await callback.answer("Неизвестное действие", show_alert=True)
        return
    await callback.answer()


async def _update_order_status(callback: CallbackQuery, callback_data: AdminCallback, database: Database, bot: Bot) -> None:
    if callback.message is None:
        await callback.answer("Не удалось обновить заказ", show_alert=True)
        return
    status = callback_data.status
    if status not in STATUS_LABELS:
        await callback.answer("Неизвестный статус", show_alert=True)
        return

    repository = OrderRepository(database)
    order = await repository.get_by_id(callback_data.order_id)
    if order is None:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    if not await repository.update_status(callback_data.order_id, status):
        await callback.answer("Не удалось обновить статус", show_alert=True)
        return

    try:
        await bot.send_message(int(order["tg_user_id"]), _client_status_message(callback_data.order_id, status))
    except Exception:
        logger.exception("Failed to notify customer about order status order_id=%s", callback_data.order_id)

    refreshed = await repository.get_by_id(callback_data.order_id)
    if refreshed is not None:
        await callback.message.answer(_order_full_text(refreshed), reply_markup=order_status_keyboard(callback_data.order_id))
    await callback.answer(f"Статус изменен на {_status_label(status)}")


@router.message(AdminCatalogStates.waiting_price)
async def process_product_price(message: Message, state: FSMContext, database: Database, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("Введите цену числом.")
        return
    data = await state.get_data()
    price = int(text)
    await CatalogRepository(database).update_price(data["product_id"], price, f"{price} ₽")
    await state.clear()
    await message.answer("Цена обновлена.")
    await _show_admin_product(message, database, data["product_id"])


@router.message(AdminCatalogStates.waiting_photo)
async def process_product_photo(message: Message, state: FSMContext, database: Database, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    data = await state.get_data()
    photo_file_id = message.photo[-1].file_id if message.photo else None
    if photo_file_id is None and (message.text or "").strip() != "-":
        await message.answer("Отправьте фото или '-' чтобы убрать фото.")
        return
    await CatalogRepository(database).update_photo(data["product_id"], photo_file_id=photo_file_id)
    await state.clear()
    await message.answer("Фото обновлено.")
    await _show_admin_product(message, database, data["product_id"])


@router.message(AdminCatalogStates.add_category)
async def process_add_category(message: Message, state: FSMContext, database: Database, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    category_id = (message.text or "").strip()
    if await _catalog_service(database).get_category(category_id) is None:
        await message.answer("Категория не найдена. Отправьте корректный category_id.")
        return
    await state.update_data(category_id=category_id)
    await state.set_state(AdminCatalogStates.add_title)
    await message.answer("Введите название товара:")


@router.message(AdminCatalogStates.add_title)
async def process_add_title(message: Message, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    title = (message.text or "").strip()
    if len(title) < 2:
        await message.answer("Введите название минимум из 2 символов.")
        return
    await state.update_data(title=title)
    await state.set_state(AdminCatalogStates.add_description)
    await message.answer("Введите описание товара:")


@router.message(AdminCatalogStates.add_description)
async def process_add_description(message: Message, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    description = (message.text or "").strip()
    if len(description) < 2:
        await message.answer("Введите описание товара.")
        return
    await state.update_data(description=description)
    await state.set_state(AdminCatalogStates.add_price)
    await message.answer("Введите цену числом или '-' для цены по запросу:")


@router.message(AdminCatalogStates.add_price)
async def process_add_price(message: Message, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    text = (message.text or "").strip()
    if text == "-":
        await state.update_data(price=None, price_label="Цена зависит от размера")
    elif text.isdigit():
        price = int(text)
        await state.update_data(price=price, price_label=f"{price} ₽")
    else:
        await message.answer("Введите цену числом или '-'.")
        return
    await state.set_state(AdminCatalogStates.add_photo)
    await message.answer("Отправьте фото товара или '-' чтобы пропустить:")


@router.message(AdminCatalogStates.add_photo)
async def process_add_photo(message: Message, state: FSMContext, database: Database, settings: Settings) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, settings):
        await _deny_message(message)
        return
    if not message.photo and (message.text or "").strip() != "-":
        await message.answer("Отправьте фото или '-' чтобы пропустить.")
        return

    data = await state.get_data()
    product_id = _make_product_id(data["title"])
    repository = CatalogRepository(database)
    suffix = 1
    base_id = product_id
    while await repository.get_product(product_id) is not None:
        suffix += 1
        product_id = f"{base_id}_{suffix}"

    await repository.create_product(
        product_id=product_id,
        category_id=data["category_id"],
        title=data["title"],
        description=data["description"],
        price=data["price"],
        price_label=data["price_label"],
        photo_file_id=message.photo[-1].file_id if message.photo else None,
        is_active=True,
        sort_order=100,
    )
    await state.clear()
    await message.answer(f"Товар добавлен: {html.quote(data['title'])}")
    await _show_admin_product(message, database, product_id)
