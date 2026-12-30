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
    "creativity": {"name": "🎨 خلاقیت", "description": "تا ۳۰٪ شانس گرفتن آیتم رایگان در حضور هنگام رویداد", "base_cost": 40, "max_level": 10},
    "focus": {"name": "🎯 تمرکز", "description": "هر سطح ۵٪ کول‌داون حضور کمتر و ۲ XP بیشتر در سؤال", "base_cost": 35, "max_level": 10},
    "networking": {"name": "🤝 شبکه‌سازی", "description": "هر سطح ۲ XP بیشتر در چالش‌ها (برد و باخت)", "base_cost": 40, "max_level": 10},
}

SKILL_ALIASES = {
    "intelligence": "study", "هوش": "study", "اقتصاد": "economy", "شانس": "luck",
    "خلاقیت": "creativity", "تمرکز": "focus", "شبکه‌سازی": "networking", "کاریزما": "charisma",
    "مقاومت": "resilience", "فرار": "escape", "سرمایه‌گذاری": "business",
}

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
    "early_bird": {
        "name": "صبح‌زنده", "description": "بین ۵ تا ۸ صبح اعلام حضور کن.", "icon": "🌅",
        "xp": 25, "coins": 15, "title": "early_bird",
    },
    "question_master": {
        "name": "استاد سؤال", "description": "۲۰ سؤال روز را درست جواب بده.", "icon": "🧠",
        "xp": 75, "coins": 50, "title": "question_master",
    },
    "challenge_champ": {
        "name": "قهرمان چالش", "description": "۱۰ چالش برد.", "icon": "🏆",
        "xp": 100, "coins": 75, "title": "challenge_champ",
    },
    "collector": {
        "name": "کلکشنر", "description": "همه آیتم‌های فروشگاه رو بخر.", "icon": "🎒",
        "xp": 100, "coins": 100, "title": "collector",
    },
    "streak_master": {
        "name": "مستر زنجیره", "description": "زنجیرهٔ روزانه ۳۰ روزه داشته باش.", "icon": "🔥",
        "xp": 150, "coins": 100, "title": "streak_master",
    },
    "skill_master": {
        "name": "استاد مهارت", "description": "تمام مهارت‌ها رو به ماکس برسون.", "icon": "🎓",
        "xp": 200, "coins": 150, "title": "skill_master",
    },
    "event_hunter": {
        "name": "شکارچی رویداد", "description": "در ۱۰ رویداد مختلف شرکت کن.", "icon": "🎲",
        "xp": 75, "coins": 50, "title": "event_hunter",
    },
    "rich_kid": {
        "name": "بچه پولدار", "description": "موجودی ۵۰۰۰ سکه داشته باش.", "icon": "💰",
        "xp": 100, "coins": 100, "title": "rich_kid",
    },
}

TITLES: dict[str, dict[str, str]] = {
    "first_student": {"name": "شاگرد اول", "achievement": "first_attendance"},
    "nerd": {"name": "نابغه آسترا", "achievement": "nerd"},
    "millionaire": {"name": "سلطان زنگ تفریح", "achievement": "millionaire"},
    "night_owl": {"name": "شب‌زنده‌دار", "achievement": "night_owl"},
    "social_butterfly": {"name": "رفیق همه", "achievement": "social_butterfly"},
    "survivor": {"name": "جان‌سخت کلاس", "achievement": "survivor"},
    "professor": {"name": "استاد آینده", "achievement": "professor"},
    "vip": {"name": "دانش‌آموز VIP", "achievement": ""},
    "early_bird": {"name": "صبح‌زنده", "achievement": "early_bird"},
    "question_master": {"name": "استاد سؤال", "achievement": "question_master"},
    "challenge_champ": {"name": "قهرمان چالش", "achievement": "challenge_champ"},
    "collector": {"name": "کار کشته کلاس", "achievement": "collector"},
    "streak_master": {"name": "مستر زنجیره", "achievement": "streak_master"},
    "skill_master": {"name": "استاد مهارت‌ها", "achievement": "skill_master"},
    "event_hunter": {"name": "شکارچی رویداد", "achievement": "event_hunter"},
    "rich_kid": {"name": "بچه پولدار", "achievement": "rich_kid"},
}

