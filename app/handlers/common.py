from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.database import Database
from app.keyboards import main_menu


router = Router()


@router.message(CommandStart())
async def start(message: Message, db: Database) -> None:
    user = message.from_user
    if user:
        db.add_user(user.id, user.username, user.full_name)

    await message.answer(
        "Привет! Это бот для личных задач.\n\n"
        "Можно добавлять задачи, ставить срок, оставлять комментарии "
        "и смотреть процент выполнения за неделю, месяц или год.\n"
        "Для просмотра задач по тегу нажми кнопку 'По тегу'.",
        reply_markup=main_menu,
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "Команды:\n"
        "/start - запуск бота\n"
        "/add - добавить задачу\n"
        "/cancel - отменить текущий ввод\n"
        "/tasks - активные задачи\n"
        "/completed - выполненные задачи\n"
        "/done ID - отметить задачу выполненной\n"
        "/comment ID текст - добавить комментарий\n"
        "/tags - показать теги\n"
        "/stats - статистика"
    )
