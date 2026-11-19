import asyncio
import sqlite3
from datetime import date, timedelta

from bot.database import Database


def test_daily_claim_is_atomic_and_streaks_reset_after_a_missed_day(tmp_path):
    async def scenario():
        db = Database(tmp_path / "daily.sqlite3")
        await db.init()
        await db.register_group(-1001, "Test")
        await db.join_player(-1001, 101, None, "Student")
        today = date(2026, 11, 19)
        first, duplicate = await asyncio.gather(
            db.claim_daily(
                -1001, 101, today=today.isoformat(), yesterday=(today - timedelta(days=1)).isoformat(),
                base_coins=35, base_xp=20,
            ),
            db.claim_daily(
                -1001, 101, today=today.isoformat(), yesterday=(today - timedelta(days=1)).isoformat(),
                base_coins=35, base_xp=20,
            ),
        )
        assert sum(bool(result and result.get("already_claimed")) for result in (first, duplicate)) == 1
        assert sum(bool(result and result.get("streak") == 1) for result in (first, duplicate)) == 1

        next_day = today + timedelta(days=1)
        second = await db.claim_daily(
            -1001, 101, today=next_day.isoformat(), yesterday=today.isoformat(),
            base_coins=35, base_xp=20,
        )
        assert second and second["streak"] == 2
        missed_day = next_day + timedelta(days=2)
        reset = await db.claim_daily(
            -1001, 101, today=missed_day.isoformat(), yesterday=(missed_day - timedelta(days=1)).isoformat(),
            base_coins=35, base_xp=20,
        )
        assert reset and reset["streak"] == 1

    asyncio.run(scenario())


def test_question_issue_and_reward_cannot_be_claimed_twice(tmp_path):
    async def scenario():
        db = Database(tmp_path / "questions.sqlite3")
        await db.init()
        await db.register_group(-1002, "Test")
        await db.join_player(-1002, 102, None, "Student")
        question_id = await db.create_daily_question(
            -1002, 102, today="2026-11-19", question_json='{"q":"test","options":["a","b"],"a":0}'
        )
        duplicate_question = await db.create_daily_question(
            -1002, 102, today="2026-11-19", question_json='{"q":"test","options":["a","b"],"a":0}'
        )
        assert question_id is not None
        assert duplicate_question is None
        reward = await db.resolve_question(
            question_id, -1002, 102, correct=True, reward_xp=25, reward_coins=8
        )
        duplicate_reward = await db.resolve_question(
            question_id, -1002, 102, correct=True, reward_xp=25, reward_coins=8
        )
        assert reward == {"xp": 25, "coins": 8, "correct": 1}
        assert duplicate_reward is None

    asyncio.run(scenario())


def test_item_purchases_and_use_are_transactional(tmp_path):
    async def scenario():
        db = Database(tmp_path / "items.sqlite3")
        await db.init()
        await db.register_group(-1003, "Test")
        await db.join_player(-1003, 103, None, "Student")
        await db.update_player(-1003, 103, {"coins": 100})
        results = await asyncio.gather(
            db.purchase_item(-1003, 103, "energy"),
            db.purchase_item(-1003, 103, "energy"),
        )
        assert sum(results) == 1
        assert await db.use_item(-1003, 103, "energy")
        assert not await db.use_item(-1003, 103, "energy")
        player = await db.player(-1003, 103)
        assert player["coins"] == 30
        assert await db.active_effect(-1003, 103, "energy")
        db_conn = await db.connect()
        try:
            cursor = await db_conn.execute(
                "SELECT COUNT(*) FROM transactions WHERE chat_id=? AND user_id=? AND reason='item_purchase'",
                (-1003, 103),
            )
            assert (await cursor.fetchone())[0] == 1
        finally:
            await db_conn.close()

    asyncio.run(scenario())


def test_additive_migration_preserves_existing_player_balances_and_is_repeatable(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE groups(chat_id INTEGER PRIMARY KEY,title TEXT NOT NULL,added_at TEXT NOT NULL);
            INSERT INTO groups VALUES(-1004,'Legacy','2026-01-01T00:00:00+00:00');
            CREATE TABLE players(
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                xp INTEGER NOT NULL DEFAULT 0,
                coins INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(chat_id,user_id)
            );
            INSERT INTO players(chat_id,user_id,xp,coins) VALUES(-1004,104,731,264);
            """
        )
        connection.commit()
    finally:
        connection.close()

    async def scenario():
        db = Database(path)
        await db.init()
        await db.init()
        player = await db.player(-1004, 104)
        assert player["xp"] == 731
        assert player["coins"] == 264
        connection = await db.connect()
        try:
            cursor = await connection.execute("PRAGMA user_version")
            assert (await cursor.fetchone())[0] == 2
            cursor = await connection.execute("PRAGMA table_info(players)")
            columns = {row["name"] for row in await cursor.fetchall()}
            assert {
                "daily_streak", "attendance_attempts", "survived_attempts", "escape_skill", "charisma_skill"
            } <= columns
        finally:
            await connection.close()

    asyncio.run(scenario())
