from __future__ import annotations

import logging

from aiogram import Router
from aiogram.types import ErrorEvent

router = Router(name="errors")
logger = logging.getLogger(__name__)


@router.errors()
async def errors_handler(event: ErrorEvent) -> bool:
    logger.exception("Unhandled update error", exc_info=event.exception)
    update = event.update
    message = getattr(update, "message", None) or getattr(update, "callback_query", None)
    if message is not None:
        target = getattr(message, "message", message)
        if target is not None:
            try:
                await target.answer("Произошла ошибка. Попробуйте еще раз или напишите менеджеру.")
            except Exception:
                logger.exception("Failed to send error message to user")
    return True
