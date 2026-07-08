from aiogram.fsm.state import State, StatesGroup


class AdminCatalogStates(StatesGroup):
    waiting_price = State()
    waiting_photo = State()
    add_category = State()
    add_title = State()
    add_description = State()
    add_price = State()
    add_photo = State()
