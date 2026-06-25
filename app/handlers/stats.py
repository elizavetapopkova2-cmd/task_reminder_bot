from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.database import Database
from app.keyboards import stats_periods
from app.utils import period_bounds


router = Router()


@router.message(Command("stats"))
@router.message(F.text == "Статистика")
async def stats_menu(message: Message) -> None:
    await message.answer("Выберите период статистики.", reply_markup=stats_periods())


@router.callback_query(F.data.startswith("stats:"))
async def stats_callback(callback: CallbackQuery, db: Database) -> None:
    period = callback.data.split(":")[1]
    start_at, end_at, title = period_bounds(period)
    data = db.get_stats(callback.from_user.id, start_at, end_at)

    await callback.message.answer(
        f"Статистика {title}\n\n"
        f"Всего задач: {data['total']}\n"
        f"Выполнено: {data['done']}\n"
        f"Активно: {data['active']}\n"
        f"Процент выполнения: {data['percent']}%"
    )
    await callback.answer()
