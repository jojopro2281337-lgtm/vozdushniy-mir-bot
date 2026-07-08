from aiogram.fsm.state import State, StatesGroup


class OrderStates(StatesGroup):
    customer_name = State()
    phone = State()
    fulfillment_type = State()
    address = State()
    delivery_date = State()
    delivery_time = State()
    comment = State()
