from __future__ import annotations

import logging

from aiogram import F, Router, html
from aiogram.filters import Command
from aiogram.types import Message

from app.keyboards.common import manager_contact_keyboard
from app.keyboards.main import CONTACTS, MAIN_MENU, main_menu_keyboard
from config import Settings

router = Router(name="common")
logger = logging.getLogger(__name__)


@router.message(Command("help"))
async def help_command(message: Message, settings: Settings) -> None:
    await message.answer(
        "✨ <b>Как оформить заказ</b>\n\n"
        "1. Откройте <b>Каталог</b> и выберите категорию шаров.\n"
        "2. Откройте карточку товара и нажмите <b>Добавить в корзину</b>.\n"
        "3. Перейдите в <b>Корзину</b> и проверьте состав заказа.\n"
        "4. Нажмите <b>Оформить заказ</b> — уточним имя, телефон, дату и способ получения.\n\n"
        "Если хочется собрать набор под событие, менеджер поможет с цветами и идеей 🎈",
        reply_markup=manager_contact_keyboard(settings.manager_username),
    )


@router.message(F.text == CONTACTS)
async def contacts(message: Message, settings: Settings) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Handler contacts triggered user_id=%s", user_id)
    await message.answer(
        "📞 <b>Контакты «Воздушный Мир»</b>\n\n"
        "Телефон: +7 900 000-00-00\n"
        "Адрес самовывоза: указать адрес магазина\n"
        "Режим работы: ежедневно 10:00–20:00\n"
        f"Telegram: @{html.quote(settings.manager_username)}\n"
        "Instagram/VK: можно указать позже\n\n"
        "Связаться с менеджером 👇",
        reply_markup=manager_contact_keyboard(settings.manager_username),
    )
    await message.answer("🏠 <b>Главное меню</b>", reply_markup=main_menu_keyboard())


@router.message(F.text == MAIN_MENU)
async def main_menu(message: Message) -> None:
    await message.answer("Главное меню", reply_markup=main_menu_keyboard())


@router.message()
async def fallback(message: Message, settings: Settings) -> None:
    user_id = message.from_user.id if message.from_user else None
    text = message.text or message.caption or "<non-text message>"
    logger.info("Fallback handler triggered user_id=%s text=%r", user_id, text)
    await message.answer(
        "🤔 <b>Я не совсем понял сообщение</b>\n\n"
        "Пожалуйста, используйте кнопки меню ниже или напишите менеджеру.",
        reply_markup=manager_contact_keyboard(settings.manager_username),
    )
    await message.answer("🏠 <b>Главное меню</b>", reply_markup=main_menu_keyboard())
