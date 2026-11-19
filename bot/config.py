from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    owner_id: int
    database_path: Path
    log_level: str = "INFO"


def load_settings() -> Settings:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    owner_raw = os.getenv("OWNER_TELEGRAM_ID", "").strip()
    if not token or token == "replace_me":
        raise RuntimeError("BOT_TOKEN is missing. Copy .env.example to .env and add your token.")
    if not owner_raw.isdigit():
        raise RuntimeError("OWNER_TELEGRAM_ID must be your numeric Telegram user ID.")
    db_path = Path(os.getenv("DATABASE_PATH", "./data/school_rpg.sqlite3")).expanduser()
    return Settings(
        bot_token=token,
        owner_id=int(owner_raw),
        database_path=db_path,
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
