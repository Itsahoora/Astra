from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import aiosqlite

from .game import (
    ACHIEVEMENTS,
    GROUP_EVENTS,
    ITEMS,
    POINTS,
    SKILLS,
    TAGS,
    attendance_probability,
    daily_reward,
    passive_income,
    tag_id_from_item,
)

DEFAULT_SETTINGS: dict[str, Any] = {
    "game_enabled": "1",
    "pvp_enabled": "1",
    "leaderboard_enabled": "1",
    "achievements_enabled": "1",
    "streaks_enabled": "1",
    "events_enabled": "1",
    "inventory_enabled": "1",
    "titles_enabled": "1",
    "daily_enabled": "1",
    "questions_enabled": "1",
    "skills_enabled": "1",
    "attendance_enabled": "1",
    "real_mutes_enabled": "0",
    "bot_lockout_enabled": "1",
    "bot_lockout_minutes": "10",
    "real_mute_minutes": "3",
    "daily_coins": "35",
    "daily_xp": "20",
    "passive_cap_hours": "12",
    "attendance_probability": "0.5",
    "attendance_reward_multiplier": "1",
    "event_frequency_hours": "48",
    "event_chance_percent": "8",
    "event_duration_minutes": "60",
    "event_reward_coins": "10",
    "event_reward_xp": "15",
    "skill_max_level": "10",
    "skill_price_multiplier": "1",
}

PLAYER_MIGRATION_COLUMNS = {
    "daily_streak": "INTEGER NOT NULL DEFAULT 0",
    "attendance_attempts": "INTEGER NOT NULL DEFAULT 0",
    "attendance_successes": "INTEGER NOT NULL DEFAULT 0",
    "survived_attempts": "INTEGER NOT NULL DEFAULT 0",
    "night_attendance": "INTEGER NOT NULL DEFAULT 0",
    "challenge_wins": "INTEGER NOT NULL DEFAULT 0",
    "challenge_losses": "INTEGER NOT NULL DEFAULT 0",
    "last_challenge_at": "TEXT",
    "equipped_title": "TEXT",
    "escape_skill": "INTEGER NOT NULL DEFAULT 0",
    "charisma_skill": "INTEGER NOT NULL DEFAULT 0",
    "homework_passes": "INTEGER NOT NULL DEFAULT 0",
    "golden_pen_charges": "INTEGER NOT NULL DEFAULT 0",
    "vip_card": "INTEGER NOT NULL DEFAULT 0",
    "creativity_skill": "INTEGER NOT NULL DEFAULT 0",
    "focus_skill": "INTEGER NOT NULL DEFAULT 0",
    "networking_skill": "INTEGER NOT NULL DEFAULT 0",
    "points": "INTEGER NOT NULL DEFAULT 0",
    "questions_correct": "INTEGER NOT NULL DEFAULT 0",
    "events_participated": "INTEGER NOT NULL DEFAULT 0",
    "items_bought": "INTEGER NOT NULL DEFAULT 0",
    "morning_attendance": "INTEGER NOT NULL DEFAULT 0",
    "best_streak": "INTEGER NOT NULL DEFAULT 0",
    "equipped_tag": "TEXT",
}