RANKS: tuple[dict[str, object], ...] = (
    {"min_level": 1, "name": "تازه‌وارد", "icon": "🎒", "coin_bonus": 0.0, "xp_bonus": 0.0},
    {"min_level": 3, "name": "شاگرد کوشا", "icon": "📖", "coin_bonus": 0.02, "xp_bonus": 0.0},
    {"min_level": 5, "name": "دانش‌آموز نمونه", "icon": "✏️", "coin_bonus": 0.05, "xp_bonus": 0.02},
    {"min_level": 8, "name": "ارشد کلاس", "icon": "🎓", "coin_bonus": 0.08, "xp_bonus": 0.05},
    {"min_level": 12, "name": "مبصر", "icon": "🏅", "coin_bonus": 0.12, "xp_bonus": 0.08},
    {"min_level": 16, "name": "استادیار", "icon": "👨‍🏫", "coin_bonus": 0.16, "xp_bonus": 0.12},
    {"min_level": 20, "name": "ستارهٔ مدرسه", "icon": "🌟", "coin_bonus": 0.20, "xp_bonus": 0.15},
    {"min_level": 25, "name": "افسانهٔ آسترا", "icon": "👑", "coin_bonus": 0.25, "xp_bonus": 0.20},
)

TAGS: dict[str, dict[str, object]] = {
    "cool": {"name": "😎 خفن", "cost": 150},
    "gamer": {"name": "🎮 گیمر", "cost": 150},
    "bookworm": {"name": "📚 کرم کتاب", "cost": 150},
    "athlete": {"name": "⚽ ورزشکار", "cost": 150},
    "artist": {"name": "🎨 هنرمند", "cost": 150},
    "comedian": {"name": "🤡 بامزهٔ کلاس", "cost": 200},
    "night owl": {"name": "🦉 شب‌گرد", "cost": 200},
    "legend": {"name": "🔥 افسانه", "cost": 500},
}

POINTS: dict[str, int] = {
    "attendance": 2,
    "question": 5,
    "challenge_win": 10,
    "challenge_loss": 2,
    "daily": 3,
}

ITEMS: dict[str, dict[str, object]] = {
    "snack": {"name": "🍫 خوراکی", "cost": 15, "description": "۸ XP فوری؛ ارزان‌ترین آیتم فروشگاه"},
    "coffee": {"name": "☕ قهوه", "cost": 25, "description": "۱۵ XP فوری"},
    "notebook": {"name": "📓 دفترچه", "cost": 45, "description": "۳۰ XP فوری"},
    "charm": {"name": "🍀 طلسم شانس", "cost": 60, "description": "۲۰ سکه اضافه در حضور موفق بعدی"},
    "energy": {"name": "⚡ نوشابه انرژی‌زا", "cost": 70, "description": "۲۰٪ XP بیشتر در حضور و سؤال روز تا ۲۴ ساعت"},
    "pass": {"name": "🎟️ برگهٔ معافیت", "cost": 80, "description": "جلوگیری از یک محرومیت داخل بازی"},
    "pen": {"name": "🖊️ خودکار طلایی", "cost": 90, "description": "جایزهٔ سؤال بعدی دوبرابر می‌شود"},
    "vip": {"name": "💎 کارت VIP", "cost": 120, "description": "عنوان ظاهری ویژهٔ VIP"},
    "pizza": {"name": "🍕 پیتزا", "cost": 100, "description": "۵۰ XP و ۲۰ سکه فوری"},
    "book": {"name": "📚 کتاب مرجع", "cost": 150, "description": "۱۰۰ XP فوری"},
    "lottery": {"name": "🎰 بلیط شانس", "cost": 200, "description": "شانس برنده شدن ۱۰۰ تا ۵۰۰ سکه"},
    "shield": {"name": "🛡️ سپر محافظت", "cost": 180, "description": "۳ برگهٔ معافیت یکجا؛ محافظت از ۳ محرومیت داخل بازی"},
    "double_xp": {"name": "✨ دوبرابر XP", "cost": 250, "description": "XP دوبرابر در حضور و سؤال برای ۱ ساعت"},
    "lucky_charm": {"name": "🍀 شانس‌آور", "cost": 300, "description": "شانس حضور ۱۰٪ بیشتر برای ۲۴ ساعت"},
    "headphones": {"name": "🎧 هدفون", "cost": 220, "description": "درآمد آفلاین ۵۰٪ بیشتر برای ۲۴ ساعت"},
    "alarm": {"name": "⏰ ساعت زنگ‌دار", "cost": 160, "description": "کول‌داون حضور نصف می‌شود برای ۲۴ ساعت"},
}

