from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
)

from .config import load_settings
from .database import Database
from .handlers.group import router as group_router
from .handlers.owner import router as owner_router

logger = logging.getLogger(__name__)


async def main() -> None:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    db = Database(settings.database_path)
    await db.init()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(owner_router)
    dp.include_router(group_router)

    group_commands = [
        BotCommand(command="join", description="Join Sampadac"),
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
                BotCommand(command="panel", description="Open private owner settings"),
            ],
            scope=BotCommandScopeAllPrivateChats(),
        )

        logger.info("Sampadac is starting")
        await dp.start_polling(bot, db=db, owner_id=settings.owner_id, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
