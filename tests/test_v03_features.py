import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.database import Database
from bot.game import (
    POINTS,
    RANKS,
    SKILLS,
    TAGS,
    creativity_item_chance,
    focus_cooldown_seconds,
    focus_question_xp,
    networking_xp_bonus,
    next_rank,
    rank_bonus,
    rank_for_level,
    tag_id_from_item,
    tag_item_key,
)
from bot.handlers.group import skills_command
from bot.handlers.owner import (
    owner_forceevent,
    owner_give,
    owner_grant_tag,
    owner_resetcooldown,
    owner_setsetting,
    owner_setskill,
)


def test_rank_ladder_boundaries_and_perks():
    assert rank_for_level(1)["name"] == RANKS[0]["name"]
    assert rank_for_level(25)["name"] == RANKS[-1]["name"]
    assert rank_for_level(7)["min_level"] == 5
    assert next_rank(1)["min_level"] == 3
    assert next_rank(25) is None
    boosted = rank_bonus(100, 100, level=25)
    assert boosted.xp == 120 and boosted.coins == 125
    plain = rank_bonus(100, 100, level=1)
    assert plain.xp == 100 and plain.coins == 100

def test_skills_command_lists_every_skill(tmp_path):
    async def scenario():
        db = Database(tmp_path / "skills.sqlite3")
        await db.init()
        await db.register_group(-2010, "Test")
        await db.join_player(-2010, 42, None, "Student")
        message = SimpleNamespace(
            chat=SimpleNamespace(id=-2010, type="supergroup", title="Test"),
            from_user=SimpleNamespace(id=42, is_bot=False, first_name="Student"),
            answer=AsyncMock(),
        )
        await skills_command(message, db, owner_id=1)
        assert message.answer.await_count >= 1
        text = message.answer.await_args_list[-1].args[0]
        assert all(info["name"] in text for info in SKILLS.values())

    asyncio.run(scenario())

def test_new_skill_helpers_are_clamped():
    assert focus_cooldown_seconds(0) == 300
    assert focus_cooldown_seconds(10) == 150
    assert focus_cooldown_seconds(99) == 150
    assert focus_cooldown_seconds(-3) == 300
    assert focus_cooldown_seconds(10, base_seconds=100) == 60
    assert focus_question_xp(4) == 8 and focus_question_xp(50) == 20
    assert networking_xp_bonus(3) == 6 and networking_xp_bonus(-1) == 0
    assert creativity_item_chance(10) == pytest.approx(0.30)
    assert creativity_item_chance(20) == pytest.approx(0.30)

def test_tag_item_keys_round_trip_including_spaces():
    for tag_id in TAGS:
        key = tag_item_key(tag_id)
        assert tag_id_from_item(key) == tag_id
    assert tag_item_key("night owl") == "tag_night_owl"
    assert tag_id_from_item("coffee") is None
    assert tag_id_from_item("tag_not_real") is None

def test_lottery_shield_and_tag_item_effects(tmp_path):
    async def scenario():
        db = Database(tmp_path / "items.sqlite3")
        await db.init()
        await db.register_group(-2001, "Test")
        await db.join_player(-2001, 1, None, "A")
        await db.add_inventory(-2001, 1, "lottery")
        result = await db.use_item(-2001, 1, "lottery")
        assert result and 100 <= result["coins"] <= 500
        assert result["detail"] == f"prize={result['coins']}"
        await db.add_inventory(-2001, 1, "shield")
        assert await db.use_item(-2001, 1, "shield")
        player = await db.player(-2001, 1)
        assert player["homework_passes"] == 3
        await db.add_inventory(-2001, 1, "tag_night_owl")
        tag_result = await db.use_item(-2001, 1, "tag_night_owl")
        assert tag_result and tag_result["detail"] == "tag=night owl"
        assert await db.player_tags(-2001, 1) == ["night owl"]
        assert not await db.equip_tag(-2001, 1, "legend")
        assert await db.equip_tag(-2001, 1, "night owl")
        player = await db.player(-2001, 1)
        assert player["equipped_tag"] == "night owl"
        assert await db.equip_tag(-2001, 1, None)

    asyncio.run(scenario())

def test_non_player_tag_removal_does_not_raise(tmp_path):
    async def scenario():
        db = Database(tmp_path / "tag_none.sqlite3")
        await db.init()
        await db.register_group(-2006, "Test")
        await db.join_player(-2006, 1, None, "A")
        await db.join_player(-2006, 2, None, "B")
        # Player 1 owns and equips a tag
        assert await db.grant_tag(-2006, 1, "night owl")
        assert await db.equip_tag(-2006, 1, "night owl")
        player = await db.player(-2006, 1)
        assert player["equipped_tag"] == "night owl"
        # Player 2 never equipped a tag; clicking tag:none must not raise
        assert await db.equip_tag(-2006, 2, None)
        player = await db.player(-2006, 2)
        assert player["equipped_tag"] is None
        # Player 1 removes their own tag
        assert await db.equip_tag(-2006, 1, None)
        player = await db.player(-2006, 1)
        assert player["equipped_tag"] is None
        # Unregistered user clicking tag:none returns False instead of raising
        assert not await db.equip_tag(-2006, 999, None)

    asyncio.run(scenario())

