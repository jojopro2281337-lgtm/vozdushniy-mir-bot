from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.keyboards.main import main_menu_keyboard

router = Router(name="start")
logger = logging.getLogger(__name__)


@router.message(CommandStart())
async def start_command(message: Message) -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info("Handler /start triggered user_id=%s", user_id)
    if user_id is None:
        await message.answer("Не удалось определить пользователя. Попробуйте ещё раз.")
        return

    await message.answer(
        "🎈 <b>Добро пожаловать в «Воздушный Мир»!</b>\n\n"
        "Здесь можно выбрать шары, собрать корзину и оформить заказ за пару минут ✨\n\n"
        "Выберите раздел ниже 👇",
        reply_markup=main_menu_keyboard(),
    )
