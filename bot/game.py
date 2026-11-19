from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Reward:
    xp: int
    coins: int


SKILLS: dict[str, dict[str, object]] = {
    "economy": {"name": "💸 اقتصاد", "description": "سکهٔ بیشتر از پاداش‌ها", "base_cost": 35},
    "study": {"name": "📚 درس‌خوانی", "description": "XP بیشتر از سؤال روزانه", "base_cost": 35},
    "luck": {"name": "🍀 شانس", "description": "شانس پیدا کردن پاداش اضافه", "base_cost": 45},
    "business": {"name": "🏦 سرمایه‌گذاری", "description": "درآمد آفلاین بیشتر", "base_cost": 40},
    "resilience": {"name": "🛡️ مقاومت", "description": "کاهش زمان محرومیت داخل بازی", "base_cost": 40},
}

QUESTIONS: tuple[dict[str, object], ...] = (
    {"q": "بزرگ‌ترین سیارهٔ منظومهٔ شمسی کدام است؟", "options": ("زمین", "مشتری", "مریخ", "زهره"), "a": 1},
    {"q": "عدد اتمی اکسیژن چند است؟", "options": ("۶", "۷", "۸", "۹"), "a": 2},
    {"q": "حاصل ۱۲ × ۸ چند می‌شود؟", "options": ("۸۶", "۹۶", "۱۰۶", "۱۱۲"), "a": 1},
    {"q": "کدام زبان برای ساختار صفحات وب استفاده می‌شود؟", "options": ("HTML", "SQL", "Bash", "C++"), "a": 0},
    {"q": "پایتخت ژاپن کدام شهر است؟", "options": ("کیوتو", "اوساکا", "توکیو", "ناگویا"), "a": 2},
    {"q": "کدام‌یک عدد اول است؟", "options": ("۲۱", "۲۷", "۲۹", "۳۳"), "a": 2},
    {"q": "واحد اندازه‌گیری نیرو چیست؟", "options": ("ژول", "نیوتن", "وات", "پاسکال"), "a": 1},
    {"q": "کدام سیاره به سیارهٔ سرخ معروف است؟", "options": ("زحل", "مریخ", "عطارد", "نپتون"), "a": 1},
)


def level_for_xp(xp: int) -> int:
    """A gentle curve: level 1 starts at 0 XP; each level costs more."""
    level = 1
    remaining = max(0, xp)
    while remaining >= level * 100:
        remaining -= level * 100
        level += 1
    return level


def xp_to_next_level(xp: int) -> int:
    level = level_for_xp(xp)
    spent = 0
    for current in range(1, level):
        spent += current * 100
    return level * 100 - (max(0, xp) - spent)


def attendance_roll(*, rng: random.Random | None = None) -> bool:
    """Exactly 50/50: True means the student got the reward."""
    return (rng or random).random() < 0.5


def attendance_reward(economy_level: int, *, rng: random.Random | None = None) -> Reward:
    rng = rng or random
    xp = rng.randint(12, 22)
    base_coins = rng.randint(10, 18)
    coins = round(base_coins * (1 + max(0, economy_level) * 0.06))
    return Reward(xp=xp, coins=coins)


def question_reward(study_level: int) -> Reward:
    return Reward(xp=25 + max(0, study_level) * 4, coins=8)


def skill_cost(skill_key: str, current_level: int) -> int:
    skill = SKILLS[skill_key]
    return int(skill["base_cost"]) * (current_level + 1)


def passive_income(hours_away: float, business_level: int, *, hourly_base: int = 2, cap_hours: int = 12) -> int:
    hours = min(max(hours_away, 0.0), float(cap_hours))
    multiplier = 1 + max(0, business_level) * 0.25
    return int(hours * hourly_base * multiplier)


def punishment_lock_minutes(resilience_level: int, *, base_minutes: int = 10) -> int:
    return max(3, base_minutes - max(0, resilience_level) * 1)


def pick_question(*, rng: random.Random | None = None) -> dict[str, object]:
    return dict((rng or random).choice(QUESTIONS))
