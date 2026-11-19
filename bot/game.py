from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Reward:
    xp: int
    coins: int


SKILLS: dict[str, dict[str, object]] = {
    "economy": {"name": "💸 اقتصاد", "description": "تا ۵۰٪ سکهٔ بیشتر در حضور موفق", "base_cost": 35, "max_level": 10},
    "study": {"name": "🧠 هوش", "description": "۴ XP بیشتر برای هر سطح در سؤال روزانه", "base_cost": 35, "max_level": 10},
    "luck": {"name": "🍀 شانس", "description": "افزایش شانس حضور موفق و جایزهٔ اضافه", "base_cost": 45, "max_level": 10},
    "business": {"name": "🏦 سرمایه‌گذاری", "description": "تا ۲۵۰٪ درآمد آفلاین بیشتر", "base_cost": 40, "max_level": 10},
    "resilience": {"name": "🛡️ مقاومت", "description": "کاهش محرومیت داخل بازی تا ۷ دقیقه", "base_cost": 40, "max_level": 10},
    "escape": {"name": "🏃 فرار", "description": "تا ۵۰٪ شانس دوری از محرومیت داخل بازی", "base_cost": 45, "max_level": 10},
    "charisma": {"name": "✨ کاریزما", "description": "تا ۲۰٪ جایزهٔ بیشتر از چالش‌ها", "base_cost": 50, "max_level": 10},
}

SKILL_ALIASES = {"intelligence": "study", "هوش": "study", "اقتصاد": "economy", "شانس": "luck"}

ACHIEVEMENTS: dict[str, dict[str, object]] = {
    "first_attendance": {
        "name": "حاضرِ همیشگی", "description": "برای اولین بار اعلام حضور کن.", "icon": "🎓",
        "xp": 15, "coins": 10, "title": "first_student",
    },
    "nerd": {
        "name": "نِرد", "description": "به سطح ۱۰ برس.", "icon": "🤓",
        "xp": 100, "coins": 100, "title": "nerd",
    },
    "millionaire": {
        "name": "میلیونر کلاس", "description": "موجودی‌ات را به ۱۰۰۰ سکه برسان.", "icon": "🤑",
        "xp": 50, "coins": 50, "title": "millionaire",
    },
    "night_owl": {
        "name": "شب‌زنده‌دار", "description": "بین نیمه‌شب تا ۵ صبح اعلام حضور کن.", "icon": "🦉",
        "xp": 30, "coins": 20, "title": "night_owl",
    },
    "social_butterfly": {
        "name": "اجتماعی", "description": "با پنج هم‌کلاسی متفاوت تعامل کن.", "icon": "🦋",
        "xp": 50, "coins": 35, "title": "social_butterfly",
    },
    "survivor": {
        "name": "جان‌سخت", "description": "۲۰ تلاش اعلام حضور را پشت سر بگذار.", "icon": "🛡️",
        "xp": 50, "coins": 50, "title": "survivor",
    },
    "professor": {
        "name": "استاد", "description": "یکی از مهارت‌ها را به سطح نهایی برسان.", "icon": "👨‍🏫",
        "xp": 75, "coins": 75, "title": "professor",
    },
}

TITLES: dict[str, dict[str, str]] = {
    "first_student": {"name": "شاگرد اول", "achievement": "first_attendance"},
    "nerd": {"name": "نابغه سمپادی", "achievement": "nerd"},
    "millionaire": {"name": "سلطان زنگ تفریح", "achievement": "millionaire"},
    "night_owl": {"name": "شب‌زنده‌دار", "achievement": "night_owl"},
    "social_butterfly": {"name": "رفیق همه", "achievement": "social_butterfly"},
    "survivor": {"name": "جان‌سخت کلاس", "achievement": "survivor"},
    "professor": {"name": "استاد آینده", "achievement": "professor"},
    "vip": {"name": "دانش‌آموز VIP", "achievement": ""},
}

ITEMS: dict[str, dict[str, object]] = {
    "coffee": {"name": "☕ قهوه", "cost": 25, "description": "۱۵ XP فوری"},
    "notebook": {"name": "📓 دفترچه", "cost": 45, "description": "۳۰ XP فوری"},
    "charm": {"name": "🍀 طلسم شانس", "cost": 60, "description": "۲۰ سکه اضافه در حضور موفق بعدی"},
    "energy": {"name": "⚡ نوشابه انرژی‌زا", "cost": 70, "description": "۲۰٪ XP بیشتر در حضور و سؤال روز تا ۲۴ ساعت"},
    "pass": {"name": "🎟️ برگهٔ معافیت", "cost": 80, "description": "جلوگیری از یک محرومیت داخل بازی"},
    "pen": {"name": "🖊️ خودکار طلایی", "cost": 90, "description": "جایزهٔ سؤال بعدی دوبرابر می‌شود"},
    "vip": {"name": "💎 کارت VIP", "cost": 120, "description": "عنوان ظاهری ویژهٔ VIP"},
}

