from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite


DEFAULT_SETTINGS: dict[str, Any] = {
    "game_enabled": "1",
    "pvp_enabled": "1",
    "real_mutes_enabled": "0",
    "bot_lockout_enabled": "1",
    "bot_lockout_minutes": "10",
    "real_mute_minutes": "3",
    "daily_coins": "35",
    "daily_xp": "20",
    "passive_cap_hours": "12",
}


class Database:
    def __init__(self, path: Path):
        self.path = path

    async def connect(self) -> aiosqlite.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = await aiosqlite.connect(self.path)
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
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
                    added_at TEXT NOT NULL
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
                CREATE INDEX IF NOT EXISTS idx_players_leaderboard ON players(chat_id, xp DESC, coins DESC);
                CREATE INDEX IF NOT EXISTS idx_questions_player ON questions(chat_id, user_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_challenges_pending ON challenges(chat_id, target_id, status);
                """
            )
            # Tiny additive migrations keep existing databases usable across updates.
            cur = await db.execute("PRAGMA table_info(players)")
            existing_columns = {row["name"] for row in await cur.fetchall()}
            if "consent_real_mute" not in existing_columns:
                await db.execute("ALTER TABLE players ADD COLUMN consent_real_mute INTEGER NOT NULL DEFAULT 0")
            if "attendance_charms" not in existing_columns:
                await db.execute("ALTER TABLE players ADD COLUMN attendance_charms INTEGER NOT NULL DEFAULT 0")
            await db.commit()
        finally:
            await db.close()

    async def register_group(self, chat_id: int, title: str) -> None:
        db = await self.connect()
        try:
            await db.execute(
                "INSERT INTO groups(chat_id,title,added_at) VALUES(?,?,?) "
                "ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title",
                (chat_id, title, utc_now()),
            )
            for key, value in DEFAULT_SETTINGS.items():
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
        }
        if not fields or not set(fields).issubset(allowed):
            raise ValueError("Invalid player update fields")
        columns = ",".join(f"{name}=?" for name in fields)
        db = await self.connect()
        try:
            await db.execute(
                f"UPDATE players SET {columns} WHERE chat_id=? AND user_id=?",
                (*fields.values(), chat_id, user_id),
            )
            await db.commit()
        finally:
            await db.close()

    async def leaderboard(self, chat_id: int, limit: int = 10) -> list[aiosqlite.Row]:
        db = await self.connect()
        try:
            cur = await db.execute(
                "SELECT user_id,first_name,xp,coins FROM players WHERE chat_id=? ORDER BY xp DESC,coins DESC LIMIT ?",
                (chat_id, limit),
            )
            return await cur.fetchall()
        finally:
            await db.close()

    async def create_question(self, chat_id: int, user_id: int, question_json: str) -> int:
        db = await self.connect()
        try:
            cur = await db.execute(
                "INSERT INTO questions(chat_id,user_id,question_json,created_at) VALUES(?,?,?,?)",
                (chat_id, user_id, question_json, utc_now()),
            )
            await db.commit()
            return int(cur.lastrowid)
        finally:
            await db.close()

    async def question(self, question_id: int) -> aiosqlite.Row | None:
        db = await self.connect()
        try:
            cur = await db.execute("SELECT * FROM questions WHERE id=?", (question_id,))
            return await cur.fetchone()
        finally:
            await db.close()

    async def answer_question(self, question_id: int) -> bool:
        db = await self.connect()
        try:
            cur = await db.execute("UPDATE questions SET answered=1 WHERE id=? AND answered=0", (question_id,))
            await db.commit()
            return cur.rowcount > 0
        finally:
            await db.close()

    async def create_challenge(self, chat_id: int, challenger_id: int, target_id: int) -> int:
        db = await self.connect()
        try:
            cur = await db.execute(
                "INSERT INTO challenges(chat_id,challenger_id,target_id,created_at) VALUES(?,?,?,?)",
                (chat_id, challenger_id, target_id, utc_now()),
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
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None
