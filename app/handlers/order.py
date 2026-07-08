from __future__ import annotations

import logging
import re

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.connection import Database
from app.database.repositories import CartRepository, CatalogRepository, OrderRepository
from app.keyboards.main import CHECKOUT, main_menu_keyboard
from app.keyboards.order import cancel_order_keyboard, fulfillment_keyboard, skip_comment_keyboard
from app.services.cart import Cart, CartService
from app.services.catalog import CatalogService
from app.services.formatters import format_order_summary
from app.services.order import OrderService
from app.states.order import OrderStates
from config import Settings

router = Router(name="order")
logger = logging.getLogger(__name__)

PHONE_RE = re.compile(r"^\+?[0-9\s().-]{7,20}$")


def _cart_service(database: Database) -> CartService:
    catalog_service = CatalogService(CatalogRepository(database))
    return CartService(CartRepository(database), catalog_service)


async def _get_non_empty_cart(message: Message, database: Database) -> Cart | None:
    if message.from_user is None:
        await message.answer("Не удалось определить пользователя. Попробуйте ещё раз.")
        return None

    cart_service = _cart_service(database)
    cart = await cart_service.get_cart(message.from_user.id)
    if cart.is_empty:
        await message.answer(
            "🛒 <b>Корзина пока пустая</b>\n\n"
            "Сначала загляните в каталог и добавьте понравившиеся шары 🎈"
        )
        return None
    return cart


@router.message(F.text == CHECKOUT)
async def checkout_start(message: Message, state: FSMContext, database: Database) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Checkout message triggered user_id=%s", user_id)
    cart = await _get_non_empty_cart(message, database)
    if cart is None:
        return

    await state.clear()
    await state.set_state(OrderStates.customer_name)
    await message.answer(
        "📝 <b>Оформление заказа</b>\n\n"
        "Сейчас уточним пару деталей, чтобы всё подготовить вовремя.\n\n"
        "Введите имя получателя 👇",
        reply_markup=cancel_order_keyboard(),
    )


