from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def fulfillment_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🚚 Доставка (+350 ₽)", callback_data="order:delivery"),
                InlineKeyboardButton(text="🏠 Самовывоз", callback_data="order:pickup"),
            ],
            [InlineKeyboardButton(text="Отменить оформление", callback_data="order:cancel")],
        ]
    )


def skip_comment_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Пропустить", callback_data="order:skip_comment")],
            [InlineKeyboardButton(text="Отменить оформление", callback_data="order:cancel")],
        ]
    )


def cancel_order_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Отменить оформление", callback_data="order:cancel")]]
    )
