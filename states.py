from aiogram.fsm.state import StatesGroup, State
class TransactionState(StatesGroup):
    category = State()
    amount = State()
    comment = State()
    