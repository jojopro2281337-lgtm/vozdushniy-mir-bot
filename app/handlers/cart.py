from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from app.database.connection import Database
from app.database.repositories import CartRepository, CatalogRepository
from app.keyboards.cart import CartCallback, cart_keyboard
from app.keyboards.catalog import categories_keyboard
from app.keyboards.main import CART, main_menu_keyboard
from app.services.cart import CartService
from app.services.catalog import CatalogService
from app.services.formatters import format_cart

router = Router(name="cart")
logger = logging.getLogger(__name__)


def _catalog_service(database: Database) -> CatalogService:
    return CatalogService(CatalogRepository(database))


def _cart_service(database: Database) -> CartService:
    return CartService(CartRepository(database), _catalog_service(database))


@router.message(F.text == CART)
async def show_cart(message: Message, database: Database) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Handler cart triggered user_id=%s", user_id)
    if user_id is None:
        await message.answer("Не удалось определить пользователя. Попробуйте ещё раз.")
        return

    cart = await _cart_service(database).get_cart(user_id)
    await message.answer(format_cart(cart), reply_markup=cart_keyboard(cart))


@router.callback_query(F.data == "cart:show")
async def show_cart_callback(callback: CallbackQuery, database: Database) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer("Не удалось открыть корзину", show_alert=True)
        return

    cart = await _cart_service(database).get_cart(callback.from_user.id)
    await callback.message.answer(format_cart(cart), reply_markup=cart_keyboard(cart))
    await callback.answer()


@router.callback_query(CartCallback.filter())
async def cart_action(callback: CallbackQuery, callback_data: CartCallback, database: Database) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer("Не удалось обработать действие", show_alert=True)
        return

    cart_service = _cart_service(database)
    action = callback_data.action

    if action == "noop":
        await callback.answer()
        return

    if action == "increase":
        await cart_service.increase(callback.from_user.id, callback_data.product_id)
        await callback.answer("Количество увеличено")
    elif action == "decrease":
        await cart_service.decrease(callback.from_user.id, callback_data.product_id)
        await callback.answer("Количество уменьшено")
    elif action == "remove":
        await cart_service.remove_item(callback.from_user.id, callback_data.product_id)
        await callback.answer("Товар удален")
    elif action == "clear":
        await cart_service.clear(callback.from_user.id)
        await callback.answer("Корзина очищена")
    elif action == "catalog":
        catalog_service = _catalog_service(database)
        await callback.message.answer(
            "🎁 <b>Каталог шаров</b>\n\n"
            "Выберите категорию, а мы покажем подходящие варианты 👇",
            reply_markup=categories_keyboard(await catalog_service.list_categories()),
        )
        await callback.answer()
        return
    elif action == "main":
        await callback.message.answer("🏠 <b>Главное меню</b>", reply_markup=main_menu_keyboard())
        await callback.answer()
        return

    cart = await cart_service.get_cart(callback.from_user.id)
    await callback.message.edit_text(format_cart(cart), reply_markup=cart_keyboard(cart))