class Database:
    def __init__(self, path: Path):
        self.path = path

    async def connect(self) -> aiosqlite.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = await aiosqlite.connect(self.path)
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        await db.execute("PRAGMA busy_timeout = 5000")
        return db

    async def init(self) -> None:
        db = await self.connect()
        try:
            await db.executescript(
                """
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS groups (
                    chat_id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    added_at TEXT NOT NULL,
                    next_event_at TEXT
                );
                CREATE TABLE IF NOT EXISTS settings (
                    chat_id INTEGER NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    PRIMARY KEY (chat_id, key),
                    FOREIGN KEY (chat_id) REFERENCES groups(chat_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS players (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    first_name TEXT NOT NULL,
                    xp INTEGER NOT NULL DEFAULT 0,
                    coins INTEGER NOT NULL DEFAULT 0,
                    joined_at TEXT NOT NULL,
                    last_active TEXT NOT NULL,
                    last_daily TEXT,
                    last_question TEXT,
                    last_attendance TEXT,
                    last_passive_collect TEXT NOT NULL,
                    lock_until TEXT,
                    economy_skill INTEGER NOT NULL DEFAULT 0,
                    study_skill INTEGER NOT NULL DEFAULT 0,
                    luck_skill INTEGER NOT NULL DEFAULT 0,
                    business_skill INTEGER NOT NULL DEFAULT 0,
                    resilience_skill INTEGER NOT NULL DEFAULT 0,
                    consent_real_mute INTEGER NOT NULL DEFAULT 0,
                    attendance_charms INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (chat_id, user_id),
                    FOREIGN KEY (chat_id) REFERENCES groups(chat_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS inventory (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    item TEXT NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (chat_id, user_id, item),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    question_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    answered INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS challenges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    challenger_id INTEGER NOT NULL,
                    target_id INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    actor_id INTEGER,
                    target_id INTEGER,
                    action TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS player_achievements (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    achievement_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (chat_id, user_id, achievement_id),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS player_titles (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    title_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (chat_id, user_id, title_id),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS player_tags (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    tag_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (chat_id, user_id, tag_id),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS active_effects (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    effect TEXT NOT NULL,
                    expires_at TEXT,
                    charges INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (chat_id, user_id, effect),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS group_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    event_key TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ends_at TEXT NOT NULL,
                    reward_coins INTEGER NOT NULL DEFAULT 0,
                    reward_xp INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (chat_id) REFERENCES groups(chat_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS social_interactions (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    other_user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (chat_id, user_id, other_user_id),
                    FOREIGN KEY (chat_id, user_id) REFERENCES players(chat_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER,
                    actor_id INTEGER,
                    coins_delta INTEGER NOT NULL DEFAULT 0,
                    xp_delta INTEGER NOT NULL DEFAULT 0,
                    item TEXT,
                    reason TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_players_leaderboard ON players(chat_id, xp DESC, coins DESC);
                CREATE INDEX IF NOT EXISTS idx_questions_player ON questions(chat_id, user_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_challenges_pending ON challenges(chat_id, target_id, status);
                CREATE INDEX IF NOT EXISTS idx_events_active ON group_events(chat_id, ends_at DESC);
                CREATE INDEX IF NOT EXISTS idx_transactions_player ON transactions(chat_id, user_id, created_at DESC);
                """
            )
            cur = await db.execute("PRAGMA table_info(players)")
            existing_columns = {row["name"] for row in await cur.fetchall()}
            migrations = {
                "consent_real_mute": "INTEGER NOT NULL DEFAULT 0",
                "attendance_charms": "INTEGER NOT NULL DEFAULT 0",
                **PLAYER_MIGRATION_COLUMNS,
            }
            for name, definition in migrations.items():
                if name not in existing_columns:
                    await db.execute(f"ALTER TABLE players ADD COLUMN {name} {definition}")
            cur = await db.execute("PRAGMA table_info(groups)")
            group_columns = {row["name"] for row in await cur.fetchall()}
            if "next_event_at" not in group_columns:
                await db.execute("ALTER TABLE groups ADD COLUMN next_event_at TEXT")
            await db.execute("PRAGMA user_version = 2")
            await db.commit()
        finally:
            await db.close()

    async def resolve_challenge(
        self,
        challenge_id: int,
        winner_id: int,
        *,
        winner_xp: int,
        winner_coins: int,
        loser_xp: int,
    ) -> tuple[int, int] | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT chat_id,challenger_id,target_id FROM challenges WHERE id=? AND status='pending'",
                (challenge_id,),
            )
            challenge = await cur.fetchone()
            if not challenge or winner_id not in {challenge["challenger_id"], challenge["target_id"]}:
                await db.rollback()
                return None
            loser_id = (
                challenge["target_id"] if winner_id == challenge["challenger_id"] else challenge["challenger_id"]
            )
            cur = await db.execute(
                "UPDATE challenges SET status='accepted' WHERE id=? AND status='pending'",
                (challenge_id,),
            )
            if not cur.rowcount:
                await db.rollback()
                return None

            winner_update = await db.execute(
                "UPDATE players SET xp=xp+?,coins=coins+?,challenge_wins=challenge_wins+1,points=points+? "
                "WHERE chat_id=? AND user_id=?",
                (winner_xp, winner_coins, POINTS["challenge_win"], challenge["chat_id"], winner_id),
            )
            loser_update = await db.execute(
                "UPDATE players SET xp=xp+?,challenge_losses=challenge_losses+1,points=points+? "
                "WHERE chat_id=? AND user_id=?",
                (loser_xp, POINTS["challenge_loss"], challenge["chat_id"], loser_id),
            )
            if winner_update.rowcount != 1 or loser_update.rowcount != 1:
                await db.rollback()
                return None
            await self._write_transaction(
                db, challenge["chat_id"], winner_id, xp_delta=winner_xp, coins_delta=winner_coins,
                reason="challenge_win",
            )
            await self._write_transaction(
                db, challenge["chat_id"], loser_id, xp_delta=loser_xp, reason="challenge_participation",
            )
            await db.commit()
            return int(challenge["chat_id"]), loser_id
        finally:
            await db.close()

    async def register_group(self, chat_id: int, title: str) -> None:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT title FROM groups WHERE chat_id=?", (chat_id,))
            existing = await cur.fetchone()
            cur = await db.execute("SELECT key FROM settings WHERE chat_id=?", (chat_id,))
            stored_keys = {str(row["key"]) for row in await cur.fetchall()}
            if existing and existing["title"] == title and set(DEFAULT_SETTINGS) <= stored_keys:
                await db.commit()
                return
            await db.execute(
                "INSERT INTO groups(chat_id,title,added_at) VALUES(?,?,?) "
                "ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title",
                (chat_id, title, utc_now()),
            )
            for key, value in DEFAULT_SETTINGS.items():
                if key not in stored_keys:
                    await db.execute(
                        "INSERT OR IGNORE INTO settings(chat_id,key,value) VALUES(?,?,?)",
                        (chat_id, key, value),
                    )
            await db.commit()
        finally:
            await db.close()

    async def groups(self) -> list[aiosqlite.Row]:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT chat_id,title FROM groups ORDER BY title COLLATE NOCASE")
            return await cur.fetchall()
        finally:
            await db.close()

    async def settings(self, chat_id: int) -> dict[str, str]:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT key,value FROM settings WHERE chat_id=?", (chat_id,))
            values = {row["key"]: row["value"] for row in await cur.fetchall()}
            return {**DEFAULT_SETTINGS, **values}
        finally:
            await db.close()

    async def set_setting(self, chat_id: int, key: str, value: str) -> None:
        if key not in DEFAULT_SETTINGS:
            raise ValueError("Unknown setting")
        flags = {
            "game_enabled", "pvp_enabled", "leaderboard_enabled", "achievements_enabled", "streaks_enabled",
            "events_enabled", "inventory_enabled", "titles_enabled", "daily_enabled",
            "questions_enabled", "skills_enabled", "attendance_enabled",
            "real_mutes_enabled", "bot_lockout_enabled",
        }
        if key in flags and value not in {"0", "1"}:
            raise ValueError("Invalid flag value")
        ranges = {
            "bot_lockout_minutes": (5, 30),
            "real_mute_minutes": (1, 10),
            "daily_coins": (0, 1000),
            "daily_xp": (0, 1000),
            "passive_cap_hours": (1, 48),
            "event_frequency_hours": (1, 168),
            "event_chance_percent": (0, 100),
            "event_duration_minutes": (5, 1440),
            "event_reward_coins": (0, 1000),
            "event_reward_xp": (0, 1000),
            "skill_max_level": (1, 10),
        }
        if key in ranges:
            try:
                number = int(value)
            except ValueError as exc:
                raise ValueError("Setting must be an integer") from exc
            lower, upper = ranges[key]
            if not lower <= number <= upper:
                raise ValueError("Setting is outside its allowed range")
        if key == "attendance_probability":
            try:
                probability = float(value)
            except ValueError as exc:
                raise ValueError("Invalid attendance probability") from exc
            if not 0.1 <= probability <= 0.9:
                raise ValueError("Attendance probability must be between 0.1 and 0.9")
        if key == "skill_price_multiplier" and value not in {"1", "1.5", "2"}:
            raise ValueError("Invalid skill price multiplier")
        if key == "attendance_reward_multiplier" and value not in {"0.5", "1", "1.5", "2"}:
            raise ValueError("Invalid attendance reward multiplier")
        db = await self.connect()
        try:
            await db.execute(
                "INSERT INTO settings(chat_id,key,value) VALUES(?,?,?) "
                "ON CONFLICT(chat_id,key) DO UPDATE SET value=excluded.value",
                (chat_id, key, value),
            )
            await db.commit()
        finally:
            await db.close()

    async def join_player(self, chat_id: int, user_id: int, username: str | None, first_name: str) -> bool:
        now = utc_now()
        db = await self.connect()
        try:
            cur = await db.execute(
                "INSERT OR IGNORE INTO players(chat_id,user_id,username,first_name,joined_at,last_active,last_passive_collect) "
                "VALUES(?,?,?,?,?,?,?)",
                (chat_id, user_id, username, first_name, now, now, now),
            )
            await db.execute(
                "UPDATE players SET username=?,first_name=?,last_active=? WHERE chat_id=? AND user_id=?",
                (username, first_name, now, chat_id, user_id),
            )
            await db.commit()
            return cur.rowcount > 0
        finally:
            await db.close()

    async def player(self, chat_id: int, user_id: int) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT * FROM players WHERE chat_id=? AND user_id=?", (chat_id, user_id))
            return await cur.fetchone()
        finally:
            await db.close()

    async def update_player(self, chat_id: int, user_id: int, fields: dict[str, Any]) -> None:
        allowed = {
            "xp", "coins", "last_daily", "last_question", "last_attendance", "last_active",
            "last_passive_collect", "lock_until", "economy_skill", "study_skill", "luck_skill",
            "business_skill", "resilience_skill", "consent_real_mute", "attendance_charms",
            *PLAYER_MIGRATION_COLUMNS,
        }
        if not fields or not set(fields).issubset(allowed):
            raise ValueError("Invalid player update fields")
        columns = ",".join(f"{name}=?" for name in fields)
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT coins,xp FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            previous = await cur.fetchone()
            if not previous:
                raise LookupError("Player does not exist")
            await db.execute(
                f"UPDATE players SET {columns} WHERE chat_id=? AND user_id=?",
                (*fields.values(), chat_id, user_id),
            )
            coins_delta = int(fields.get("coins", previous["coins"])) - int(previous["coins"])
            xp_delta = int(fields.get("xp", previous["xp"])) - int(previous["xp"])
            if coins_delta or xp_delta:
                await self._write_transaction(
                    db, chat_id, user_id, coins_delta=coins_delta, xp_delta=xp_delta, reason="player_update"
                )
            await db.commit()
        finally:
            await db.close()

    async def _write_transaction(
        self,
        db: aiosqlite.Connection,
        chat_id: int,
        user_id: int | None,
        *,
        coins_delta: int = 0,
        xp_delta: int = 0,
        reason: str,
        item: str | None = None,
        actor_id: int | None = None,
        details: str | None = None,
    ) -> None:
        await db.execute(
            "INSERT INTO transactions(chat_id,user_id,actor_id,coins_delta,xp_delta,item,reason,details,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (chat_id, user_id, actor_id, coins_delta, xp_delta, item, reason, details, utc_now()),
        )

    async def change_balance(
        self,
        chat_id: int,
        user_id: int,
        *,
        coins_delta: int = 0,
        xp_delta: int = 0,
        reason: str,
        actor_id: int | None = None,
    ) -> bool:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "UPDATE players SET coins=coins+?,xp=xp+? "
                "WHERE chat_id=? AND user_id=? AND coins+?>=0 AND xp+?>=0",
                (coins_delta, xp_delta, chat_id, user_id, coins_delta, xp_delta),
            )
            if not cur.rowcount:
                await db.rollback()
                return False
            await self._write_transaction(
                db, chat_id, user_id, coins_delta=coins_delta, xp_delta=xp_delta,
                reason=reason, actor_id=actor_id,
            )
            await db.commit()
            return True
        finally:
            await db.close()

    async def upgrade_skill(
        self, chat_id: int, user_id: int, skill_key: str, *, cost: int, max_level: int,
    ) -> dict[str, int | str] | None:
        if skill_key not in SKILLS or cost < 0 or max_level < 1:
            raise ValueError("Invalid skill upgrade")
        column = f"{skill_key}_skill"
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                f"SELECT coins,{column} AS level FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return None
            level = int(player["level"])
            if level >= max_level:
                await db.rollback()
                return {"status": "max", "level": level}
            if int(player["coins"]) < cost:
                await db.rollback()
                return {"status": "funds", "level": level}
            await db.execute(
                f"UPDATE players SET coins=coins-?,{column}={column}+1 WHERE chat_id=? AND user_id=?",
                (cost, chat_id, user_id),
            )
            await self._write_transaction(
                db, chat_id, user_id, coins_delta=-cost, reason="skill_upgrade", details=skill_key,
            )
            await db.commit()
            return {"status": "ok", "level": level + 1}
        finally:
            await db.close()

    async def consume_game_defense(self, chat_id: int, user_id: int, escape_roll: float) -> str:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT homework_passes,escape_skill FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return "none"
            if int(player["homework_passes"]) > 0:
                await db.execute(
                    "UPDATE players SET homework_passes=homework_passes-1 WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
                await db.commit()
                return "pass"
            chance = min(max(0, int(player["escape_skill"])) * 0.05, 0.5)
            await db.commit()
            return "escaped" if escape_roll < chance else "none"
        finally:
            await db.close()

    async def claim_daily(
        self, chat_id: int, user_id: int, *, today: str, yesterday: str, base_coins: int, base_xp: int,
        streaks_enabled: bool = True, bypass_cooldowns: bool = False,
    ) -> dict[str, int] | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT last_daily,daily_streak,xp,best_streak FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return None
            if player["last_daily"] == today and not bypass_cooldowns:
                await db.rollback()
                return {"already_claimed": 1}
            if player["last_daily"] == today and bypass_cooldowns:
                streak = max(1, int(player["daily_streak"]))
            else:
                streak = int(player["daily_streak"]) + 1 if player["last_daily"] == yesterday else 1
            if not streaks_enabled:
                streak = 1
            reward = daily_reward(base_coins, base_xp, streak) if streaks_enabled else daily_reward(base_coins, base_xp, 1)
            await db.execute(
                "UPDATE players SET last_daily=?,daily_streak=?,coins=coins+?,xp=xp+?,points=points+?,"
                "best_streak=MAX(best_streak,?) "
                "WHERE chat_id=? AND user_id=?",
                (today, streak, reward.coins, reward.xp, POINTS["daily"], streak, chat_id, user_id),
            )
            await self._write_transaction(
                db, chat_id, user_id, coins_delta=reward.coins, xp_delta=reward.xp,
                reason="daily_reward", details=f"streak={streak}",
            )
            await db.commit()
            return {
                "coins": reward.coins, "xp": reward.xp, "streak": streak,
                "total_xp": int(player["xp"]) + reward.xp, "points": POINTS["daily"],
            }
        finally:
            await db.close()

    async def create_daily_question(
        self, chat_id: int, user_id: int, *, today: str, question_json: str,
        bypass_cooldowns: bool = False,
    ) -> int | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT last_question FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player or (player["last_question"] == today and not bypass_cooldowns):
                await db.rollback()
                return None
            await db.execute(
                "UPDATE players SET last_question=? WHERE chat_id=? AND user_id=?",
                (today, chat_id, user_id),
            )
            cur = await db.execute(
                "INSERT INTO questions(chat_id,user_id,question_json,created_at) VALUES(?,?,?,?)",
                (chat_id, user_id, question_json, utc_now()),
            )
            question_id = int(cur.lastrowid)
            await db.commit()
            return question_id
        finally:
            await db.close()

    async def collect_passive_income(
        self, chat_id: int, user_id: int, *, now: datetime, cap_hours: int,
    ) -> int:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT last_passive_collect,business_skill FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return 0
            now_utc = now.astimezone(UTC)
            last = parse_time(player["last_passive_collect"]) or now_utc
            hours = max(0, (now_utc - last).total_seconds() / 3600)
            amount = passive_income(hours, int(player["business_skill"]), cap_hours=cap_hours)
            cur = await db.execute(
                "SELECT expires_at FROM active_effects WHERE chat_id=? AND user_id=? AND effect='headphones'",
                (chat_id, user_id),
            )
            headphones = await cur.fetchone()
            headphones_until = parse_time(headphones["expires_at"]) if headphones else None
            if headphones_until and headphones_until > now_utc:
                amount = round(amount * 1.5)
            if amount <= 0:
                await db.rollback()
                return 0
            await db.execute(
                "UPDATE players SET coins=coins+?,last_passive_collect=? WHERE chat_id=? AND user_id=?",
                (amount, now_utc.isoformat(timespec="seconds"), chat_id, user_id),
            )
            await self._write_transaction(
                db, chat_id, user_id, coins_delta=amount, reason="passive_income",
            )
            await db.commit()
            return amount
        finally:
            await db.close()

    async def statistics(self) -> dict[str, int]:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT COUNT(*) FROM groups")
            group_count = int((await cur.fetchone())[0])
            cur = await db.execute("SELECT COUNT(*) FROM players")
            player_count = int((await cur.fetchone())[0])
            cur = await db.execute("SELECT COALESCE(SUM(coins),0),COALESCE(SUM(xp),0) FROM players")
            totals = await cur.fetchone()
            cur = await db.execute("SELECT COUNT(*) FROM challenges WHERE status='accepted'")
            challenge_count = int((await cur.fetchone())[0])
            local_today = datetime.now(ZoneInfo("Asia/Tehran")).date().isoformat()
            cur = await db.execute("SELECT COUNT(*) FROM transactions WHERE created_at>=?", (local_today,))
            today_transactions = int((await cur.fetchone())[0])
            return {
                "groups": group_count,
                "players": player_count,
                "coins": int(totals[0]),
                "xp": int(totals[1]),
                "challenges": challenge_count,
                "transactions_today": today_transactions,
            }
        finally:
            await db.close()

    async def record_attendance(
        self,
        chat_id: int,
        user_id: int,
        *,
        now: datetime,
        roll: float,
        base_probability: float,
        reward_xp: int,
        reward_coins: int,
        bonus_xp: int = 0,
        bonus_coins: int = 0,
        escape_roll: float = 1.0,
        game_only_punishment: bool = False,
        local_hour: int,
        cooldown_seconds: int = 300,
        event_active: bool = False,
        bypass_cooldowns: bool = False,
    ) -> dict[str, Any] | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT * FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return None
            now_utc = now.astimezone(UTC)
            cur = await db.execute(
                "SELECT effect,expires_at FROM active_effects WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            effects: dict[str, datetime | None] = {}
            for row in await cur.fetchall():
                expires = parse_time(row["expires_at"])
                if expires and expires > now_utc:
                    effects[row["effect"]] = expires
            if "alarm" in effects:
                cooldown_seconds = max(60, cooldown_seconds // 2)
            last = parse_time(player["last_attendance"])
            if last and not bypass_cooldowns:
                elapsed = (now_utc - last).total_seconds()
                if elapsed < cooldown_seconds:
                    await db.rollback()
                    return {"status": "cooldown", "remaining": int(cooldown_seconds - elapsed)}

            probability = attendance_probability(base_probability, int(player["luck_skill"]))
            if "lucky_charm" in effects:
                probability = min(0.95, probability + 0.10)
            succeeded = roll < probability
            status = "success" if succeeded else "punished"
            xp_gain = reward_xp + bonus_xp if succeeded else 0
            coins_gain = reward_coins + bonus_coins if succeeded else 0
            charm_count = int(player["attendance_charms"])
            homework_passes = int(player["homework_passes"])
            if succeeded and charm_count:
                coins_gain += 20
                charm_count -= 1
            elif not succeeded and game_only_punishment and homework_passes:
                status = "protected"
                homework_passes -= 1
            elif not succeeded and game_only_punishment:
                escape_chance = min(max(0, int(player["escape_skill"])) * 0.05, 0.5)
                if escape_roll < escape_chance:
                    status = "escaped"
            survived = succeeded or status in {"protected", "escaped"}

            if succeeded and "energy" in effects:
                xp_gain = round(xp_gain * 1.2)
            if succeeded and "double_xp" in effects:
                xp_gain *= 2

            points_gain = POINTS["attendance"] if succeeded else 0
            event_participation = int(succeeded and event_active)
            await db.execute(
                "UPDATE players SET last_attendance=?,last_active=?,attendance_attempts=attendance_attempts+1,"
                "attendance_successes=attendance_successes+?,survived_attempts=survived_attempts+?,"
                "night_attendance=night_attendance+?,morning_attendance=morning_attendance+?,"
                "events_participated=events_participated+?,points=points+?,"
                "attendance_charms=?,homework_passes=?,xp=xp+?,coins=coins+? "
                "WHERE chat_id=? AND user_id=?",
                (
                    now_utc.isoformat(timespec="seconds"), now_utc.isoformat(timespec="seconds"),
                    int(succeeded), int(survived), int(0 <= local_hour < 5), int(5 <= local_hour < 8),
                    event_participation, points_gain, charm_count, homework_passes,
                    xp_gain, coins_gain, chat_id, user_id,
                ),
            )
            if xp_gain or coins_gain:
                await self._write_transaction(
                    db, chat_id, user_id, coins_delta=coins_gain, xp_delta=xp_gain,
                    reason="attendance_reward",
                )
            await db.commit()
            return {
                "status": status, "xp": xp_gain, "coins": coins_gain,
                "probability": probability, "points": points_gain,
            }
        finally:
            await db.close()

    async def record_attendance_survival(self, chat_id: int, user_id: int) -> bool:
        db = await self.connect()
        try:
            cur = await db.execute(
                "UPDATE players SET survived_attempts=survived_attempts+1 "
                "WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            await db.commit()
            return cur.rowcount == 1
        finally:
            await db.close()

    async def maybe_start_event(
        self,
        chat_id: int,
        *,
        now: datetime,
        frequency_hours: int,
        duration_minutes: int,
        reward_coins: int,
        reward_xp: int,
        event_key: str,
        chance_percent: int = 100,
    ) -> dict[str, Any] | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            now_utc = now.astimezone(UTC)
            now_string = now_utc.isoformat(timespec="seconds")
            cur = await db.execute(
                "SELECT * FROM group_events WHERE chat_id=? AND ends_at>? ORDER BY started_at DESC LIMIT 1",
                (chat_id, now_string),
            )
            active = await cur.fetchone()
            if active:
                await db.commit()
                return {"event": active, "started": False, "holiday_players": 0}
            cur = await db.execute("SELECT next_event_at FROM groups WHERE chat_id=?", (chat_id,))
            group = await cur.fetchone()
            next_at = parse_time(group["next_event_at"]) if group else None
            if next_at and now_utc < next_at:
                await db.commit()
                return None
            if chance_percent <= 0:
                await db.commit()
                return None
            if chance_percent < 100 and random.random() * 100 >= chance_percent:
                snoozed_at = (now_utc + event_retry_delay()).isoformat(timespec="seconds")
                await db.execute(
                    "UPDATE groups SET next_event_at=? WHERE chat_id=?", (snoozed_at, chat_id)
                )
                await db.commit()
                return None
            ends_at = now_utc + timedelta(minutes=max(1, duration_minutes))
            next_at = now_utc + next_event_delay(frequency_hours)
            await db.execute(
                "INSERT INTO group_events(chat_id,event_key,started_at,ends_at,reward_coins,reward_xp) "
                "VALUES(?,?,?,?,?,?)",
                (chat_id, event_key, now_string, ends_at.isoformat(timespec="seconds"), reward_coins, reward_xp),
            )
            await db.execute(
                "UPDATE groups SET next_event_at=? WHERE chat_id=?",
                (next_at.isoformat(timespec="seconds"), chat_id),
            )
            holiday_players = 0
            if event_key == "school_holiday":
                cur = await db.execute("SELECT user_id FROM players WHERE chat_id=?", (chat_id,))
                for row in await cur.fetchall():
                    await db.execute(
                        "UPDATE players SET coins=coins+?,xp=xp+? WHERE chat_id=? AND user_id=?",
                        (reward_coins, reward_xp, chat_id, row["user_id"]),
                    )
                    await self._write_transaction(
                        db, chat_id, int(row["user_id"]), coins_delta=reward_coins, xp_delta=reward_xp,
                        reason="school_holiday",
                    )
                    holiday_players += 1
            cur = await db.execute("SELECT * FROM group_events WHERE id=last_insert_rowid()")
            event = await cur.fetchone()
            await db.commit()
            return {
                "event": event, "started": True, "holiday_players": holiday_players,
                "next_event_at": next_at.isoformat(timespec="seconds"),
            }
        finally:
            await db.close()

    async def active_event(self, chat_id: int, *, now: datetime | None = None) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT * FROM group_events WHERE chat_id=? AND ends_at>? ORDER BY started_at DESC LIMIT 1",
                (chat_id, (now or datetime.now(UTC)).astimezone(UTC).isoformat(timespec="seconds")),
            )
            return await cur.fetchone()
        finally:
            await db.close()

    async def record_interaction(self, chat_id: int, user_id: int, other_user_id: int) -> int:
        if user_id == other_user_id:
            return 0
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            now = utc_now()
            await db.execute(
                "INSERT OR IGNORE INTO social_interactions(chat_id,user_id,other_user_id,created_at) VALUES(?,?,?,?)",
                (chat_id, user_id, other_user_id, now),
            )
            await db.execute(
                "INSERT OR IGNORE INTO social_interactions(chat_id,user_id,other_user_id,created_at) VALUES(?,?,?,?)",
                (chat_id, other_user_id, user_id, now),
            )
            cur = await db.execute(
                "SELECT COUNT(*) FROM social_interactions WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            count = int((await cur.fetchone())[0])
            await db.commit()
            return count
        finally:
            await db.close()

    async def unlock_achievement(self, chat_id: int, user_id: int, achievement_id: str) -> bool:
        achievement = ACHIEVEMENTS.get(achievement_id)
        if not achievement:
            return False
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "INSERT OR IGNORE INTO player_achievements(chat_id,user_id,achievement_id,unlocked_at) "
                "VALUES(?,?,?,?)",
                (chat_id, user_id, achievement_id, utc_now()),
            )
            if not cur.rowcount:
                await db.rollback()
                return False
            xp, coins = int(achievement["xp"]), int(achievement["coins"])
            await db.execute(
                "UPDATE players SET xp=xp+?,coins=coins+? WHERE chat_id=? AND user_id=?",
                (xp, coins, chat_id, user_id),
            )
            title_id = str(achievement["title"])
            await db.execute(
                "INSERT OR IGNORE INTO player_titles(chat_id,user_id,title_id,unlocked_at) VALUES(?,?,?,?)",
                (chat_id, user_id, title_id, utc_now()),
            )
            await self._write_transaction(
                db, chat_id, user_id, xp_delta=xp, coins_delta=coins,
                reason="achievement", details=achievement_id,
            )
            await db.commit()
            return True
        finally:
            await db.close()

    async def unlocked_achievements(self, chat_id: int, user_id: int) -> list[str]:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT achievement_id FROM player_achievements WHERE chat_id=? AND user_id=? ORDER BY unlocked_at",
                (chat_id, user_id),
            )
            return [str(row["achievement_id"]) for row in await cur.fetchall()]
        finally:
            await db.close()

    async def social_count(self, chat_id: int, user_id: int) -> int:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT COUNT(*) FROM social_interactions WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            return int((await cur.fetchone())[0])
        finally:
            await db.close()

    async def equip_title(self, chat_id: int, user_id: int, title_id: str | None) -> bool:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            if title_id is not None:
                cur = await db.execute(
                    "SELECT 1 FROM player_titles WHERE chat_id=? AND user_id=? AND title_id=?",
                    (chat_id, user_id, title_id),
                )
                if not await cur.fetchone():
                    await db.rollback()
                    return False
            cur = await db.execute(
                "UPDATE players SET equipped_title=? WHERE chat_id=? AND user_id=?",
                (title_id, chat_id, user_id),
            )
            if not cur.rowcount:
                await db.rollback()
                return False
            await db.commit()
            return True
        finally:
            await db.close()

    async def player_tags(self, chat_id: int, user_id: int) -> list[str]:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT tag_id FROM player_tags WHERE chat_id=? AND user_id=? ORDER BY unlocked_at",
                (chat_id, user_id),
            )
            return [str(row["tag_id"]) for row in await cur.fetchall()]
        finally:
            await db.close()

    async def grant_tag(self, chat_id: int, user_id: int, tag_id: str) -> bool:
        if tag_id not in TAGS:
            return False
        db = await self.connect()
        try:
            cur = await db.execute(
                "INSERT OR IGNORE INTO player_tags(chat_id,user_id,tag_id,unlocked_at) VALUES(?,?,?,?)",
                (chat_id, user_id, tag_id, utc_now()),
            )
            await db.commit()
            return cur.rowcount > 0
        finally:
            await db.close()

    async def equip_tag(self, chat_id: int, user_id: int, tag_id: str | None) -> bool:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            if tag_id is not None:
                cur = await db.execute(
                    "SELECT 1 FROM player_tags WHERE chat_id=? AND user_id=? AND tag_id=?",
                    (chat_id, user_id, tag_id),
                )
                if not await cur.fetchone():
                    await db.rollback()
                    return False
            cur = await db.execute(
                "UPDATE players SET equipped_tag=? WHERE chat_id=? AND user_id=?",
                (tag_id, chat_id, user_id),
            )
            if not cur.rowcount:
                await db.rollback()
                return False
            await db.commit()
            return True
        finally:
            await db.close()

    async def clear_cooldowns(self, chat_id: int, user_id: int | None = None) -> int:
        """Owner power: reset attendance/question/challenge/daily timers for one player or everyone."""
        db = await self.connect()
        try:
            query = (
                "UPDATE players SET last_attendance=NULL,last_question=NULL,last_challenge_at=NULL,"
                "last_daily=NULL,lock_until=NULL WHERE chat_id=?"
            )
            params: tuple[Any, ...] = (chat_id,)
            if user_id is not None:
                query += " AND user_id=?"
                params += (user_id,)
            cur = await db.execute(query, params)
            await db.commit()
            return cur.rowcount
        finally:
            await db.close()

    async def set_skill_level(self, chat_id: int, user_id: int, skill_key: str, level: int) -> bool:
        if skill_key not in SKILLS or not 0 <= level <= 10:
            raise ValueError("Invalid skill level")
        column = f"{skill_key}_skill"
        db = await self.connect()
        try:
            cur = await db.execute(
                f"UPDATE players SET {column}=? WHERE chat_id=? AND user_id=?",
                (level, chat_id, user_id),
            )
            await db.commit()
            return cur.rowcount == 1
        finally:
            await db.close()

    async def start_event_now(
        self, chat_id: int, event_key: str, *, duration_minutes: int, reward_coins: int, reward_xp: int,
        frequency_hours: int = 24,
    ) -> dict[str, Any] | None:
        """Owner power: force-start an event immediately, bypassing the frequency gate."""
        if event_key not in GROUP_EVENTS:
            return None
        now = datetime.now(UTC)
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            ends_at = now + timedelta(minutes=max(1, duration_minutes))
            next_at = now + next_event_delay(frequency_hours)
            await db.execute(
                "INSERT INTO group_events(chat_id,event_key,started_at,ends_at,reward_coins,reward_xp) "
                "VALUES(?,?,?,?,?,?)",
                (
                    chat_id, event_key, now.isoformat(timespec="seconds"),
                    ends_at.isoformat(timespec="seconds"), reward_coins, reward_xp,
                ),
            )
            await db.execute(
                "UPDATE groups SET next_event_at=? WHERE chat_id=?",
                (next_at.isoformat(timespec="seconds"), chat_id),
            )
            holiday_players = 0
            if event_key == "school_holiday":
                cur = await db.execute("SELECT user_id FROM players WHERE chat_id=?", (chat_id,))
                for row in await cur.fetchall():
                    await db.execute(
                        "UPDATE players SET coins=coins+?,xp=xp+? WHERE chat_id=? AND user_id=?",
                        (reward_coins, reward_xp, chat_id, row["user_id"]),
                    )
                    await self._write_transaction(
                        db, chat_id, int(row["user_id"]), coins_delta=reward_coins, xp_delta=reward_xp,
                        reason="school_holiday",
                    )
                    holiday_players += 1
            cur = await db.execute("SELECT * FROM group_events WHERE id=last_insert_rowid()")
            event = await cur.fetchone()
            await db.commit()
            return {
                "event": event, "started": True, "holiday_players": holiday_players,
                "next_event_at": next_at.isoformat(timespec="seconds"),
            }
        finally:
            await db.close()

    async def active_effect(self, chat_id: int, user_id: int, effect: str) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT * FROM active_effects WHERE chat_id=? AND user_id=? AND effect=?",
                (chat_id, user_id, effect),
            )
            row = await cur.fetchone()
            if row and row["expires_at"] and parse_time(row["expires_at"]) <= datetime.now(UTC):
                return None
            return row
        finally:
            await db.close()

    async def player_statistics(self, chat_id: int, user_id: int) -> dict[str, int]:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT attendance_attempts,attendance_successes,survived_attempts,daily_streak,"
                "challenge_wins,challenge_losses,questions_correct,events_participated,items_bought,"
                "morning_attendance,night_attendance,best_streak,points "
                "FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            player = await cur.fetchone()
            if not player:
                return {}
            cur = await db.execute(
                "SELECT COUNT(*) FROM player_achievements WHERE chat_id=? AND user_id=?",
                (chat_id, user_id),
            )
            achievements = int((await cur.fetchone())[0])
            stats = {name: int(player[name]) for name in (
                "attendance_attempts", "attendance_successes", "survived_attempts", "daily_streak",
                "challenge_wins", "challenge_losses", "questions_correct", "events_participated",
                "items_bought", "morning_attendance", "night_attendance", "best_streak", "points",
            )}
            stats["achievements"] = achievements
            return stats
        finally:
            await db.close()

    async def player_titles(self, chat_id: int, user_id: int) -> list[str]:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT title_id FROM player_titles WHERE chat_id=? AND user_id=? ORDER BY unlocked_at",
                (chat_id, user_id),
            )
            return [str(row["title_id"]) for row in await cur.fetchall()]
        finally:
            await db.close()

    async def leaderboard(
        self, chat_id: int, limit: int = 10, offset: int = 0, category: str = "xp",
    ) -> list[aiosqlite.Row]:
        order_by = {
            "xp": "p.xp DESC,p.coins DESC",
            "level": "p.xp DESC,p.coins DESC",
            "coins": "p.coins DESC,p.xp DESC",
            "attendance": "p.attendance_successes DESC,p.xp DESC",
            "streak": "p.daily_streak DESC,p.xp DESC",
            "achievements": "achievement_count DESC,p.xp DESC",
            "pvp": "p.challenge_wins DESC,p.xp DESC",
            "points": "p.points DESC,p.xp DESC",
        }
        if category not in order_by:
            raise ValueError("Unknown leaderboard category")
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT p.user_id,p.first_name,p.xp,p.coins,p.points,p.daily_streak,p.attendance_attempts,"
                "p.attendance_successes,p.challenge_wins,p.equipped_title,p.equipped_tag,"
                "(SELECT COUNT(*) FROM player_achievements a "
                "WHERE a.chat_id=p.chat_id AND a.user_id=p.user_id) AS achievement_count "
                f"FROM players p WHERE p.chat_id=? ORDER BY {order_by[category]} LIMIT ? OFFSET ?",
                (chat_id, limit, offset),
            )
            return await cur.fetchall()
        finally:
            await db.close()

    async def question(self, question_id: int) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT * FROM questions WHERE id=?", (question_id,))
            return await cur.fetchone()
        finally:
            await db.close()

    async def resolve_question(
        self,
        question_id: int,
        chat_id: int,
        user_id: int,
        *,
        correct: bool,
        reward_xp: int,
        reward_coins: int,
        event_bonus_xp: int = 0,
    ) -> dict[str, int] | None:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "SELECT answered FROM questions WHERE id=? AND chat_id=? AND user_id=?",
                (question_id, chat_id, user_id),
            )
            question = await cur.fetchone()
            if not question or question["answered"]:
                await db.rollback()
                return None
            await db.execute("UPDATE questions SET answered=1 WHERE id=?", (question_id,))
            cur = await db.execute(
                "UPDATE players SET last_active=? WHERE chat_id=? AND user_id=?",
                (utc_now(), chat_id, user_id),
            )
            if not cur.rowcount:
                await db.rollback()
                return None
            xp_gain = 0
            coins_gain = 0
            if correct:
                cur = await db.execute(
                    "SELECT xp,golden_pen_charges FROM players WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
                player = await cur.fetchone()
                if not player:
                    await db.rollback()
                    return None
                xp_gain = reward_xp + event_bonus_xp
                coins_gain = reward_coins
                charges = int(player["golden_pen_charges"])
                if charges:
                    xp_gain *= 2
                    coins_gain *= 2
                    await db.execute(
                        "UPDATE players SET golden_pen_charges=golden_pen_charges-1 "
                        "WHERE chat_id=? AND user_id=?",
                        (chat_id, user_id),
                    )
                cur = await db.execute(
                    "SELECT effect,expires_at FROM active_effects WHERE chat_id=? AND user_id=? "
                    "AND effect IN ('energy','double_xp')",
                    (chat_id, user_id),
                )
                now_utc = datetime.now(UTC)
                active = {
                    row["effect"] for row in await cur.fetchall()
                    if (expires := parse_time(row["expires_at"])) and expires > now_utc
                }
                if "energy" in active:
                    xp_gain = round(xp_gain * 1.2)
                if "double_xp" in active:
                    xp_gain *= 2
                await db.execute(
                    "UPDATE players SET xp=xp+?,coins=coins+?,questions_correct=questions_correct+1,"
                    "points=points+? WHERE chat_id=? AND user_id=?",
                    (xp_gain, coins_gain, POINTS["question"], chat_id, user_id),
                )
                await self._write_transaction(
                    db, chat_id, user_id, xp_delta=xp_gain, coins_delta=coins_gain,
                    reason="daily_question",
                )
            await db.commit()
            return {"xp": xp_gain, "coins": coins_gain, "correct": int(correct)}
        finally:
            await db.close()

    async def create_challenge(
        self, chat_id: int, challenger_id: int, target_id: int, *, bypass_cooldowns: bool = False,
    ) -> int:
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            now = datetime.now(UTC)
            cur = await db.execute(
                "SELECT last_challenge_at FROM players WHERE chat_id=? AND user_id=?",
                (chat_id, challenger_id),
            )
            player = await cur.fetchone()
            if not player:
                await db.rollback()
                return 0
            last_challenge = parse_time(player["last_challenge_at"])
            if (
                last_challenge
                and (now - last_challenge).total_seconds() < 6 * 3600
                and not bypass_cooldowns
            ):
                await db.rollback()
                return 0
            if not bypass_cooldowns:
                cur = await db.execute(
                    "SELECT 1 FROM challenges WHERE chat_id=? AND challenger_id=? AND target_id=? "
                    "AND created_at>=? LIMIT 1",
                    (chat_id, challenger_id, target_id, (now - timedelta(hours=24)).isoformat(timespec="seconds")),
                )
                if await cur.fetchone():
                    await db.rollback()
                    return 0
            cur = await db.execute(
                "INSERT INTO challenges(chat_id,challenger_id,target_id,created_at) VALUES(?,?,?,?)",
                (chat_id, challenger_id, target_id, now.isoformat(timespec="seconds")),
            )
            await db.execute(
                "UPDATE players SET last_challenge_at=? WHERE chat_id=? AND user_id=?",
                (now.isoformat(timespec="seconds"), chat_id, challenger_id),
            )
            await db.execute(
                "INSERT OR IGNORE INTO social_interactions(chat_id,user_id,other_user_id,created_at) VALUES(?,?,?,?)",
                (chat_id, challenger_id, target_id, now.isoformat(timespec="seconds")),
            )
            await db.execute(
                "INSERT OR IGNORE INTO social_interactions(chat_id,user_id,other_user_id,created_at) VALUES(?,?,?,?)",
                (chat_id, target_id, challenger_id, now.isoformat(timespec="seconds")),
            )
            await db.commit()
            return int(cur.lastrowid)
        finally:
            await db.close()

    async def challenge(self, challenge_id: int) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT * FROM challenges WHERE id=?", (challenge_id,))
            return await cur.fetchone()
        finally:
            await db.close()

    async def finish_challenge(self, challenge_id: int, status: str) -> bool:
        if status not in {"declined", "cancelled"}:
            raise ValueError("Invalid challenge status")
        db = await self.connect()
        try:
            cur = await db.execute("UPDATE challenges SET status=? WHERE id=? AND status='pending'", (status, challenge_id))
            await db.commit()
            return cur.rowcount > 0
        finally:
            await db.close()


    async def add_inventory(self, chat_id: int, user_id: int, item: str, quantity: int = 1) -> None:
        db = await self.connect()
        try:
            await db.execute(
                "INSERT INTO inventory(chat_id,user_id,item,quantity) VALUES(?,?,?,?) "
                "ON CONFLICT(chat_id,user_id,item) DO UPDATE SET quantity=quantity+excluded.quantity",
                (chat_id, user_id, item, quantity),
            )
            await db.commit()
        finally:
            await db.close()

    async def purchase_item(self, chat_id: int, user_id: int, item: str) -> bool:
        definition = ITEMS.get(item)
        if not definition:
            return False
        cost = int(definition["cost"])
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            tag_id = tag_id_from_item(item)
            if tag_id:
                cur = await db.execute(
                    "SELECT 1 FROM player_tags WHERE chat_id=? AND user_id=? AND tag_id=?",
                    (chat_id, user_id, tag_id),
                )
                if await cur.fetchone():
                    await db.rollback()
                    return False
                cur = await db.execute(
                    "SELECT 1 FROM inventory WHERE chat_id=? AND user_id=? AND item=? AND quantity>0",
                    (chat_id, user_id, item),
                )
                if await cur.fetchone():
                    await db.rollback()
                    return False
            cur = await db.execute(
                "UPDATE players SET coins=coins-?,items_bought=items_bought+1 "
                "WHERE chat_id=? AND user_id=? AND coins>=?",
                (cost, chat_id, user_id, cost),
            )
            if not cur.rowcount:
                await db.rollback()
                return False
            await db.execute(
                "INSERT INTO inventory(chat_id,user_id,item,quantity) VALUES(?,?,?,1) "
                "ON CONFLICT(chat_id,user_id,item) DO UPDATE SET quantity=quantity+1",
                (chat_id, user_id, item),
            )
            await self._write_transaction(
                db, chat_id, user_id, coins_delta=-cost, item=item, reason="item_purchase",
            )
            await db.commit()
            return True
        finally:
            await db.close()

    async def use_item(self, chat_id: int, user_id: int, item: str) -> dict[str, Any] | None:
        if item not in ITEMS:
            return None
        db = await self.connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute(
                "UPDATE inventory SET quantity=quantity-1 "
                "WHERE chat_id=? AND user_id=? AND item=? AND quantity>0",
                (chat_id, user_id, item),
            )
            if not cur.rowcount:
                await db.rollback()
                return None
            await db.execute(
                "DELETE FROM inventory WHERE chat_id=? AND user_id=? AND item=? AND quantity<=0",
                (chat_id, user_id, item),
            )
            xp_gain = {"coffee": 15, "notebook": 30, "snack": 8, "pizza": 50, "book": 100}.get(item, 0)
            coins_gain = 0
            effect_name: str | None = None
            effect_hours = 0
            effect_cap_hours = 0
            detail = ""
            if item == "charm":
                await db.execute(
                    "UPDATE players SET attendance_charms=attendance_charms+1 WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
            elif item == "pizza":
                coins_gain = 20
            elif item == "lottery":
                coins_gain = random.randint(100, 500)
                detail = f"prize={coins_gain}"
            elif item in {"energy", "double_xp", "lucky_charm", "headphones", "alarm"}:
                effect_name = item
                if item == "energy":
                    effect_hours, effect_cap_hours = 24, 48
                elif item == "double_xp":
                    effect_hours, effect_cap_hours = 1, 3
                else:
                    effect_hours, effect_cap_hours = 24, 48
            elif item in {"pass", "shield"}:
                amount = 3 if item == "shield" else 1
                await db.execute(
                    "UPDATE players SET homework_passes=MIN(homework_passes+?,10) WHERE chat_id=? AND user_id=?",
                    (amount, chat_id, user_id),
                )
            elif item == "pen":
                await db.execute(
                    "UPDATE players SET golden_pen_charges=MIN(golden_pen_charges+1,10) "
                    "WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
            elif item == "vip":
                await db.execute(
                    "UPDATE players SET vip_card=1 WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
                await db.execute(
                    "INSERT OR IGNORE INTO player_titles(chat_id,user_id,title_id,unlocked_at) VALUES(?,?,?,?)",
                    (chat_id, user_id, "vip", utc_now()),
                )
            elif (tag_id := tag_id_from_item(item)) is not None:
                await db.execute(
                    "INSERT OR IGNORE INTO player_tags(chat_id,user_id,tag_id,unlocked_at) VALUES(?,?,?,?)",
                    (chat_id, user_id, tag_id, utc_now()),
                )
                detail = f"tag={tag_id}"
            if effect_name:
                now = datetime.now(UTC)
                cur = await db.execute(
                    "SELECT expires_at FROM active_effects WHERE chat_id=? AND user_id=? AND effect=?",
                    (chat_id, user_id, effect_name),
                )
                current = await cur.fetchone()
                expiry = parse_time(current["expires_at"]) if current else None
                start = expiry if expiry and expiry > now else now
                end = min(start + timedelta(hours=effect_hours), now + timedelta(hours=effect_cap_hours))
                await db.execute(
                    "INSERT INTO active_effects(chat_id,user_id,effect,expires_at,charges) VALUES(?,?,?,?,0) "
                    "ON CONFLICT(chat_id,user_id,effect) DO UPDATE SET expires_at=excluded.expires_at",
                    (chat_id, user_id, effect_name, end.isoformat(timespec="seconds")),
                )
                detail = f"until={end.isoformat(timespec='seconds')}"
            if xp_gain or coins_gain:
                await db.execute(
                    "UPDATE players SET xp=xp+?,coins=coins+? WHERE chat_id=? AND user_id=?",
                    (xp_gain, coins_gain, chat_id, user_id),
                )
            await self._write_transaction(
                db, chat_id, user_id, xp_delta=xp_gain, coins_delta=coins_gain, item=item,
                reason="item_use", details=detail or None,
            )
            await db.commit()
            return {"xp": xp_gain, "coins": coins_gain, "effect": effect_name, "detail": detail}
        finally:
            await db.close()

    async def inventory(self, chat_id: int, user_id: int) -> dict[str, int]:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT item,quantity FROM inventory WHERE chat_id=? AND user_id=?", (chat_id, user_id))
            return {row["item"]: int(row["quantity"]) for row in await cur.fetchall()}
        finally:
            await db.close()

    async def consume_inventory(self, chat_id: int, user_id: int, item: str) -> bool:
        db = await self.connect()
        try:
            cur = await db.execute(
                "UPDATE inventory SET quantity=quantity-1 WHERE chat_id=? AND user_id=? AND item=? AND quantity>0",
                (chat_id, user_id, item),
            )
            await db.execute("DELETE FROM inventory WHERE chat_id=? AND user_id=? AND item=? AND quantity<=0", (chat_id, user_id, item))
            await db.commit()
            return cur.rowcount > 0
        finally:
            await db.close()

    async def reset_real_mute_consents(self, chat_id: int) -> None:
        """Require players to re-accept whenever mute policy is enabled or its duration changes."""
        db = await self.connect()
        try:
            await db.execute("UPDATE players SET consent_real_mute=0 WHERE chat_id=?", (chat_id,))
            await db.commit()
        finally:
            await db.close()

    async def audit(self, chat_id: int, action: str, actor_id: int | None = None,
                    target_id: int | None = None, details: str | None = None) -> None:
        db = await self.connect()
        try:
            await db.execute(
                "INSERT INTO audit_log(chat_id,actor_id,target_id,action,details,created_at) VALUES(?,?,?,?,?,?)",
                (chat_id, actor_id, target_id, action, details, utc_now()),
            )
            await db.commit()
        finally:
            await db.close()


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed
    except ValueError:
        return None


def next_event_delay(frequency_hours: int, *, rng: random.Random | None = None) -> timedelta:
    """Random gap before the next natural event: 1x–2x the configured frequency."""
    return timedelta(hours=max(1, frequency_hours) * (1 + (rng or random).random()))


def event_retry_delay(*, rng: random.Random | None = None) -> timedelta:
    """Snooze after a missed chance roll so commands don't re-roll constantly."""
    return timedelta(hours=6 + (rng or random).random() * 12)
