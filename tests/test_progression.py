import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.database import Database, parse_time
from bot.handlers.owner import owner_adjust, owner_toggle
from bot.progression import ensure_group_event


def test_attendance_attempt_is_cooldown_safe_and_defenses_are_consumed_once(tmp_path):
    async def scenario():
        db = Database(tmp_path / "attendance.sqlite3")
        await db.init()
        await db.register_group(-1010, "Test")
        await db.join_player(-1010, 110, None, "Student")
        now = datetime(2026, 11, 19, 10, tzinfo=UTC)
        first = await db.record_attendance(
            -1010, 110, now=now, roll=0.0, base_probability=0.5,
            reward_xp=15, reward_coins=12, escape_roll=1.0, local_hour=10,
        )
        duplicate = await db.record_attendance(
            -1010, 110, now=now + timedelta(seconds=1), roll=0.0, base_probability=0.5,
            reward_xp=15, reward_coins=12, escape_roll=1.0, local_hour=10,
        )
        assert first and first["status"] == "success"
        assert duplicate and duplicate["status"] == "cooldown"
        await db.update_player(-1010, 110, {"escape_skill": 10, "homework_passes": 1})
        protected = await db.record_attendance(
            -1010, 110, now=now + timedelta(seconds=301), roll=1.0, base_probability=0.5,
            reward_xp=15, reward_coins=12, escape_roll=0.99, game_only_punishment=True, local_hour=10,
        )
        escaped = await db.record_attendance(
            -1010, 110, now=now + timedelta(seconds=602), roll=1.0, base_probability=0.5,
            reward_xp=15, reward_coins=12, escape_roll=0.1, game_only_punishment=True, local_hour=10,
        )
        assert protected and protected["status"] == "protected"
        assert escaped and escaped["status"] == "escaped"
        player = await db.player(-1010, 110)
        assert player["attendance_attempts"] == 3
        assert player["attendance_successes"] == 1
        assert player["survived_attempts"] == 3
        assert player["homework_passes"] == 0

    asyncio.run(scenario())


def test_survival_after_failed_real_mute_fallback_counts_toward_achievement(tmp_path):
    async def scenario():
        db = Database(tmp_path / "fallback.sqlite3")
        await db.init()
        await db.register_group(-1013, "Test")
        await db.join_player(-1013, 113, None, "Student")
        now = datetime(2026, 11, 19, 10, tzinfo=UTC)
        outcome = await db.record_attendance(
            -1013, 113, now=now, roll=1.0, base_probability=0.5,
            reward_xp=15, reward_coins=12, game_only_punishment=False, local_hour=10,
        )
        assert outcome and outcome["status"] == "punished"
        assert await db.record_attendance_survival(-1013, 113)
        player = await db.player(-1013, 113)
        assert player["survived_attempts"] == 1

    asyncio.run(scenario())


def test_group_events_are_timed_and_holiday_rewards_are_one_time(tmp_path):
    async def scenario():
        db = Database(tmp_path / "events.sqlite3")
        await db.init()
        await db.register_group(-1011, "Test")
        await db.join_player(-1011, 111, None, "One")
        await db.join_player(-1011, 112, None, "Two")
        now = datetime(2026, 11, 19, 10, tzinfo=UTC)
        started = await db.maybe_start_event(
            -1011, now=now, frequency_hours=24, duration_minutes=60,
            reward_coins=10, reward_xp=15, event_key="school_holiday",
        )
        assert started and started["started"] and started["holiday_players"] == 2
        for user_id in (111, 112):
            player = await db.player(-1011, user_id)
            assert player["coins"] == 10 and player["xp"] == 15
        active = await db.active_event(-1011, now=now + timedelta(minutes=10))
        assert active and active["event_key"] == "school_holiday"
        duplicate = await db.maybe_start_event(
            -1011, now=now + timedelta(minutes=10), frequency_hours=24, duration_minutes=60,
            reward_coins=10, reward_xp=15, event_key="school_holiday",
        )
        assert duplicate and not duplicate["started"]
        player = await db.player(-1011, 111)
        assert player["coins"] == 10 and player["xp"] == 15

    asyncio.run(scenario())


