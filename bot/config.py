from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BOT_TOKEN_PATTERN = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{30,}$")
PLACEHOLDER_TOKENS = frozenset({
    "replace_me",
    "replace_with_botfather_token",
    "your_bot_token",
    "your_botfather_token",
    "<bot_token>",
})
LOG_LEVELS = frozenset({"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"})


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
    if token.casefold() in PLACEHOLDER_TOKENS or not BOT_TOKEN_PATTERN.fullmatch(token):
        raise RuntimeError(
            "BOT_TOKEN is missing or invalid. Copy .env.example to .env and add your BotFather token."
        )
    if not owner_raw.isdigit() or int(owner_raw) <= 0:
        raise RuntimeError("OWNER_TELEGRAM_ID must be your positive numeric Telegram user ID.")
    db_path = Path(os.getenv("DATABASE_PATH", "./data/astra.sqlite3")).expanduser()
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    if log_level not in LOG_LEVELS:
        raise RuntimeError(f"LOG_LEVEL must be one of: {', '.join(sorted(LOG_LEVELS))}")
    return Settings(
        bot_token=token,
        owner_id=int(owner_raw),
        database_path=db_path,
        log_level=log_level,
    )
