from __future__ import annotations

import logging

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    ErrorEvent,
    TelegramObject,
)

from .config import load_settings
from .database import Database
from .handlers.group import router as group_router
from .handlers.owner import router as owner_router

logger = logging.getLogger(__name__)


def sanitize_log_text(text: str, secret: str) -> str:
    """Strip bot token before logging or displaying an error string."""
    return text.replace(secret, "[REDACTED]")[:300] if secret else text[:300]


class SecretRedactingFilter(logging.Filter):
    """Defense in depth: never write the bot token into log output."""

    def __init__(self, secret: str) -> None:
        super().__init__()
        self._secret = secret

    def filter(self, record: logging.LogRecord) -> bool:
        if not self._secret:
            return True
        record.msg = sanitize_log_text(str(record.msg), self._secret)
        if isinstance(record.args, dict):
            record.args = {
                key: sanitize_log_text(str(value), self._secret) for key, value in record.args.items()
            }
        elif record.args:
            record.args = tuple(sanitize_log_text(str(value), self._secret) for value in record.args)
        return True


def make_error_handler(secret: str):
    """Log unexpected handler failures without leaking credentials or stack-frame values."""

    async def on_error(event: ErrorEvent) -> None:
        error = event.exception
        details = sanitize_log_text(f"{type(error).__name__}: {error}", secret)
        logger.error("Unhandled error while processing %s: %s", type(event.event).__name__, details)

    return on_error


class OwnerContextMiddleware(BaseMiddleware):
    """Expose the acting user's owner status via `owner_id` for every configured owner.

    Handlers compare `user.id == owner_id`; setting `owner_id` to the acting user's ID
    only when they are in `owner_ids` grants every configured owner the same access,
    while non-owners receive a sentinel that matches no Telegram user ID.
    """

    def __init__(self, owner_ids: frozenset[int]) -> None:
        super().__init__()
        self.owner_ids = owner_ids

    async def __call__(self, handler, event: TelegramObject, data: dict) -> object:
        inner = getattr(event, "event", event)
        user = getattr(inner, "from_user", None)
        data["owner_id"] = user.id if user and user.id in self.owner_ids else -1
        return await handler(event, data)


async def main() -> None:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    root_logger = logging.getLogger()
    redactor = SecretRedactingFilter(settings.bot_token)
    for handler in root_logger.handlers:
        handler.addFilter(redactor)

    db = Database(settings.database_path)
    await db.init()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.update.outer_middleware(OwnerContextMiddleware(settings.owner_ids))
    dp.errors.register(make_error_handler(settings.bot_token))
    dp.include_router(owner_router)
    dp.include_router(group_router)

    group_commands = [
        BotCommand(command="join", description="Join Astra"),
        BotCommand(command="profile", description="Your profile and stats"),
        BotCommand(command="daily", description="Claim today's reward"),
        BotCommand(command="question", description="Answer the daily question"),
        BotCommand(command="skills", description="View your skills"),
        BotCommand(command="achievements", description="View achievements"),
        BotCommand(command="title", description="Choose a profile title"),
        BotCommand(command="upgrade", description="Upgrade a skill"),
        BotCommand(command="collect", description="Collect offline income"),
        BotCommand(command="leaderboard", description="School leaderboard"),
        BotCommand(command="challenge", description="Invite a player to a challenge"),
        BotCommand(command="rank", description="Your rank and rank ladder"),
        BotCommand(command="points", description="Your points and how to earn them"),
        BotCommand(command="tag", description="Choose your profile tag"),
        BotCommand(command="joke", description="A random classroom joke"),
        BotCommand(command="tips", description="Quick tips to progress faster"),
        BotCommand(command="mute", description="Mute a replied user (admins)"),
        BotCommand(command="unmute", description="Unmute a replied user (admins)"),
        BotCommand(command="shop", description="Open the school shop"),
        BotCommand(command="buy", description="Buy an item"),
        BotCommand(command="inventory", description="View your items"),
        BotCommand(command="use", description="Use an item"),
        BotCommand(command="accept_mutes", description="Opt in to game mutes"),
        BotCommand(command="revoke_mutes", description="Withdraw mute consent"),
        BotCommand(command="help", description="Show game commands"),
    ]
    try:
        await bot.set_my_commands(group_commands, scope=BotCommandScopeAllGroupChats())
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="Start the bot"),
                BotCommand(command="help", description="Show help"),
                BotCommand(command="panel", description="Open owner settings"),
                BotCommand(command="ownerhelp", description="Owner powers reference"),
                BotCommand(command="adminstats", description="Bot-wide statistics (owner)"),
                BotCommand(command="adjust", description="Atomically adjust coins/XP (owner)"),
                BotCommand(command="give", description="Give coins/XP to a player (owner)"),
                BotCommand(command="setpoints", description="Set a player's points (owner)"),
                BotCommand(command="setskill", description="Set a player's skill level (owner)"),
                BotCommand(command="grant", description="Grant a profile tag (owner)"),
                BotCommand(command="unlock", description="Unlock an achievement (owner)"),
                BotCommand(command="giveitem", description="Give items to a player (owner)"),
                BotCommand(command="resetcooldown", description="Reset cooldowns/locks (owner)"),
                BotCommand(command="forceevent", description="Start a group event now (owner)"),
                BotCommand(command="setsetting", description="Change any group setting (owner)"),
                BotCommand(command="broadcast", description="Broadcast to all groups (owner)"),
            ],
            scope=BotCommandScopeAllPrivateChats(),
        )

        logger.info("Astra is starting")
        await dp.start_polling(
            bot,
            db=db,
            owner_ids=settings.owner_ids,
            allowed_updates=dp.resolve_used_update_types(),
        )
    finally:
        await bot.session.close()