@router.callback_query(F.data == "order:start")
async def checkout_start_callback(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer("Не удалось начать оформление", show_alert=True)
        return

    logger.info("Checkout callback triggered user_id=%s", callback.from_user.id)
    cart_service = _cart_service(database)
    cart = await cart_service.get_cart(callback.from_user.id)
    if cart.is_empty:
        await callback.message.answer(
            "🛒 <b>Корзина пока пустая</b>\n\n"
            "Сначала загляните в каталог и добавьте понравившиеся шары 🎈"
        )
        await callback.answer()
        return

    await state.clear()
    await state.set_state(OrderStates.customer_name)
    await callback.message.answer(
        "📝 <b>Оформление заказа</b>\n\n"
        "Сейчас уточним пару деталей, чтобы всё подготовить вовремя.\n\n"
        "Введите имя получателя 👇",
        reply_markup=cancel_order_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "order:cancel")
async def cancel_order(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    logger.info("Order cancel callback triggered user_id=%s", user_id)
    await state.clear()
    if callback.message is not None:
        await callback.message.answer("Оформление заказа отменено. Можно вернуться к выбору шаров 🎈", reply_markup=main_menu_keyboard())
    await callback.answer()


@router.message(OrderStates.customer_name)
async def process_name(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order name step triggered user_id=%s", user_id)
    value = (message.text or "").strip()
    if len(value) < 2:
        await message.answer("Пожалуйста, введите имя минимум из 2 символов.")
        return

    await state.update_data(customer_name=value)
    await state.set_state(OrderStates.phone)
    await message.answer(
        "📱 <b>Введите номер телефона</b>\n\n"
        "Мы используем его только для подтверждения заказа ❤️",
        reply_markup=cancel_order_keyboard(),
    )


@router.message(OrderStates.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order phone step triggered user_id=%s", user_id)
    value = (message.text or "").strip()
    if not PHONE_RE.match(value):
        await message.answer("Пожалуйста, введите телефон в корректном формате, например <code>+7 900 000-00-00</code>.")
        return

    await state.update_data(phone=value)
    await state.set_state(OrderStates.fulfillment_type)
    await message.answer("🎁 <b>Как хотите получить заказ?</b>", reply_markup=fulfillment_keyboard())


@router.callback_query(OrderStates.fulfillment_type, F.data.in_({"order:delivery", "order:pickup"}))
async def process_fulfillment(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    logger.info("Order fulfillment step triggered user_id=%s data=%s", user_id, callback.data)
    fulfillment_type = "delivery" if callback.data == "order:delivery" else "pickup"
    await state.update_data(fulfillment_type=fulfillment_type)

    if callback.message is None:
        await callback.answer("Не удалось продолжить оформление", show_alert=True)
        return

    if fulfillment_type == "delivery":
        await state.set_state(OrderStates.address)
        await callback.message.answer(
            "🚚 <b>Введите адрес доставки</b>\n\n"
            "Напишите город, улицу, дом, подъезд/квартиру, если нужно.",
            reply_markup=cancel_order_keyboard(),
        )
    else:
        await state.set_state(OrderStates.delivery_date)
        await callback.message.answer(
            "📅 <b>Выберите дату</b>\n\n"
            "Например: <code>25.07.2026</code>",
            reply_markup=cancel_order_keyboard(),
        )
    await callback.answer()


@router.message(OrderStates.address)
async def process_address(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order address step triggered user_id=%s", user_id)
    value = (message.text or "").strip()
    if len(value) < 5:
        await message.answer("Пожалуйста, введите более подробный адрес доставки.")
        return

    await state.update_data(address=value)
    await state.set_state(OrderStates.delivery_date)
    await message.answer(
        "📅 <b>Выберите дату</b>\n\n"
        "Например: <code>25.07.2026</code>",
        reply_markup=cancel_order_keyboard(),
    )


@router.message(OrderStates.delivery_date)
async def process_date(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order date step triggered user_id=%s", user_id)
    value = (message.text or "").strip()
    if len(value) < 5:
        await message.answer("Введите дату в понятном формате, например <code>25.07.2026</code>.")
        return

    await state.update_data(delivery_date=value)
    await state.set_state(OrderStates.delivery_time)
    await message.answer(
        "⏰ <b>Укажите удобное время</b>\n\n"
        "Например: <code>14:30</code> или <code>14:00–16:00</code>",
        reply_markup=cancel_order_keyboard(),
    )


@router.message(OrderStates.delivery_time)
async def process_time(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order time step triggered user_id=%s", user_id)
    value = (message.text or "").strip()
    if len(value) < 2:
        await message.answer("Пожалуйста, укажите время получения или доставки.")
        return

    await state.update_data(delivery_time=value)
    await state.set_state(OrderStates.comment)
    await message.answer(
        "💬 <b>Комментарий к заказу</b>\n\n"
        "Можно указать пожелания по цветам, поводу или получателю.\n"
        "Если комментария нет — нажмите «Пропустить».",
        reply_markup=skip_comment_keyboard(),
    )


@router.callback_query(OrderStates.comment, F.data == "order:skip_comment")
async def skip_comment(callback: CallbackQuery, state: FSMContext, database: Database, bot: Bot, settings: Settings) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    logger.info("Order skip comment callback triggered user_id=%s", user_id)
    await state.update_data(comment=None)
    if callback.from_user is None or callback.message is None:
        await callback.answer("Не удалось завершить заказ", show_alert=True)
        return
    await _finish_order(
        callback.message,
        state,
        database,
        bot,
        settings,
        customer_tg_id=callback.from_user.id,
        customer_username=callback.from_user.username,
    )
    await callback.answer()


@router.message(OrderStates.comment)
async def process_comment(message: Message, state: FSMContext, database: Database, bot: Bot, settings: Settings) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Order comment step triggered user_id=%s", user_id)
    if message.from_user is None:
        await message.answer("Не удалось определить пользователя. Попробуйте оформить заказ ещё раз.")
        await state.clear()
        return

    await state.update_data(comment=(message.text or "").strip() or None)
    await _finish_order(
        message,
        state,
        database,
        bot,
        settings,
        customer_tg_id=message.from_user.id,
        customer_username=message.from_user.username,
    )


async def _finish_order(
    message: Message,
    state: FSMContext,
    database: Database,
    bot: Bot,
    settings: Settings,
    customer_tg_id: int,
    customer_username: str | None,
) -> None:
    cart_service = _cart_service(database)
    cart = await cart_service.get_cart(customer_tg_id)
    if cart.is_empty:
        await message.answer("🛒 <b>Корзина пока пустая.</b>\n\nЗаказ не создан.", reply_markup=main_menu_keyboard())
        await state.clear()
        return

    form_data = await state.get_data()
    order_service = OrderService(OrderRepository(database))
    order_id = await order_service.create_order(customer_tg_id, cart, form_data)
    logger.info("Order created order_id=%s user_id=%s", order_id, customer_tg_id)

    client_text = format_order_summary(order_id, cart, form_data)
    admin_text = format_order_summary(order_id, cart, form_data, for_admin=True)
    admin_text += f"\n\nTelegram ID клиента: <code>{customer_tg_id}</code>"
    if customer_username:
        admin_text += f"\nUsername: @{customer_username}"

    await message.answer(client_text, reply_markup=main_menu_keyboard())
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, admin_text)
        except Exception as exc:
            logger.warning(
                "Failed to send order notification to admin_id=%s: %r",
                admin_id,
                exc,
            )
    await cart_service.clear(customer_tg_id)
    await state.clear()
