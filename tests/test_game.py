import random

from bot.game import (
    attendance_probability,
    attendance_reward,
    attendance_roll,
    challenge_target_allowed,
    daily_reward,
    eligible_achievements,
    level_for_xp,
    passive_income,
    punishment_lock_minutes,
    question_reward,
    skill_cost,
    xp_to_next_level,
)


def test_level_progression_and_remaining_xp():
    assert level_for_xp(0) == 1
    assert level_for_xp(99) == 1
    assert level_for_xp(100) == 2
    assert level_for_xp(299) == 2
    assert level_for_xp(300) == 3
    assert xp_to_next_level(0) == 100
    assert xp_to_next_level(100) == 200
    assert xp_to_next_level(299) == 1


def test_attendance_is_seedable_and_returns_boolean():
    result = attendance_roll(rng=random.Random(4))
    assert isinstance(result, bool)


def test_attendance_reward_scales_with_economy_skill():
    base = attendance_reward(0, rng=random.Random(10))
    upgraded = attendance_reward(3, rng=random.Random(10))
    assert upgraded.xp == base.xp
    assert upgraded.coins >= base.coins


def test_daily_question_reward_scales_with_study_skill():
    assert question_reward(3).xp > question_reward(0).xp


def test_passive_income_is_capped_and_skill_boosted():
    assert passive_income(20, 0, cap_hours=12) == 24
    assert passive_income(12, 2, cap_hours=12) > passive_income(12, 0, cap_hours=12)
    assert passive_income(-3, 2) == 0


def test_punishment_duration_has_a_floor():
    assert punishment_lock_minutes(0, base_minutes=10) == 10
    assert punishment_lock_minutes(50, base_minutes=10) == 3


def test_skill_upgrade_cost_increases():
    assert skill_cost("economy", 1) > skill_cost("economy", 0)


def test_streak_rewards_grow_and_milestones_are_bounded():
    base = daily_reward(35, 20, 1)
    day_7 = daily_reward(35, 20, 7)
    day_30 = daily_reward(35, 20, 30)
    day_31 = daily_reward(35, 20, 31)
    assert day_7.coins > base.coins
    assert day_30.coins > day_7.coins > base.coins
    assert day_31 == daily_reward(35, 20, 100)


def test_attendance_probability_and_skill_bonuses_are_capped():
    assert attendance_probability(0.5, 0) == 0.5
    assert attendance_probability(0.5, 10) == 0.7
    assert attendance_probability(2.0, 100) == 0.95
    assert attendance_reward(10, rng=random.Random(22)) == attendance_reward(100, rng=random.Random(22))
    assert passive_income(12, 10) == passive_income(12, 100)


def test_achievement_unlock_conditions_use_player_stats():
    player = {
        "xp": 0, "coins": 0, "attendance_attempts": 1, "survived_attempts": 1, "night_attendance": 0,
        "economy_skill": 0, "study_skill": 0, "luck_skill": 0, "business_skill": 0,
        "resilience_skill": 0, "escape_skill": 0, "charisma_skill": 0,
    }
    assert "first_attendance" in eligible_achievements(player, 0, local_hour=12)
    player["xp"] = 4500
    player["coins"] = 1000
    player["attendance_attempts"] = 20
    player["survived_attempts"] = 20
    player["charisma_skill"] = 10
    unlocked = eligible_achievements(player, 5, local_hour=2)
    assert {"nerd", "millionaire", "social_butterfly", "survivor", "professor"} <= unlocked
    assert "night_owl" not in unlocked  # The hour alone must not unlock it.
    player["night_attendance"] = 1
    assert "night_owl" in eligible_achievements(player, 5, local_hour=12)


def test_pvp_never_targets_admins_or_the_bot_owner():
    assert challenge_target_allowed(
        challenger_id=1, target_id=2, owner_id=99, target_is_bot=False, target_status="member"
    )
    assert not challenge_target_allowed(
        challenger_id=1, target_id=2, owner_id=99, target_is_bot=False, target_status="administrator"
    )
    assert not challenge_target_allowed(
        challenger_id=1, target_id=99, owner_id=99, target_is_bot=False, target_status="member"
    )
    assert not challenge_target_allowed(
        challenger_id=1, target_id=2, owner_id=99, target_is_bot=True, target_status="member"
    )
    assert not challenge_target_allowed(
        challenger_id=1, target_id=2, owner_id=99, target_is_bot=False, target_status="member",
        challenger_status="administrator",
    )
