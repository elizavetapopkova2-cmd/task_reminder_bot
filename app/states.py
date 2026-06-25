from aiogram.fsm.state import State, StatesGroup


class AddTask(StatesGroup):
    title = State()
    description = State()
    deadline = State()
    tags = State()


class AddComment(StatesGroup):
    text = State()


class EditTask(StatesGroup):
    value = State()
