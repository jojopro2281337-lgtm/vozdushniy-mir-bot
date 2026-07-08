from __future__ import annotations

from aiogram import Dispatcher

from app.handlers import admin, cart, catalog, common, errors, order, start


def setup_routers(dispatcher: Dispatcher) -> None:
    dispatcher.include_router(start.router)
    dispatcher.include_router(admin.router)
    dispatcher.include_router(catalog.router)
    dispatcher.include_router(cart.router)
    dispatcher.include_router(order.router)
    dispatcher.include_router(common.router)
    dispatcher.include_router(errors.router)


def setup_handlers(dispatcher: Dispatcher) -> None:
    setup_routers(dispatcher)