for _tag_id, _tag in TAGS.items():
    ITEMS[f"tag_{_tag_id.replace(' ', '_')}"] = {
        "name": f"🏷️ تگ {_tag['name']}",
        "cost": int(_tag["cost"]),
        "description": "تگ پروفایل؛ با /tag نمایشش بده",
    }

GROUP_EVENTS: dict[str, dict[str, str]] = {
    "surprise_exam": {"name": "📝 امتحان غافلگیرانه", "description": "پاسخ درست به سؤال روز XP اضافه می‌دهد."},
    "school_holiday": {"name": "🏖️ تعطیلی مدرسه", "description": "همهٔ بازیکنان ثبت‌نام‌شده سکه می‌گیرند."},
    "exam_day": {"name": "📚 روز امتحان", "description": "پاداش حضور موفق دوبرابر است."},
    "break_time": {"name": "🔔 زنگ تفریح", "description": "هر حضور موفق سکهٔ اضافه دارد."},
    "inspector": {"name": "🕵️ بازرس مدرسه", "description": "حضور موفق XP اضافه دارد؛ شانس مهم است!"},
    "career_day": {"name": "💼 روز شغلی", "description": "پاداش مهارت اقتصاد دوبرابر می‌شود."},
    "sports_day": {"name": "⚽ روز ورزشی", "description": "همه حضور موفق XP و سکه اضافه می‌گیرند."},
    "art_festival": {"name": "🎨 جشنواره هنر", "description": "خلاقیت در رویدادها مهم است."},
    "science_fair": {"name": "🔬 نمایشگاه علم", "description": "سؤال روز XP و سکه دوبرابر."},
    "field_trip": {"name": "🚌 سفر مدرسه", "description": "هر حضور موفق سکهٔ اضافه دارد."},
}

JOKES: tuple[str, ...] = (
    "معلم گفت: چرا تکلیفت سفیده؟ دانش‌آموز گفت: خواستم جواب‌ها از روی برگه معلوم نباشن!",
    "بهترین درس برای خوابیدن چیه؟ زنگ آخر؛ چون حتی تخته هم خسته‌ست.",
    "معلم: چرا دیر اومدی؟ دانش‌آموز: ساعت زنگ زد، منم جواب ندادم!",
    "دانش‌آموز: نمره‌ام رو با مداد بنویسید؛ شاید پاک شد!",
    "معلم گفت این سؤال خیلی آسونه؛ سؤال هم از خجالت جوابش رو نگفت.",
    "چرا کتاب ریاضی ناراحت بود؟ چون پر از مسئله بود!",
    "معلم: چرا به ساعت نگاه می‌کنی؟ دانش‌آموز: دارم می‌بینم کی زنگ تفریح می‌رسه!",
    "مدرسه تنها جاییه که زنگ می‌زنن و همه خوشحال می‌شن.",
    "معلم: جملهٔ «من نمی‌دانم» را صرف کن. دانش‌آموز: من نمی‌دانم، تو نمی‌دانی، ما نمی‌دانیم... همهٔ کلاس قبول!",
    "دانش‌آموز به معلم: میشه تنبیهم نکنید؟ من قول می‌دم دیگه هیچ‌کاری نکنم؛ حتی تکالیفم رو!",
    "چرا کامپیوتر کلاس سرما خورد؟ چون پنجره‌هاش باز بود!",
    "معلم: «آب» را در جمله به کار ببر. دانش‌آموز: وقتی معلم می‌گه امتحان داریم، دهنم آب می‌شه... از ترس!",
    "زنگ ورزش تنها درسیه که معلمش می‌گه «برید بازی کنید» و همه جدی اجرا می‌کنن.",
    "دانش‌آموز: استاد، خواب دیدم امتحان رو بیست شدم. معلم: پس امشب همون خواب رو ادامه بده، فردا امتحان واقعی داریم!",
    "به دانش‌آموز گفتن با «اگر» جمله بساز. گفت: اگر زنگ بخوره، من می‌رم!",
    "معلم ریاضی هیچ‌وقت گم نمی‌شه؛ چون همیشه می‌دونه مختصاتش کجاست.",
    "تنها جایی که «فردا» همیشه می‌رسه ولی تکلیف نه، گروه کلاسیه.",
    "معلم: چرا دفترت تمیزه؟ دانش‌آموز: چون هیچ اشتباهی نکردم؛ هیچی ننوشتم!",
    "امتحان یعنی: یک هفته استرس، دو ساعت عذاب، یک ترم حسرت.",
)

