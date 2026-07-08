from __future__ import annotations

import logging

from aiogram import F, Router, html
from aiogram.types import CallbackQuery, Message

from app.database.connection import Database
from app.database.repositories import CartRepository, CatalogRepository
from app.keyboards.catalog import (
    CatalogCallback,
    categories_keyboard,
    product_added_keyboard,
    product_keyboard,
    products_keyboard,
)
from app.keyboards.main import CATALOG, main_menu_keyboard
from app.services.cart import CartService
from app.services.catalog import CatalogService, Product

router = Router(name="catalog")
logger = logging.getLogger(__name__)


def _catalog_service(database: Database) -> CatalogService:
    return CatalogService(CatalogRepository(database))


def _categories_text() -> str:
    return (
        "🎁 <b>Каталог шаров</b>\n\n"
        "Выберите категорию, а мы покажем подходящие варианты 👇"
    )


def _category_text(category_title: str, category_description: str) -> str:
    return (
        f"🎈 <b>{html.quote(category_title)}</b>\n"
        f"{html.quote(category_description)}\n\n"
        "Выберите понравившийся вариант 👇"
    )


def _product_text(product: Product) -> str:
    return (
        f"<b>{html.quote(product.title)}</b>\n"
        f"{html.quote(product.description)}\n\n"
        f"<b>Цена:</b> {product.price_label}"
    )


async def _send_categories(message: Message, database: Database) -> None:
    catalog_service = _catalog_service(database)
    await message.answer(
        _categories_text(),
        reply_markup=categories_keyboard(await catalog_service.list_categories()),
    )


async def _send_category(message: Message, database: Database, category_id: str) -> None:
    catalog_service = _catalog_service(database)
    category = await catalog_service.get_category(category_id)
    if category is None:
        await message.answer("Эта категория не найдена. Вернитесь в каталог и выберите другой раздел.")
        return

    products = await catalog_service.list_products(category.id)
    if not products:
        await message.answer(
            f"<b>{html.quote(category.title)}</b>\n"
            "Здесь пока нет активных товаров.\n\n"
            "Можно выбрать другую категорию или написать менеджеру — соберём индивидуальный набор 🎈",
            reply_markup=products_keyboard(category, products),
        )
        return

    await message.answer(
        _category_text(category.title, category.description),
        reply_markup=products_keyboard(category, products),
    )


async def _send_product_card(message: Message, product: Product) -> None:
    text = _product_text(product)
    if product.photo is not None:
        await message.answer_photo(photo=product.photo, caption=text, reply_markup=product_keyboard(product))
        return
    await message.answer(text, reply_markup=product_keyboard(product))


@router.message(F.text == CATALOG)
async def show_catalog(message: Message, database: Database) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Handler catalog triggered user_id=%s", user_id)
    if user_id is None:
        await message.answer("Не удалось определить пользователя. Попробуйте еще раз.")
        return
    await _send_categories(message, database)


@router.callback_query(CatalogCallback.filter(F.action == "categories"))
async def show_categories_callback(callback: CallbackQuery, database: Database) -> None:
    if callback.message is None:
        await callback.answer("Не удалось открыть каталог", show_alert=True)
        return
    await _send_categories(callback.message, database)
    await callback.answer()


@router.callback_query(CatalogCallback.filter(F.action == "category"))
async def show_category_callback(callback: CallbackQuery, callback_data: CatalogCallback, database: Database) -> None:
    if callback.message is None:
        await callback.answer("Не удалось открыть категорию", show_alert=True)
        return
    await _send_category(callback.message, database, callback_data.item_id)
    await callback.answer()


@router.callback_query(CatalogCallback.filter(F.action == "product"))
async def show_product_callback(callback: CallbackQuery, callback_data: CatalogCallback, database: Database) -> None:
    if callback.message is None:
        await callback.answer("Не удалось открыть товар", show_alert=True)
        return

    product = await _catalog_service(database).get_product(callback_data.item_id)
    if product is None or not product.is_active:
        await callback.answer("Товар не найден", show_alert=True)
        return

    await _send_product_card(callback.message, product)
    await callback.answer()


@router.callback_query(CatalogCallback.filter(F.action == "add"))
async def add_to_cart(callback: CallbackQuery, callback_data: CatalogCallback, database: Database) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer("Не удалось определить пользователя", show_alert=True)
        return

    catalog_service = _catalog_service(database)
    product = await catalog_service.get_product(callback_data.item_id)
    if product is None or not product.is_active:
        await callback.answer("Товар не найден", show_alert=True)
        return

    cart_service = CartService(CartRepository(database), catalog_service)
    await cart_service.add_item(callback.from_user.id, product.id)
    await callback.answer("Добавлено в корзину")
    await callback.message.answer(
        "✅ <b>Добавлено в корзину!</b>\n\n"
        "Товар уже ждёт оформления 🎉\n"
        "Можно перейти в корзину или продолжить выбирать шары.\n\n"
        f"<i>{html.quote(product.title)}</i>",
        reply_markup=product_added_keyboard(product.category_id),
    )


@router.callback_query(CatalogCallback.filter(F.action == "main"))
async def back_to_main(callback: CallbackQuery) -> None:
    if callback.message is not None:
        await callback.message.answer("🏠 <b>Главное меню</b>", reply_markup=main_menu_keyboard())
    await callback.answer()