def test_events_use_random_gap_and_chance(tmp_path, monkeypatch):
    async def scenario():
        db = Database(tmp_path / "random_events.sqlite3")
        await db.init()
        await db.register_group(-1020, "Test")
        now = datetime(2026, 11, 20, 10, tzinfo=UTC)
        params = {
            "frequency_hours": 24, "duration_minutes": 60, "reward_coins": 10, "reward_xp": 15,
            "event_key": "break_time", "chance_percent": 25,
        }

        # A missed chance roll snoozes the next attempt instead of re-rolling on every command.
        monkeypatch.setattr("bot.database.random.random", lambda: 0.9)
        assert await db.maybe_start_event(-1020, now=now, **params) is None

        monkeypatch.setattr("bot.database.random.random", lambda: 0.1)
        # Snooze is now 6-18 hours (with random=0.9 -> ~17h), so hour 2 still snoozed, hour 20 passes
        assert await db.maybe_start_event(-1020, now=now + timedelta(hours=2), **params) is None
        started = await db.maybe_start_event(-1020, now=now + timedelta(hours=20), **params)
        assert started and started["started"]

        # The next event cannot fire before the randomized 1x–2x gap has passed.
        next_at = parse_time(started["next_event_at"])
        assert timedelta(hours=24) <= next_at - (now + timedelta(hours=20)) <= timedelta(hours=48)
        assert await db.maybe_start_event(
            -1020, now=now + timedelta(hours=40), **{**params, "chance_percent": 100}
        ) is None
        after = await db.maybe_start_event(
            -1020, now=now + timedelta(hours=70), **{**params, "chance_percent": 100}
        )
        assert after and after["started"]

    asyncio.run(scenario())


def test_ensure_group_event_respects_chance_setting(tmp_path, monkeypatch):
    async def scenario():
        db = Database(tmp_path / "event_chance.sqlite3")
        await db.init()
        await db.register_group(-1021, "Test")
        await db.set_setting(-1021, "event_chance_percent", "25")
        settings = await db.settings(-1021)
        assert settings["event_chance_percent"] == "25"
        now = datetime(2026, 11, 21, 10, tzinfo=UTC)
        monkeypatch.setattr("bot.database.random.random", lambda: 0.9)

        event, started, _ = await ensure_group_event(
            db, -1021, {**settings, "event_chance_percent": "0"}, now=now
        )
        assert event is None and not started

        await db.set_setting(-1021, "event_chance_percent", "100")
        event, started, _ = await ensure_group_event(
            db, -1021, await db.settings(-1021), now=now + timedelta(hours=4)
        )
        assert event is not None and started

    asyncio.run(scenario())


def test_challenge_cooldown_resolution_and_achievement_rewards_are_idempotent(tmp_path):
    async def scenario():
        db = Database(tmp_path / "pvp.sqlite3")
        await db.init()
        await db.register_group(-1012, "Test")
        await db.join_player(-1012, 121, None, "One")
        await db.join_player(-1012, 122, None, "Two")
        challenge_id = await db.create_challenge(-1012, 121, 122)
        assert challenge_id
        assert await db.create_challenge(-1012, 121, 122) == 0
        result = await db.resolve_challenge(
            challenge_id, 121, winner_xp=30, winner_coins=25, loser_xp=5
        )
        duplicate = await db.resolve_challenge(
            challenge_id, 121, winner_xp=30, winner_coins=25, loser_xp=5
        )
        assert result == (-1012, 122)
        assert duplicate is None
        assert await db.unlock_achievement(-1012, 121, "first_attendance")
        assert not await db.unlock_achievement(-1012, 121, "first_attendance")
        winner = await db.player(-1012, 121)
        assert winner["xp"] == 45 and winner["coins"] == 35
        assert winner["challenge_wins"] == 1

    asyncio.run(scenario())


def test_owner_callback_rejects_non_owner_before_accessing_data():
    async def scenario():
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=2),
            message=SimpleNamespace(chat=SimpleNamespace(type="private")),
            answer=AsyncMock(),
        )
        db = AsyncMock()
        bot = AsyncMock()
        await owner_toggle(callback, db, bot, owner_id=1)
        callback.answer.assert_awaited_once_with("دسترسی ندارید.", show_alert=True)
        db.groups.assert_not_awaited()
        bot.get_chat.assert_not_awaited()
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=2),
            chat=SimpleNamespace(type="private"),
            answer=AsyncMock(),
        )
        await owner_adjust(message, SimpleNamespace(args="-1001 20 100 100"), db, owner_id=1)
        message.answer.assert_not_awaited()
        db.change_balance.assert_not_awaited()

    asyncio.run(scenario())


def test_owner_can_toggle_leaderboard_feature(tmp_path):
    async def scenario():
        db = Database(tmp_path / "leaderboard-toggle.sqlite3")
        await db.init()
        await db.register_group(-1014, "Test")
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=1),
            message=SimpleNamespace(
                chat=SimpleNamespace(type="private"),
                edit_reply_markup=AsyncMock(),
            ),
            data="owner:toggle:leaderboard_enabled:-1014",
            answer=AsyncMock(),
        )
        await owner_toggle(callback, db, AsyncMock(), owner_id=1)
        assert (await db.settings(-1014))["leaderboard_enabled"] == "0"
        callback.answer.assert_awaited_once_with("تنظیم ذخیره شد.")

    asyncio.run(scenario())
