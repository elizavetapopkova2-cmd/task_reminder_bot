import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramNetworkError

from app.config import settings
from app.database import Database
from app.handlers import common, stats, tasks
from app.scheduler import reminder_loop


async def main() -> None:
    db = Database(settings.database_path)
    session = AiohttpSession(proxy=settings.telegram_proxy)
    bot = Bot(token=settings.bot_token, session=session)
    dp = Dispatcher()

    dp.include_router(common.router)
    dp.include_router(tasks.router)
    dp.include_router(stats.router)

    reminder_task = asyncio.create_task(reminder_loop(bot, db))
    try:
        print("Бот запускается. Для остановки нажмите Ctrl + C.")
        await dp.start_polling(bot, db=db)
    except TelegramNetworkError as error:
        print(
            "Не удалось подключиться к Telegram API.\n"
            "Проверьте интернет, VPN/прокси, антивирус или доступ к api.telegram.org.\n"
            "Если нужен прокси, добавьте TELEGRAM_PROXY в файл .env.\n"
            f"Техническая причина: {error}"
        )
    finally:
        reminder_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