GROUP_EVENTS: dict[str, dict[str, str]] = {
    "surprise_exam": {"name": "📝 امتحان غافلگیرانه", "description": "پاسخ درست به سؤال روز XP اضافه می‌دهد."},
    "school_holiday": {"name": "🏖️ تعطیلی مدرسه", "description": "همهٔ بازیکنان ثبت‌نام‌شده سکه می‌گیرند."},
    "exam_day": {"name": "📚 روز امتحان", "description": "پاداش حضور موفق دوبرابر است."},
    "break_time": {"name": "🔔 زنگ تفریح", "description": "هر حضور موفق سکهٔ اضافه دارد."},
    "inspector": {"name": "🕵️ بازرس مدرسه", "description": "حضور موفق XP اضافه دارد؛ شانس مهم است!"},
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


def attendance_probability(base_probability: float, luck_level: int = 0) -> float:
    return min(0.95, max(0.05, base_probability) + min(max(0, luck_level), 10) * 0.02)


def attendance_reward(economy_level: int, *, rng: random.Random | None = None) -> Reward:
    rng = rng or random
    xp = rng.randint(12, 22)
    base_coins = rng.randint(10, 18)
    coins = round(base_coins * (1 + min(max(0, economy_level), 10) * 0.05))
    return Reward(xp=xp, coins=coins)


def question_reward(study_level: int) -> Reward:
    return Reward(xp=25 + min(max(0, study_level), 10) * 4, coins=8)


def skill_cost(skill_key: str, current_level: int, *, price_multiplier: float = 1.0) -> int:
    skill = SKILLS[skill_key]
    return round(int(skill["base_cost"]) * (current_level + 1) * max(0.1, price_multiplier))


def daily_reward(base_coins: int, base_xp: int, streak: int) -> Reward:
    streak = max(1, streak)
    multiplier = 1 + min(streak - 1, 25) * 0.02
    milestone = {7: (25, 10), 14: (50, 20), 30: (100, 40)}.get(streak, (0, 0))
    return Reward(
        xp=round(base_xp * multiplier) + milestone[1],
        coins=round(base_coins * multiplier) + milestone[0],
    )


def passive_income(hours_away: float, business_level: int, *, hourly_base: int = 2, cap_hours: int = 12) -> int:
    hours = min(max(hours_away, 0.0), float(cap_hours))
    multiplier = 1 + min(max(0, business_level), 10) * 0.25
    return int(hours * hourly_base * multiplier)


def punishment_lock_minutes(resilience_level: int, *, base_minutes: int = 10) -> int:
    return max(3, base_minutes - min(max(0, resilience_level), 10))


def pick_question(*, rng: random.Random | None = None) -> dict[str, object]:
    return dict((rng or random).choice(QUESTIONS))


def eligible_achievements(
    player: dict, social_count: int, *, local_hour: int, skill_max_level: int = 10
) -> set[str]:
    xp = int(player["xp"])
    skill_maxed = any(int(player[f"{key}_skill"]) >= skill_max_level for key in SKILLS)
    checks = {
        "first_attendance": int(player["attendance_attempts"]) >= 1,
        "nerd": level_for_xp(xp) >= 10,
        "millionaire": int(player["coins"]) >= 1000,
        "night_owl": int(player["night_attendance"]) >= 1 or 0 <= local_hour < 5,
        "social_butterfly": social_count >= 5,
        "survivor": int(player["survived_attempts"]) >= 20,
        "professor": skill_maxed,
    }
    return {achievement for achievement, eligible in checks.items() if eligible}


def challenge_target_allowed(
    *,
    challenger_id: int,
    target_id: int,
    owner_id: int,
    target_is_bot: bool,
    target_status: str,
    challenger_status: str = "member",
) -> bool:
    return (
        challenger_id != target_id
        and target_id != owner_id
        and challenger_id != owner_id
        and not target_is_bot
        and target_status not in {"creator", "administrator", "left", "kicked"}
        and challenger_status not in {"creator", "administrator", "left", "kicked"}
    )
