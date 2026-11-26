from __future__ import annotations

import html
from dataclasses import dataclass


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
        description="نمایش رتبه‌بندی‌ها (XP، سکه، حضور، امتیاز، زنجیره، نشان، چالش)",
        usage="/leaderboard [دسته]",
        examples=["/leaderboard", "/leaderboard coins", "/leaderboard points", "/top"],
        category="social",
        aliases=["top"],
    ),
    HelpEntry(
        command="rank",
        description="نمایش رتبه فعلی، مزایا و نردبان کامل رتبه‌ها",
        usage="/rank",
        examples=["/rank"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="points",
        description="نمایش امتیازهای خودت و جدول امتیاز هر فعالیت",
        usage="/points",
        examples=["/points"],
        category="progression",
        aliases=[],
    ),
    HelpEntry(
        command="tag",
        description="دیدن و انتخاب تگ پروفایل (تگ‌ها از فروشگاه یا با /grant مالک)",
        usage="/tag",
        examples=["/tag", "/tags"],
        category="social",
        aliases=["tags"],
    ),
    HelpEntry(
        command="joke",
        description="یک جوک کلاسی تصادفی 😄",
        usage="/joke",
        examples=["/joke", "/jok"],
        category="social",
        aliases=["jok"],
    ),
    HelpEntry(
        command="tips",
        description="نکات سریع برای پیشرفت در بازی",
        usage="/tips",
        examples=["/tips", "/hint"],
        category="basic",
        aliases=["hint", "hints"],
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
        description="پنل تنظیمات مالک (خصوصی یا گروه، فقط مالک)",
        usage="/panel",
        examples=["/panel"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="ownerhelp",
        description="فهرست کامل قدرت‌های مالک با فرمت و آرگومان‌ها",
        usage="/ownerhelp",
        examples=["/ownerhelp", "/godhelp"],
        category="owner",
        aliases=["godhelp"],
    ),
    HelpEntry(
        command="adminstats",
        description="آمار کلی ربات (فقط مالک)",
        usage="/adminstats",
        examples=["/adminstats"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="adjust",
        description="تغییر موجودی و XP بازیکن (فقط مالک)",
        usage="/adjust <group_id> <user_id> <coins> <xp>",
        examples=["/adjust -100123456 123456789 1000 500"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="broadcast",
        description="ارسال پیام همگانی به همه گروه‌ها (فقط مالک)",
        usage="/broadcast <متن>",
        examples=["/broadcast سلام دوستان!"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="give",
        description="دادن (یا کم کردن) سکه و XP به بازیکن (فقط مالک)",
        usage="/give [user_id] <coins> [xp] — در گروه ریپلای هم کار می‌کند",
        examples=["/give 100 50 (ریپلای)", "/give 123456789 100"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="setpoints",
        description="تنظیم امتیاز بازیکن (فقط مالک)",
        usage="/setpoints [user_id] <N>",
        examples=["/setpoints 50 (ریپلای)"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="setskill",
        description="تنظیم سطح مهارت بازیکن ۰ تا ۱۰ (فقط مالک)",
        usage="/setskill [user_id] <skill> <0-10>",
        examples=["/setskill luck 10 (ریپلای)", "/setskill هوش 5"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="grant",
        description="دادن تگ رایگان به بازیکن (فقط مالک)",
        usage="/grant [user_id] <tag|all>",
        examples=["/grant legend (ریپلای)", "/grant all"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="unlock",
        description="باز کردن نشان برای بازیکن (فقط مالک)",
        usage="/unlock [user_id] <achievement|all>",
        examples=["/unlock first_attendance (ریپلای)", "/unlock all"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="giveitem",
        description="دادن آیتم به بازیکن (فقط مالک)",
        usage="/giveitem [user_id] <item> [count]",
        examples=["/giveitem lottery 3 (ریپلای)"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="resetcooldown",
        description="صفر کردن کول‌داون‌ها و محرومیت (فقط مالک)",
        usage="/resetcooldown [user_id|all]",
        examples=["/resetcooldown (ریپلای)", "/resetcooldown all"],
        category="owner",
        aliases=["resetcd"],
    ),
    HelpEntry(
        command="forceevent",
        description="شروع فوری یک رویداد گروهی (فقط مالک)",
        usage="/forceevent <event_key> [minutes]",
        examples=["/forceevent exam_day", "/forceevent school_holiday 30"],
        category="owner",
        aliases=[],
    ),
    HelpEntry(
        command="setsetting",
        description="تغییر هر تنظیم گروه از راه فرمان (فقط مالک)",
        usage="/setsetting <key> <value>",
        examples=["/setsetting attendance_probability 0.7", "/setsetting daily_coins 100"],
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
            lines.append(f"   نحوه استفاده: <code>{html.escape(entry.usage)}</code>")
            if entry.examples:
                lines.append(
                    f"   مثال: {' | '.join(f'<code>{html.escape(ex)}</code>' for ex in entry.examples)}"
                )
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

    lines.append("💡 <b>نکته:</b> برای جزئیات هر دستور، بنویس: <code>/help &lt;دستور&gt;</code>")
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
            lines.append(f"⌨️ <b>نحوه استفاده:</b> <code>{html.escape(entry.usage)}</code>")
            if entry.examples:
                lines.append("💡 <b>مثال‌ها:</b>")
                for ex in entry.examples:
                    lines.append(f"   • <code>{html.escape(ex)}</code>")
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
            "• 🏃 فرار — شانس دوری از محرومیت\n"
            "• 🎯 تمرکز — کول‌داون کمتر (تا ۵۰٪)\n"
            "• 🎨 خلاقیت — شانس آیتم رایگان در رویدادها\n\n"
            "⏰ کول‌داون: ۵ دقیقه (با تمرکز و ⏰ ساعت زنگ‌دار کمتر می‌شه)\n"
            "🎯 هر حضور موفق +۲ امتیاز هم داره (/points)"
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
            "🔧 مهارت‌های موثر:\n"
            "• 🧠 هوش — ۴ XP بیشتر برای هر سطح\n"
            "• 🎯 تمرکز — ۲ XP بیشتر برای هر سطح\n\n"
            "⚡ آیتم‌های مفید:\n"
            "• 🖊️ خودکار طلایی — جایزه دوبرابر\n"
            "• ⚡ نوشابه انرژی‌زا — ۲۰٪ XP بیشتر\n"
            "• ✨ دوبرابر XP — همه XPها دوبرابر ۱ ساعت\n\n"
            "🎲 رویداد «امتحان غافلگیرانه» = XP اضافه، «نمایشگاه علم» = دوبرابر!\n"
            "💡 بعد از جواب، توضیح آموزشی سؤال رو هم می‌بینی.\n"
            "🎯 جواب درست +۵ امتیاز (/points)"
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
            "/buy &lt;آیتم&gt; برای خرید\n"
            "/inventory برای دیدن کیف\n"
            "/use &lt;آیتم&gt; برای استفاده\n\n"
            "📦 آیتم‌ها:\n"
            "• 🍫 خوراکی (۱۵) — ۸ XP فوری\n"
            "• ☕ قهوه (۲۵) — ۱۵ XP فوری\n"
            "• 📓 دفترچه (۴۵) — ۳۰ XP فوری\n"
            "• 🍀 طلسم شانس (۶۰) — ۲۰ سکه اضافه حضور بعد\n"
            "• ⚡ نوشابه انرژی (۷۰) — ۲۰٪ XP بیشتر ۲۴ ساعته\n"
            "• 🎟️ برگه معافیت (۸۰) — جلوگیری از ۱ محرومیت\n"
            "• 🖊️ خودکار طلایی (۹۰) — جایزه سؤال دوبرابر\n"
            "• 🍕 پیتزا (۱۰۰) — ۵۰ XP + ۲۰ سکه\n"
            "• 💎 کارت VIP (۱۲۰) — عنوان ویژه\n"
            "• 📚 کتاب مرجع (۱۵۰) — ۱۰۰ XP\n"
            "• ⏰ ساعت زنگ‌دار (۱۶۰) — کول‌داون حضور نصف، ۲۴ ساعته\n"
            "• 🛡️ سپر محافظت (۱۸۰) — ۳ برگه معافیت یکجا\n"
            "• 🎰 بلیط شانس (۲۰۰) — ۱۰۰ تا ۵۰۰ سکه\n"
            "• 🎧 هدفون (۲۲۰) — درآمد آفلاین ۱.۵ برابر ۲۴ ساعته\n"
            "• ✨ دوبرابر XP (۲۵۰) — XP دوبرابر ۱ ساعته\n"
            "• 🍀 شانس‌آور (۳۰۰) — ۱۰٪ شانس بیشتر ۲۴ ساعته\n"
            "• 🏷️ تگ‌های پروفایل (۱۵۰ تا ۵۰۰) — 😎🎮📚⚽🎨🤡🦉🔥\n\n"
            "💡 تگ‌ها یک‌بار خرید می‌شن و با /tag انتخابشون کن.\n"
            "🛒 توی /shop دکمهٔ خرید هر آیتم هست — لازم نیست اسم تایپ کنی!"
        ),
        "challenge": (
            "🎯 <b>چالش</b>\n\n"
            "روی پیام حریف ریپلای کن و /challenge بزن.\n"
            "حریف باید قبول کنه (دکمه «قبول چالش»).\n\n"
            "⚔️ محاسبه قدرت:\n"
            "سطح × ۲ + شانس + مقاومت + کاریزما + رندوم (۰-۱۲)\n\n"
            "🏆 برنده: ۳۰ XP + ۲۵ سکه + کاریزما + پاداش رتبه + 🎯 ۱۰ امتیاز\n"
            "🥈 بازنده: ۵ XP + 🎯 ۲ امتیاز\n"
            "🤝 شبکه‌سازی: هر سطح +۲ XP برای هر دو طرف\n\n"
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
        "• 🎯 امتیاز جمع کن: حضور ۲، سؤال ۵، برد چالش ۱۰ — /points",
        "• با بالا رفتن سطح، رتبه و پاداش‌هات بیشتر می‌شه — /rank",
        "• تگ پروفایلت رو از /shop بخر و با /tag بزن",
        "• 🎧 هدفون درآمد آفلاینت رو ۱.۵ برابر می‌کنه",
        "• حوصله‌ات سر رفت؟ /joke بزن 😄",
        "",
        "موفق باشی! 😎",
    ]
    return "\n".join(tips)
