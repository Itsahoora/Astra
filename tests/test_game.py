import random

from bot.game import (
    attendance_reward,
    attendance_roll,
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
