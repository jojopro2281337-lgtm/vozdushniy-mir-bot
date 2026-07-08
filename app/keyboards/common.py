from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def manager_contact_keyboard(manager_username: str) -> InlineKeyboardMarkup:
    username = manager_username.strip().lstrip("@") or "username"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Связаться с менеджером",
                    url=f"https://t.me/{username}",
                )
            ]
        ]
    )
