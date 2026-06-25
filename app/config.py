from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_path: Path
    telegram_proxy: str | None


settings = Settings(
    bot_token=os.getenv("BOT_TOKEN", ""),
    database_path=BASE_DIR / "data" / "tasks.db",
    telegram_proxy=os.getenv("TELEGRAM_PROXY") or None,
)

if not settings.bot_token:
    raise RuntimeError("BOT_TOKEN is not set. Create .env from .env.example.")