QUESTIONS: tuple[dict[str, object], ...] = (
    {"q": "حاصل ۹ × ۷ چند است؟", "options": ("۵۶", "۶۳", "۷۲", "۶۷"), "a": 1, "explanation": "۹ ضربدر ۷ برابر ۶۳ است."},
    {"q": "کدام سیاره بزرگ‌ترین سیارهٔ منظومهٔ شمسی است؟", "options": ("مریخ", "زحل", "مشتری", "زمین"), "a": 2, "explanation": "مشتری از نظر قطر و جرم بزرگ‌ترین سیارهٔ منظومهٔ شمسی است."},
    {"q": "فرمول شیمیایی آب چیست؟", "options": ("CO₂", "H₂O", "O₂", "NaCl"), "a": 1, "explanation": "هر مولکول آب از دو اتم هیدروژن و یک اتم اکسیژن ساخته شده است."},
    {"q": "واحد نیرو در دستگاه SI چیست؟", "options": ("ژول", "وات", "نیوتن", "پاسکال"), "a": 2, "explanation": "نیرو در دستگاه بین‌المللی یکاها با نیوتن اندازه‌گیری می‌شود."},
    {"q": "کدام گاز بیشترین سهم را در هوای خشک زمین دارد؟", "options": ("اکسیژن", "نیتروژن", "آرگون", "دی‌اکسید کربن"), "a": 1, "explanation": "حدود ۷۸٪ هوای خشک زمین نیتروژن است."},
    {"q": "پایتخت ژاپن کدام شهر است؟", "options": ("کیوتو", "توکیو", "اوساکا", "ناگویا"), "a": 1, "explanation": "توکیو پایتخت ژاپن است."},
    {"q": "کدام عدد اول است؟", "options": ("۲۱", "۲۷", "۲۹", "۳۳"), "a": 2, "explanation": "۲۹ فقط بر ۱ و خودش بخش‌پذیر است."},
    {"q": "مجموع زاویه‌های داخلی یک مثلث چند درجه است؟", "options": ("۹۰", "۱۸۰", "۲۷۰", "۳۶۰"), "a": 1, "explanation": "مجموع زاویه‌های داخلی هر مثلث اقلیدسی ۱۸۰ درجه است."},
    {"q": "نماد شیمیایی طلا کدام است؟", "options": ("Ag", "Au", "Fe", "Cu"), "a": 1, "explanation": "نماد Au از نام لاتین طلا، aurum، گرفته شده است."},
    {"q": "کدام اندام خون را در بدن پمپاژ می‌کند؟", "options": ("ریه", "کبد", "قلب", "کلیه"), "a": 2, "explanation": "قلب با انقباض‌های منظم خون را در دستگاه گردش خون به حرکت درمی‌آورد."},
    {"q": "سرعت نور در خلأ تقریباً چقدر است؟", "options": ("۳۰۰ هزار کیلومتر بر ثانیه", "۳۰ هزار کیلومتر بر ثانیه", "۳ میلیون کیلومتر بر ثانیه", "۱۵۰ هزار کیلومتر بر ثانیه"), "a": 0, "explanation": "سرعت نور در خلأ تقریباً ۲۹۹٬۷۹۲ کیلومتر بر ثانیه است."},
    {"q": "کدام اقیانوس پهناورترین اقیانوس زمین است؟", "options": ("هند", "آرام", "اطلس", "منجمد شمالی"), "a": 1, "explanation": "اقیانوس آرام بزرگ‌ترین اقیانوس زمین است."},
    {"q": "فردوسی بیشتر به سرودن کدام اثر شناخته می‌شود؟", "options": ("بوستان", "شاهنامه", "مثنوی", "دیوان حافظ"), "a": 1, "explanation": "شاهنامهٔ فردوسی یکی از مهم‌ترین آثار حماسی زبان فارسی است."},
    {"q": "کدام سیاره به «سیارهٔ سرخ» معروف است؟", "options": ("زهره", "مریخ", "عطارد", "نپتون"), "a": 1, "explanation": "وجود اکسید آهن روی سطح مریخ به آن رنگ سرخ می‌دهد."},
    {"q": "در یک بایت چند بیت وجود دارد؟", "options": ("۴", "۸", "۱۶", "۳۲"), "a": 1, "explanation": "هر بایت استاندارد از ۸ بیت تشکیل می‌شود."},
    {"q": "بزرگ‌ترین قارهٔ زمین کدام است؟", "options": ("آفریقا", "آسیا", "اروپا", "آمریکای جنوبی"), "a": 1, "explanation": "آسیا هم از نظر مساحت و هم جمعیت بزرگ‌ترین قاره است."},
    {"q": "کدام حالت ماده شکل و حجم ثابتی دارد؟", "options": ("جامد", "مایع", "گاز", "پلاسما"), "a": 0, "explanation": "جامدها شکل و حجم تقریباً ثابتی دارند."},
    {"q": "عدد اتمی کربن چند است؟", "options": ("۴", "۶", "۸", "۱۲"), "a": 1, "explanation": "هر اتم کربن در هستهٔ خود ۶ پروتون دارد."},
    {"q": "کدام شکل هندسی چهار ضلع برابر و چهار زاویهٔ قائمه دارد؟", "options": ("مستطیل", "لوزی", "مربع", "ذوزنقه"), "a": 2, "explanation": "مربع هم چهار ضلع برابر دارد و هم چهار زاویهٔ قائمه."},
    {"q": "کدام‌یک منبع انرژی تجدیدپذیر است؟", "options": ("زغال‌سنگ", "نفت", "انرژی خورشیدی", "گاز طبیعی"), "a": 2, "explanation": "انرژی خورشیدی از تابش پیوستهٔ خورشید به دست می‌آید."},
    {"q": "کدام سازوکار گیاهان برای ساخت قند از نور استفاده می‌کند؟", "options": ("تخمیر", "فتوسنتز", "تبخیر", "تنفس"), "a": 1, "explanation": "گیاهان با فتوسنتز از نور، آب و دی‌اکسید کربن قند می‌سازند."},
    {"q": "کدام زبان برای ساختاردهی محتوای صفحهٔ وب به کار می‌رود؟", "options": ("HTML", "SQL", "Bash", "Python"), "a": 0, "explanation": "HTML زبان نشانه‌گذاری ساختار محتوای وب است؛ ظاهر و رفتار معمولاً با CSS و JavaScript تکمیل می‌شود."},
    {"q": "در شطرنج، کدام مهره می‌تواند از روی مهره‌های دیگر بپرد؟", "options": ("رخ", "فیل", "اسب", "وزیر"), "a": 2, "explanation": "اسب تنها مهره‌ای است که می‌تواند از روی مهره‌ها بپرد."},
    {"q": "کدام‌یک پایتخت استرالیاست؟", "options": ("سیدنی", "ملبورن", "کانبرا", "پرت"), "a": 2, "explanation": "کانبرا پایتخت استرالیاست؛ سیدنی بزرگ‌ترین شهر آن است."},
    {"q": "اگر x + 5 = 12 باشد، x چند است؟", "options": ("۵", "۶", "۷", "۱۷"), "a": 2, "explanation": "با کم کردن ۵ از دو طرف، x برابر ۷ می‌شود."},
    {"q": "کدام یک برای انتقال پیام عصبی در بدن نقش اصلی دارد؟", "options": ("نورون", "گلبول قرمز", "پلاکت", "ماهیچه"), "a": 0, "explanation": "نورون‌ها سلول‌های تخصص‌یافتهٔ دستگاه عصبی هستند."},
    {"q": "یک ساعت چند ثانیه است؟", "options": ("۶۰۰", "۱۸۰۰", "۳۶۰۰", "۶۰٬۰۰۰"), "a": 2, "explanation": "۶۰ دقیقه × ۶۰ ثانیه برابر ۳۶۰۰ ثانیه است."},
    {"q": "کدام فلز در دمای اتاق مایع است؟", "options": ("آهن", "جیوه", "آلومینیوم", "مس"), "a": 1, "explanation": "جیوه در دمای اتاق مایع است؛ بسیاری از فلزها در این دما جامدند."},
    {"q": "کدام‌یک نزدیک‌ترین ستاره به زمین است؟", "options": ("خورشید", "شباهنگ", "قطبی", "پروکسیما قنطورس"), "a": 0, "explanation": "خورشید نزدیک‌ترین ستاره به زمین است."},
    {"q": "کدام عدد هم زوج است و هم اول؟", "options": ("۱", "۲", "۴", "۶"), "a": 1, "explanation": "۲ تنها عدد اول زوج است."},
    {"q": "حافظ شیرازی بیشتر با کدام قالب شعری شناخته می‌شود؟", "options": ("مثنوی", "غزل", "قصیده", "رباعی"), "a": 1, "explanation": "دیوان حافظ عمدتاً شامل غزل است."},
    {"q": "کدام‌یک سیستم‌عامل است؟", "options": ("لینوکس", "پایتون", "کروم", "گوگل"), "a": 0, "explanation": "لینوکس یک هسته/سیستم‌عامل است؛ بقیه زبان، مرورگر یا شرکت هستند."},
    {"q": "DNA در کدام بخش اصلی سلول قرار دارد؟", "options": ("غشا", "هسته", "ریبوزوم", "سیتوپلاسم"), "a": 1, "explanation": "بخش عمدهٔ DNA سلول‌های یوکاریوتی در هسته است."},
    {"q": "۲ به توان ۵ چند است؟", "options": ("۱۰", "۱۶", "۳۲", "۶۴"), "a": 2, "explanation": "۲×۲×۲×۲×۲ برابر ۳۲ است."},
    {"q": "بلندترین قلهٔ جهان کدام است؟", "options": ("دماوند", "اورست", "کلیمانجارو", "آلپ"), "a": 1, "explanation": "اورست با حدود ۸۸۴۹ متر بلندترین قلهٔ زمین است."},
    {"q": "کدام ویتامین با نور خورشید در پوست ساخته می‌شود؟", "options": ("A", "B12", "C", "D"), "a": 3, "explanation": "پوست با تابش UV ویتامین D می‌سازد."},
    {"q": "زبان رسمی برزیل کدام است؟", "options": ("اسپانیایی", "پرتغالی", "انگلیسی", "فرانسوی"), "a": 1, "explanation": "برزیل مستعمرهٔ پرتغال بود و زبان رسمی‌اش پرتغالی است."},
    {"q": "کدام‌یک واحد اندازه‌گیری حافظهٔ کامپیوتر است؟", "options": ("هرتز", "گیگابایت", "وات", "نیوتن"), "a": 1, "explanation": "گیگابایت واحد حجم داده است؛ هرتز بسامد و وات توان است."},
    {"q": "قلب انسان چند حفره دارد؟", "options": ("۲", "۳", "۴", "۵"), "a": 2, "explanation": "قلب دو دهلیز و دو بطن دارد؛ در مجموع ۴ حفره."},
    {"q": "کدام دانشمند نظریهٔ نسبیت را ارائه کرد؟", "options": ("نیوتن", "اینشتین", "گالیله", "بور"), "a": 1, "explanation": "آلبرت اینشتین نسبیت خاص (۱۹۰۵) و عام (۱۹۱۵) را ارائه کرد."},
    {"q": "رود نیل به کدام دریا می‌ریزد؟", "options": ("سرخ", "مدیترانه", "سیاه", "خزر"), "a": 1, "explanation": "نیل از شمال آفریقا به دریای مدیترانه می‌ریزد."},
    {"q": "در پایتون، خروجی len('سلام') چند است؟", "options": ("۳", "۴", "۵", "۸"), "a": 1, "explanation": "رشتهٔ «سلام» چهار نویسه دارد: س، ل، ا، م."},
    {"q": "کدام فلز رسانای الکتریکی بهتری است؟", "options": ("آهن", "مس", "نقره", "سرب"), "a": 2, "explanation": "نقره بالاترین رسانایی الکتریکی میان فلزها را دارد."},
    {"q": "مثنوی معنوی اثر کیست؟", "options": ("سعدی", "مولوی", "عطار", "حافظ"), "a": 1, "explanation": "مثنوی معنوی سرودهٔ جلال‌الدین محمد مولوی است."},
    {"q": "کدام سیاره حلقه‌های مشهور دارد؟", "options": ("زهره", "زحل", "مریخ", "عطارد"), "a": 1, "explanation": "زحل برجسته‌ترین سامانهٔ حلقه‌ها را دارد."},
    {"q": "مجموع اعداد ۱ تا ۱۰ چند است؟", "options": ("۴۵", "۵۰", "۵۵", "۶۰"), "a": 2, "explanation": "از فرمول n(n+1)/2: ده ضربدر یازده تقسیم بر دو برابر ۵۵ است."},
    {"q": "کدام اندام بدن انسولین ترشح می‌کند؟", "options": ("کبد", "لوزالمعده", "طحال", "تیروئید"), "a": 1, "explanation": "سلول‌های بتای لوزالمعده (پانکراس) انسولین می‌سازند."},
    {"q": "HTTP مخفف چیست؟", "options": ("HyperText Transfer Protocol", "High Tech Transfer Program", "HyperText Terminal Process", "Home Tool Transfer Protocol"), "a": 0, "explanation": "HTTP پروتکل انتقال ابرمتن برای وب است."},
    {"q": "کدام کشور بیشترین جمعیت جهان را دارد؟", "options": ("چین", "هند", "آمریکا", "اندونزی"), "a": 1, "explanation": "هند از سال ۲۰۲۳ پرجمعیت‌ترین کشور جهان است."},
    {"q": "صفر مطلق تقریباً چند درجهٔ سلسیوس است؟", "options": ("۰", "−۱۰۰", "−۲۷۳", "−۵۰۰"), "a": 2, "explanation": "صفر مطلق حدود −۲۷۳٫۱۵ درجهٔ سلسیوس است."},
    {"q": "کدام‌یک پستاندار است؟", "options": ("کوسه", "دلفین", "اختاپوس", "لاک‌پشت"), "a": 1, "explanation": "دلفین پستاندار دریایی است و به بچه‌هایش شیر می‌دهد."},
    {"q": "در مثلث قائم‌الزاویه، وتر برابر است با ریشهٔ دومِ...؟", "options": ("جمع دو ضلع", "مجموع مربع دو ضلع دیگر", "حاصل‌ضرب دو ضلع", "تفاضل دو ضلع"), "a": 1, "explanation": "قضیهٔ فیثاغورس: c² = a² + b²."},
    {"q": "کدام خط برای نوشتن فارسی استفاده می‌شود؟", "options": ("لاتین", "عربی/فارسی", "سیریلیک", "یونانی"), "a": 1, "explanation": "فارسی با الفبای عربی-فارسی نوشته می‌شود."},
    {"q": "کدام‌یک مرورگر وب نیست؟", "options": ("فایرفاکس", "سافاری", "اِج", "اکسل"), "a": 3, "explanation": "اکسل نرم‌افزار صفحه‌گسترده است، نه مرورگر."},
    {"q": "بزرگ‌ترین اندام بدن انسان کدام است؟", "options": ("کبد", "پوست", "مغز", "ریه"), "a": 1, "explanation": "پوست بزرگ‌ترین اندام بدن از نظر سطح و وزن است."},
    {"q": "کدام گاز باعث اثر گلخانه‌ای اصلی می‌شود؟", "options": ("هلیوم", "دی‌اکسید کربن", "نئون", "هیدروژن"), "a": 1, "explanation": "CO₂ مهم‌ترین گاز گلخانه‌ای ناشی از فعالیت انسان است."},
    {"q": "یک روز چند دقیقه است؟", "options": ("۱۲۰۰", "۱۴۴۰", "۱۶۰۰", "۲۴۰۰"), "a": 1, "explanation": "۲۴ ساعت × ۶۰ دقیقه برابر ۱۴۴۰ دقیقه است."},
    {"q": "کدام ورزش با «دانک» شناخته می‌شود؟", "options": ("فوتبال", "بسکتبال", "والیبال", "هندبال"), "a": 1, "explanation": "دانک یعنی کوبیدن توپ داخل حلقه در بسکتبال."},
    {"q": "نماد شیمیایی آهن کدام است؟", "options": ("Ir", "Fe", "In", "Fr"), "a": 1, "explanation": "Fe از نام لاتین آهن، ferrum، گرفته شده است."},
    {"q": "کدام‌یک زبان برنامه‌نویسی است؟", "options": ("HTML", "CSS", "جاوااسکریپت", "HTTP"), "a": 2, "explanation": "جاوااسکریپت زبان برنامه‌نویسی است؛ HTML و CSS زبان نشانه‌گذاری/استایل‌اند."},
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

def pick_joke(*, rng: random.Random | None = None) -> str:
    return (rng or random).choice(JOKES)

def rank_for_level(level: int) -> dict[str, object]:
    rank = RANKS[0]
    for candidate in RANKS:
        if level >= int(candidate["min_level"]):
            rank = candidate
    return rank

def next_rank(level: int) -> dict[str, object] | None:
    for candidate in RANKS:
        if int(candidate["min_level"]) > level:
            return candidate
    return None

def rank_bonus(xp: int, coins: int, *, level: int | None = None) -> Reward:
    """Apply the player's rank perk percentages to a reward."""
    rank = rank_for_level(level if level is not None else level_for_xp(xp))
    return Reward(
        xp=round(xp * (1 + float(rank["xp_bonus"]))),
        coins=round(coins * (1 + float(rank["coin_bonus"]))),
    )

def focus_cooldown_seconds(focus_level: int, *, base_seconds: int = 300) -> int:
    return max(60, round(base_seconds * (1 - min(max(0, focus_level), 10) * 0.05)))

def focus_question_xp(focus_level: int) -> int:
    return min(max(0, focus_level), 10) * 2

def networking_xp_bonus(networking_level: int) -> int:
    return min(max(0, networking_level), 10) * 2

def creativity_item_chance(creativity_level: int) -> float:
    return min(max(0, creativity_level), 10) * 0.03

def tag_item_key(tag_id: str) -> str:
    return f"tag_{tag_id.replace(' ', '_')}"

def tag_id_from_item(item_key: str) -> str | None:
    if not item_key.startswith("tag_"):
        return None
    for tag_id in TAGS:
        if tag_item_key(tag_id) == item_key:
            return tag_id
    return None


def eligible_achievements(
    player: dict, social_count: int, *, local_hour: int, skill_max_level: int = 10
) -> set[str]:
    if not isinstance(player, dict):
        player = dict(player)
    xp = int(player.get("xp", 0))
    coins = int(player.get("coins", 0))
    skill_levels = [int(player.get(f"{key}_skill", 0)) for key in SKILLS]
    checks = {
        "first_attendance": int(player.get("attendance_attempts", 0)) >= 1,
        "nerd": level_for_xp(xp) >= 10,
        "millionaire": coins >= 1000,
        "night_owl": int(player.get("night_attendance", 0)) >= 1,
        "social_butterfly": social_count >= 5,
        "survivor": int(player.get("survived_attempts", 0)) >= 20,
        "professor": any(level >= skill_max_level for level in skill_levels),
        "early_bird": int(player.get("morning_attendance", 0)) >= 1,
        "question_master": int(player.get("questions_correct", 0)) >= 20,
        "challenge_champ": int(player.get("challenge_wins", 0)) >= 10,
        "collector": int(player.get("items_bought", 0)) >= len(ITEMS),
        "streak_master": int(player.get("best_streak", 0)) >= 30,
        "skill_master": all(level >= skill_max_level for level in skill_levels),
        "event_hunter": int(player.get("events_participated", 0)) >= 10,
        "rich_kid": coins >= 5000,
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
    owner_ids: frozenset[int] = frozenset(),
) -> bool:
    return (
        challenger_id != target_id
        and challenger_id != owner_id
        and target_id != owner_id
        and challenger_id not in owner_ids
        and target_id not in owner_ids
        and not target_is_bot
        and target_status not in {"creator", "administrator", "left", "kicked"}
        and challenger_status not in {"creator", "administrator", "left", "kicked"}
    )