def test_owned_tag_cannot_be_bought_twice(tmp_path):
    async def scenario():
        db = Database(tmp_path / "tags.sqlite3")
        await db.init()
        await db.register_group(-2002, "Test")
        await db.join_player(-2002, 1, None, "A")
        await db.update_player(-2002, 1, {"coins": 1000})
        assert await db.purchase_item(-2002, 1, "tag_cool")
        assert not await db.purchase_item(-2002, 1, "tag_cool")
        player = await db.player(-2002, 1)
        assert player["coins"] == 1000 - TAGS["cool"]["cost"]
        assert player["items_bought"] == 1

    asyncio.run(scenario())

def test_points_awarded_and_points_leaderboard(tmp_path):
    async def scenario():
        db = Database(tmp_path / "points.sqlite3")
        await db.init()
        await db.register_group(-2003, "Test")
        await db.join_player(-2003, 1, None, "A")
        await db.join_player(-2003, 2, None, "B")
        daily = await db.claim_daily(
            -2003, 1, today="2026-01-02", yesterday="2026-01-01", base_coins=10, base_xp=10,
        )
        assert daily["points"] == POINTS["daily"]
        question = await db.create_daily_question(
            -2003, 1, today="2026-01-02", question_json='{"q":"q","options":["a","b"],"a":0}',
        )
        assert question is not None
        resolved = await db.resolve_question(question, -2003, 1, correct=True, reward_xp=25, reward_coins=8)
        assert resolved == {"xp": 25, "coins": 8, "correct": 1}
        player = await db.player(-2003, 1)
        assert player["points"] == POINTS["daily"] + POINTS["question"]
        assert player["questions_correct"] == 1
        rows = await db.leaderboard(-2003, category="points")
        assert [row["user_id"] for row in rows] == [1, 2]

    asyncio.run(scenario())

def test_wrong_question_answer_grants_no_points(tmp_path):
    async def scenario():
        db = Database(tmp_path / "wrong_answer.sqlite3")
        await db.init()
        await db.register_group(-2007, "Test")
        await db.join_player(-2007, 1, None, "A")
        question_id = await db.create_daily_question(
            -2007, 1, today="2026-01-02", question_json='{"q":"q","options":["a","b"],"a":0}',
        )
        assert question_id is not None
        result = await db.resolve_question(
            question_id, -2007, 1, correct=False, reward_xp=25, reward_coins=8,
        )
        assert result == {"xp": 0, "coins": 0, "correct": 0}
        player = await db.player(-2007, 1)
        assert player["points"] == 0
        assert player["questions_correct"] == 0

    asyncio.run(scenario())

def test_owner_bypasses_daily_question_and_challenge_cooldowns(tmp_path):
    async def scenario():
        db = Database(tmp_path / "owner_bypass.sqlite3")
        await db.init()
        await db.register_group(-2008, "Test")
        for user_id in (1, 2):
            await db.join_player(-2008, user_id, None, f"U{user_id}")
        first_daily = await db.claim_daily(
            -2008, 1, today="2026-01-02", yesterday="2026-01-01",
            base_coins=10, base_xp=10, bypass_cooldowns=True,
        )
        second_daily = await db.claim_daily(
            -2008, 1, today="2026-01-02", yesterday="2026-01-01",
            base_coins=10, base_xp=10, bypass_cooldowns=True,
        )
        assert first_daily and second_daily
        assert not second_daily.get("already_claimed")
        first_question = await db.create_daily_question(
            -2008, 1, today="2026-01-02", question_json='{"q":"q","options":["a"],"a":0}',
            bypass_cooldowns=True,
        )
        second_question = await db.create_daily_question(
            -2008, 1, today="2026-01-02", question_json='{"q":"q","options":["a"],"a":0}',
            bypass_cooldowns=True,
        )
        assert first_question and second_question and first_question != second_question
        first_challenge = await db.create_challenge(-2008, 1, 2)
        second_challenge = await db.create_challenge(-2008, 1, 2, bypass_cooldowns=True)
        assert first_challenge and second_challenge

    asyncio.run(scenario())

