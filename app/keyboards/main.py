from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


CATALOG = "Каталог"
CART = "Корзина"
CHECKOUT = "Оформить заказ"
CONTACTS = "Контакты"
BACK = "Назад"
MAIN_MENU = "В главное меню"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=CATALOG), KeyboardButton(text=CART)],
            [KeyboardButton(text=CHECKOUT)],
            [KeyboardButton(text=CONTACTS), KeyboardButton(text=MAIN_MENU)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие",
    )
