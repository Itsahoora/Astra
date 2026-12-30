from __future__ import annotations

import random
from datetime import datetime

from .database import Database
from .game import GROUP_EVENTS, eligible_achievements


async def unlock_eligible_achievements(
    db: Database,
    chat_id: int,
    user_id: int,
    *,
    local_hour: int,
    skill_max_level: int = 10,
) -> list[str]:
    player = await db.player(chat_id, user_id)
    if not player:
        return []
    unlocked = set(await db.unlocked_achievements(chat_id, user_id))
    social_count = await db.social_count(chat_id, user_id)
    eligible = eligible_achievements(
        player, social_count, local_hour=local_hour, skill_max_level=skill_max_level
    )
    newly_unlocked = []
    for achievement_id in eligible - unlocked:
        if await db.unlock_achievement(chat_id, user_id, achievement_id):
            newly_unlocked.append(achievement_id)
    return sorted(newly_unlocked)


async def ensure_group_event(
    db: Database,
    chat_id: int,
    settings: dict[str, str],
    *,
    now: datetime,
) -> tuple[object | None, bool, int]:
    if settings["events_enabled"] != "1":
        return None, False, 0
    event = await db.active_event(chat_id, now=now)
    if event:
        return event, False, 0
    event_key = random.choice(tuple(GROUP_EVENTS))
    started = await db.maybe_start_event(
        chat_id,
        now=now,
        frequency_hours=int(settings["event_frequency_hours"]),
        duration_minutes=int(settings["event_duration_minutes"]),
        reward_coins=int(settings["event_reward_coins"]),
        reward_xp=int(settings["event_reward_xp"]),
        event_key=event_key,
        chance_percent=int(settings["event_chance_percent"]),
    )
    if not started:
        return None, False, 0
    return started["event"], bool(started["started"]), int(started["holiday_players"])