def test_owner_skill_and_cooldown_powers(tmp_path):
    async def scenario():
        db = Database(tmp_path / "powers.sqlite3")
        await db.init()
        await db.register_group(-2004, "Test")
        await db.join_player(-2004, 1, None, "A")
        assert await db.set_skill_level(-2004, 1, "creativity", 7)
        player = await db.player(-2004, 1)
        assert player["creativity_skill"] == 7
        with pytest.raises(ValueError):
            await db.set_skill_level(-2004, 1, "creativity", 11)
        with pytest.raises(ValueError):
            await db.set_skill_level(-2004, 1, "not_a_skill", 1)
        await db.update_player(-2004, 1, {"lock_until": "2099-01-01T00:00:00+00:00"})
        assert await db.clear_cooldowns(-2004, 1) == 1
        player = await db.player(-2004, 1)
        assert player["lock_until"] is None and player["last_daily"] is None

    asyncio.run(scenario())

def _group_message(owner: bool, *, args_reply_user: int | None = None):
    reply = None
    if args_reply_user is not None:
        reply = SimpleNamespace(from_user=SimpleNamespace(id=args_reply_user, is_bot=False))
    return SimpleNamespace(
        chat=SimpleNamespace(id=-2005, type="supergroup"),
        from_user=SimpleNamespace(id=1 if owner else 2),
        reply_to_message=reply,
        answer=AsyncMock(),
    )

def test_owner_give_by_reply_and_non_owner_silence(tmp_path):
    async def scenario():
        db = Database(tmp_path / "give.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        await db.join_player(-2005, 20, None, "Target")
        before = await db.player(-2005, 20)
        message = _group_message(True, args_reply_user=20)
        await owner_give(message, SimpleNamespace(args="100 50"), db, owner_id=1)
        after = await db.player(-2005, 20)
        assert after["coins"] == before["coins"] + 100
        assert after["xp"] == before["xp"] + 50
        message.answer.assert_awaited_once()
        stranger = _group_message(False, args_reply_user=20)
        await owner_give(stranger, SimpleNamespace(args="100 50"), db, owner_id=1)
        stranger.answer.assert_not_awaited()

    asyncio.run(scenario())

def test_owner_setskill_accepts_persian_alias(tmp_path):
    async def scenario():
        db = Database(tmp_path / "setskill.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        await db.join_player(-2005, 20, None, "Target")
        message = _group_message(True, args_reply_user=20)
        await owner_setskill(message, SimpleNamespace(args="هوش 5"), db, owner_id=1)
        player = await db.player(-2005, 20)
        assert player["study_skill"] == 5

    asyncio.run(scenario())

def test_owner_grant_all_tags(tmp_path):
    async def scenario():
        db = Database(tmp_path / "grant.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        await db.join_player(-2005, 20, None, "Target")
        message = _group_message(True, args_reply_user=20)
        await owner_grant_tag(message, SimpleNamespace(args="all"), db, owner_id=1)
        assert set(await db.player_tags(-2005, 20)) == set(TAGS)

    asyncio.run(scenario())

def test_owner_setsetting_valid_and_invalid(tmp_path):
    async def scenario():
        db = Database(tmp_path / "setting.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        message = _group_message(True)
        await owner_setsetting(message, SimpleNamespace(args="attendance_probability 0.7"), db, owner_id=1)
        settings = await db.settings(-2005)
        assert settings["attendance_probability"] == "0.7"
        bad = _group_message(True)
        await owner_setsetting(bad, SimpleNamespace(args="not_a_setting 1"), db, owner_id=1)
        assert "نامعتبر" in bad.answer.await_args.args[0]

    asyncio.run(scenario())

def test_owner_setsetting_resets_mute_consent(tmp_path):
    async def scenario():
        db = Database(tmp_path / "mute_consent.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        await db.join_player(-2005, 20, None, "Target")
        await db.update_player(-2005, 20, {"consent_real_mute": 1})
        message = _group_message(True)
        await owner_setsetting(message, SimpleNamespace(args="real_mute_minutes 5"), db, owner_id=1)
        player = await db.player(-2005, 20)
        assert player["consent_real_mute"] == 0

    asyncio.run(scenario())

def test_owner_forceevent_pays_holiday_and_resetcooldown(tmp_path):
    async def scenario():
        db = Database(tmp_path / "event.sqlite3")
        await db.init()
        await db.register_group(-2005, "Test")
        await db.join_player(-2005, 20, None, "Target")
        message = _group_message(True)
        await owner_forceevent(message, SimpleNamespace(args="school_holiday 10"), db, owner_id=1)
        text = message.answer.await_args.args[0]
        assert "تعطیلی" in text and "1 بازیکن" in text
        locked = _group_message(True, args_reply_user=20)
        await db.update_player(-2005, 20, {"lock_until": "2099-01-01T00:00:00+00:00"})
        await owner_resetcooldown(locked, SimpleNamespace(args=""), db, owner_id=1)
        player = await db.player(-2005, 20)
        assert player["lock_until"] is None

    asyncio.run(scenario())
