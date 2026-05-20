from aiogram.fsm.state import StatesGroup, State


class TicketSearch(StatesGroup):
    origin = State()
    destination = State()
    depart_date = State()
    return_date = State()
    currency = State()
    direct = State()
    baggage = State()