from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class HelpEntry:
    command: str
    description: str
    usage: str
    examples: list[str]
    category: str
    aliases: list[str]


HELP_CATEGORIES = {
    "basic": "🎓 پایه",
    "progression": "📈 پیشرفت",
    "social": "🤝 اجتماعی",
    "economy": "💰 اقتصاد",
    "admin": "🛠️ مدیریت",
    "owner": "👑 مالک",
}

HELP_ENTRIES: list[HelpEntry] = [
    HelpEntry(
        command="join",
        description="عضویت در بازی و ساخت پروفایل",
        usage="/join",
        examples=["/join"],
        category="basic",
        aliases=[],
    ),
    HelpEntry(
        command="help",
        description="نمایش راهنما و دستورات",
        usage="/help [دستور]",
        examples=["/help", "/help daily", "/help skills"],
        category="basic",
        aliases=["start"],
    ),
    HelpEntry(
        command="profile",
        description="نمایش پروفایل، سطح، XP، سکه‌ها و آمار",
        usage="/profile",
        examples=["/profile", "/stats"],
        category="basic",
        aliases=["stats"],
    ),
    HelpEntry(
        command="daily",
        description="دریافت جایزه روزانه (با زنجیره روزانه بیشتر می‌شود)",
        usage="/daily",
        examples=["/daily"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="question",
        description="پاسخ دادن به سؤال روز برای کسب XP و سکه",
        usage="/question",
        examples=["/question", "/quiz"],
        category="progression",
        aliases=["quiz"],
    ),
    HelpEntry(
        command="skills",
        description="نمایش مهارت‌ها و سطح فعلی آن‌ها",
        usage="/skills",
        examples=["/skills"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="upgrade",
        description="ارتقای یک مهارت با سکه",
        usage="/upgrade <نام_مهارت>",
        examples=["/upgrade economy", "/upgrade هوش", "/upgrade luck"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="achievements",
        description="نمایش نشان‌های باز و قفل شده",
        usage="/achievements",
        examples=["/achievements"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="title",
        description="انتخاب عنوان پروفایل از بین عناوین باز شده",
        usage="/title",
        examples=["/title"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="collect",
        description="جمع‌آوری درآمد آفلاین (بر اساس مهارت سرمایه‌گذاری)",
        usage="/collect",
        examples=["/collect"],
        category="economy",
        aliases=[],
    ),
    HelpEntry(
        command="leaderboard",
        description="نمایش رتبه‌بندی‌ها (XP، سکه، حضور، زنجیره، نشان، چالش)",
        usage="/leaderboard [دسته]",
        examples=["/leaderboard", "/leaderboard coins", "/top"],
        category="social",
        aliases=["top"],
    ),
    HelpEntry(
        command="challenge",
        description="چالش دادن به یک بازیکن (ریپلای روی پیام او)",
        usage="/challenge (ریپلای روی پیام حریف)",
        examples=["/challenge"],
        category="social",
        aliases=[],
    ),
    HelpEntry(
        command="shop",
        description="نمایش فروشگاه آیتم‌ها",
        usage="/shop",
        examples=["/shop"],
        category="economy",
        aliases=[],
    ),
    HelpEntry(
        command="buy",
        description="خرید آیتم از فروشگاه",
        usage="/buy <آیتم>",
        examples=["/buy coffee", "/buy energy", "/buy lottery"],
        category="economy",
        aliases=[],
    ),
    HelpEntry(
        command="inventory",
        description="نمایش کیف وسایل و آیتم‌های فعال",
        usage="/inventory",
        examples=["/inventory", "/bag"],
        category="economy",
        aliases=["bag"],
    ),
    HelpEntry(
        command="use",
        description="استفاده از یک آیتم در کیف",
        usage="/use <آیتم>",
        examples=["/use coffee", "/use energy", "/use charm"],
        category="economy",
        aliases=[],
    ),
    HelpEntry(
        command="accept_mutes",
        description="پذیرش قوانین سکوت واقعی گروه",
        usage="/accept_mutes",
        examples=["/accept_mutes"],
        category="basic",
        aliases=[],
    ),
    HelpEntry(
        command="revoke_mutes",
        description="لغو پذیرش سکوت واقعی",
        usage="/revoke_mutes",
        examples=["/revoke_mutes"],
        category="basic",
        aliases=[],
    ),
    HelpEntry(
        command="mute",
        description="سکوت کردن کاربر (فقط مدیران، ریپلای روی پیام)",
        usage="/mute <مدت> (ریپلای)",
        examples=["/mute 30m", "/mute 2h", "/mute 1d"],
        category="admin",
        aliases=[],
    ),
    HelpEntry(
        command="unmute",
        description="برداشتن سکوت کاربر (فقط مدیران، ریپلای روی پیام)",
        usage="/unmute (ریپلای)",
        examples=["/unmute"],
        category="admin",
        aliases=[],
    ),
    HelpEntry(
        command="panel",
        description="پنل تنظیمات مالک (فقط در چت خصوصی)",
        usage="/panel",
        examples=["/panel"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="adminstats",
        description="آمار کلی ربات (فقط مالک در چت خصوصی)",
        usage="/adminstats",
        examples=["/adminstats"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="adjust",
        description="تغییر موجودی و XP بازیکن (فقط مالک در چت خصوصی)",
        usage="/adjust <group_id> <user_id> <coins> <xp>",
        examples=["/adjust -100123456 123456789 1000 500"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="broadcast",
        description="ارسال پیام همگانی به همه گروه‌ها (فقط مالک در چت خصوصی)",
        usage="/broadcast <متن>",
        examples=["/broadcast سلام دوستان!"],
        category="owner",
        aliases=[],
    ),
]


def get_help_text(category: str | None = None) -> str:
    """Get formatted help text for a category or all categories."""
    if category:
        entries = [e for e in HELP_ENTRIES if e.category == category]
        if not entries:
            return "دسته‌بندی پیدا نشد."
        cat_name = HELP_CATEGORIES.get(category, category)
        lines = [f"{cat_name} — راهنما", ""]
        for entry in entries:
            lines.append(f"📌 <b>/{entry.command}</b> — {entry.description}")
            lines.append(f"   نحوه استفاده: <code>{entry.usage}</code>")
            if entry.examples:
                lines.append(f"   مثال: {' | '.join(f'<code>{ex}</code>' for ex in entry.examples)}")
            if entry.aliases:
                lines.append(f"   مستعار: {', '.join(f'/{a}' for a in entry.aliases)}")
            lines.append("")
        return "\n".join(lines).strip()

    # All categories
    lines = ["🎓 <b>راهنماي کامل Sampadac</b>", ""]
    lines.append("سلام! من ربات سمپادک هستم. اینجا همه دستورات رو برات دسته‌بندی کردم:")
    lines.append("")

    for cat_key, cat_name in HELP_CATEGORIES.items():
        entries = [e for e in HELP_ENTRIES if e.category == cat_key]
        if not entries:
            continue
        lines.append(f"━━━ {cat_name} ━━━")
        for entry in entries:
            aliases = f" (/{', /'.join(entry.aliases)})" if entry.aliases else ""
            lines.append(f"  /{entry.command}{aliases} — {entry.description}")
        lines.append("")

    lines.append("💡 <b>نکته:</b> برای جزئیات هر دستور، بنویس: <code>/help <دستور></code>")
    lines.append("مثال: <code>/help daily</code> یا <code>/help skills</code>")
    lines.append("")
    lines.append("🎮 <b>شروع سریع:</b>")
    lines.append("  1. /join — عضو شو")
    lines.append("  2. «استاد حاضر» بگو — اعلام حضور کن")
    lines.append("  3. /daily — جایزه روزانه بگیر")
    lines.append("  4. /question — سؤال روز رو جواب بده")
    lines.append("  5. /skills — مهارت‌هارو ببین و /upgrade کن")
    lines.append("")
    lines.append("🤝 <b>تعاملات:</b> روی پیام دوستان ریپلای کن و /challenge بزن!")
    lines.append("🏆 <b>رتبه‌بندی:</b> /leaderboard برای دیدن جدول افتخار")
    lines.append("🛍️ <b>فروشگاه:</b> /shop برای خرید آیتم‌های باحال")
    lines.append("")
    lines.append("موفق باشی! 😎")

    return "\n".join(lines)


def get_command_help(command: str) -> str | None:
    """Get detailed help for a specific command."""
    command = command.lower().lstrip("/")
    for entry in HELP_ENTRIES:
        if entry.command == command or command in entry.aliases:
            lines = [f"📖 <b>راهنما: /{entry.command}</b>", ""]
            lines.append(f"📝 <b>توضیح:</b> {entry.description}")
            lines.append(f"⌨️ <b>نحوه استفاده:</b> <code>{entry.usage}</code>")
            if entry.examples:
                lines.append(f"💡 <b>مثال‌ها:</b>")
                for ex in entry.examples:
                    lines.append(f"   • <code>{ex}</code>")
            if entry.aliases:
                lines.append(f"🔄 <b>مستعارها:</b> {', '.join(f'/{a}' for a in entry.aliases)}")
            lines.append(f"📂 <b>دسته:</b> {HELP_CATEGORIES.get(entry.category, entry.category)}")
            return "\n".join(lines)
    return None


def get_contextual_help(context: str) -> str:
    """Get contextual help based on what the user is doing."""
    contextual = {
        "new_player": (
            "🎓 <b>خوش اومدی به سمپادک!</b>\n\n"
            "برای شروع:\n"
            "1️⃣ /join — عضو بازی شو\n"
            "2️⃣ بنویس «استاد حاضر» یا «حاضر» — اعلام حضور کن\n"
            "3️⃣ /daily — جایزه روزانه بگیر\n"
            "4️⃣ /question — سؤال روز رو جواب بده\n\n"
            "💡 نکته: هر روز یک بار می‌تونی حضور بدی و سؤال رو جواب بدی.\n"
            "🎁 هر ۷ روز یه جایزه ویژه می‌گیری (زنجیره روزانه)!\n\n"
            "برای دیدن همه دستورات: /help"
        ),
        "attendance": (
            "🎓 <b>اعلام حضور</b>\n\n"
            "بنویس: <b>استاد حاضر</b> یا <b>حاضر</b>\n\n"
            "🎲 شانس پیش‌فرض: ۵۰٪\n"
            "✅ موفق: XP + سکه می‌گیری\n"
            "❌ ناموفق: ممکنه محرومیت داخل بازی بگیری\n\n"
            "🔧 مهارت‌های موثر:\n"
            "• 🍀 شانس — شانس موفقیت رو بیشتر می‌کنه\n"
            "• 💸 اقتصاد — سکه‌های بیشتر می‌گیری\n"
            "• 🛡️ مقاومت — مدت محرومیت رو کم می‌کنه\n"
            "• 🏃 فرار — شانس دوری از محرومیت\n\n"
            "⏰ کول‌داون: ۵ دقیقه بین هر حضور"
        ),
        "daily": (
            "🎁 <b>جایزه روزانه</b>\n\n"
            "هر روز یک بار /daily بزن و جایزه بگیر!\n\n"
            "🔥 <b>زنجیره روزانه:</b>\n"
            "• روز ۱ تا ۶: جایزه معمولی\n"
            "• روز ۷: 🎉 +۲۵ سکه، +۱۰ XP اضافه\n"
            "• روز ۱۴: 🎉 +۵۰ سکه، +۲۰ XP اضافه\n"
            "• روز ۳۰: 🎉 +۱۰۰ سکه، +۴۰ XP اضافه\n\n"
            "💡 مهارت 🏦 سرمایه‌گذاری روی درآمد آفلاین اثر داره، نه روزانه.\n"
            "⚠️ اگه یه روز جا بزنی، زنجیره ریست می‌شه!"
        ),
        "question": (
            "🧩 <b>سؤال روز</b>\n\n"
            "هر روز یک سؤال چهارگزینه‌ای داری.\n"
            "✅ جواب درست: +XP و +سکه\n"
            "❌ جواب غلط: هیچی نمی‌گیری (جریمه هم نداره)\n\n"
            "🔧 مهارت موثر:\n"
            "• 🧠 هوش — ۴ XP بیشتر برای هر سطح\n\n"
            "⚡ آیتم‌های مفید:\n"
            "• 🖊️ خودکار طلایی — جایزه دوبرابر\n"
            "• ⚡ نوشابه انرژی‌زا — ۲۰٪ XP بیشتر\n\n"
            "🎲 رویداد «امتحان غافلگیرانه» = XP اضافه!"
        ),
        "skills": (
            "🧠 <b>مهارت‌ها</b>\n\n"
            "با /skills مهارت‌هات رو ببین و با /upgrade ارتقا بده.\n\n"
            "📋 لیست مهارت‌ها:\n"
            "• 💸 اقتصاد — سکه بیشتر در حضور\n"
            "• 🧠 هوش — XP بیشتر در سؤال\n"
            "• 🍀 شانس — شانس موفقیت و جایزه اضافه\n"
            "• 🏦 سرمایه‌گذاری — درآمد آفلاین بیشتر\n"
            "• 🛡️ مقاومت — محرومیت کمتر\n"
            "• 🏃 فرار — شانس دوری از محرومیت\n"
            "• ✨ کاریزما — جایزه بیشتر از چالش‌ها\n"
            "• 🎨 خلاقیت — آیتم‌های نادر در رویدادها\n"
            "• 🎯 تمرکز — کول‌داون کمتر، XP سؤال بیشتر\n"
            "• 🤝 شبکه‌سازی — XP بیشتر از تعاملات\n\n"
            "💰 هزینه: با هر سطح بیشتر می‌شه (ضریب قابل تنظیم توسط مالک)"
        ),
        "shop": (
            "🛍️ <b>فروشگاه</b>\n\n"
            "/shop برای دیدن آیتم‌ها\n"
            "/buy <آیتم> برای خرید\n"
            "/inventory برای دیدن کیف\n"
            "/use <آیتم> برای استفاده\n\n"
            "📦 آیتم‌ها:\n"
            "• ☕ قهوه (۲۵) — ۱۵ XP فوری\n"
            "• 📓 دفترچه (۴۵) — ۳۰ XP فوری\n"
            "• 🍀 طلسم شانس (۶۰) — ۲۰ سکه اضافه حضور بعد\n"
            "• ⚡ نوشابه انرژی (۷۰) — ۲۰٪ XP بیشتر ۲۴ ساعته\n"
            "• 🎟️ برگه معافیت (۸۰) — جلوگیری از ۱ محرومیت\n"
            "• 🖊️ خودکار طلایی (۹۰) — جایزه سؤال دوبرابر\n"
            "• 💎 کارت VIP (۱۲۰) — عنوان ویژه\n"
            "• 🍕 پیتزا (۱۰۰) — ۵۰ XP + ۲۰ سکه\n"
            "• 📚 کتاب مرجع (۱۵۰) — ۱۰۰ XP\n"
            "• 🎰 بلیط شانس (۲۰۰) — ۱۰۰ تا ۵۰۰ سکه\n"
            "• 🛡️ سپر محافظت (۱۸۰) — ۳ محرومیت\n"
            "• ✨ دوبرابر XP (۲۵۰) — XP دوبرابر ۱ ساعته\n"
            "• 🍀 شانس‌آور (۳۰۰) — ۱۰٪ شانس بیشتر ۲۴ ساعته"
        ),
        "challenge": (
            "🎯 <b>چالش</b>\n\n"
            "روی پیام حریف ریپلای کن و /challenge بزن.\n"
            "حریف باید قبول کنه (دکمه «قبول چالش»).\n\n"
            "⚔️ محاسبه قدرت:\n"
            "سطح × ۲ + شانس + مقاومت + کاریزما + رندوم (۰-۱۲)\n\n"
            "🏆 برنده: ۳۰ XP + ۲۵ سکه + کاریزما\n"
            "🥈 بازنده: ۵ XP\n\n"
            "⏳ کول‌داون: ۶ ساعت بین چالش‌ها\n"
            "🚫 حریف تکراری: ۲۴ ساعت"
        ),
        "events": (
            "🎲 <b>رویدادهای گروهی</b>\n\n"
            "به صورت تصادفی در گروه فعال می‌شن:\n\n"
            "📝 امتحان غافلگیرانه — سؤال روز XP اضافه\n"
            "🏖️ تعطیلی مدرسه — همه سکه می‌گیرن\n"
            "📚 روز امتحان — پاداش حضور دوبرابر\n"
            "🔔 زنگ تفریح — سکه اضافه در حضور\n"
            "🕵️ بازرس مدرسه — XP اضافه، شانس مهم\n"
            "💼 روز شغلی — مهارت اقتصاد دوبرابر\n"
            "⚽ روز ورزشی — همه XP و سکه بیشتر\n"
            "🎨 جشنواره هنر — خلاقیت مهمه\n"
            "🔬 نمایشگاه علم — سؤال دوبرابر\n"
            "🚌 سفر مدرسه — همه آنلاین‌ها جایزه\n\n"
            "⏰ فرکانس و مدت توسط مالک تنظیم می‌شه"
        ),
    }
    return contextual.get(context, "راهنما برای این بخش در دسترس نیست. /help رو امتحان کن!")


def get_quick_tips() -> str:
    """Get quick tips for players."""
    tips = [
        "💡 <b>نکات سریع:</b>",
        "",
        "• هر روز /daily و /question رو فراموش نکن!",
        "• مهارت 🍀 شانس رو اول ارتقا بده — روی همه چی اثر داره",
        "• 🏦 سرمایه‌گذاری برای درآمد آفلاین حیاتی هست",
        "• آیتم ⚡ نوشابه انرژی قبل از سؤال روز بزن",
        "• 🎟️ برگه معافیت برای مواقع خطرناک نگه دار",
        "• چالش با دوستان XP خوبی میده — ازش استفاده کن",
        "• زنجیره روزانه رو نریز — جایزه‌های نقطه عطف باحال داره",
        "• رویدادها رو از دست نده — جایزه‌های گروهی دارن",
        "• مهارت 🎯 تمرکز کول‌داون حضور رو کم می‌کنه",
        "• /leaderboard coins برای دیدن ثروتمندها",
        "",
        "موفق باشی! 😎",
    ]
    return "\n".join(tips)