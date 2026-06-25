import asyncio
from datetime import datetime

from aiogram import Bot

from app.database import Database


async def reminder_loop(bot: Bot, db: Database) -> None:
    while True:
        now = datetime.now().replace(microsecond=0).isoformat(sep=" ")
        for task in db.get_pending_reminders(now):
            await bot.send_message(
                chat_id=task["user_id"],
                text=(
                    "Напоминание о задаче\n\n"
                    f"#{task['id']} {task['title']}\n"
                    f"Срок: {task['deadline_at'] or 'не указан'}"
                ),
            )
            db.mark_reminder_sent(task["id"])

        await asyncio.sleep(30)
