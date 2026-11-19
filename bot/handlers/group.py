from __future__ import annotations

import html
import json
import random
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, ChatPermissions, Message

from ..database import Database, parse_time, utc_now
from ..game import (
    SKILLS,
    attendance_reward,
    attendance_roll,
    level_for_xp,
    passive_income,
    pick_question,
    punishment_lock_minutes,
    question_reward,
    skill_cost,
    xp_to_next_level,
)
from ..keyboards import challenge_keyboard, question_keyboard

router = Router(name="group_game")
LOCAL_TZ = ZoneInfo("Asia/Tehran")
ATTENDANCE_COOLDOWN_SECONDS = 5 * 60


def today_key() -> str:
    return datetime.now(LOCAL_TZ).date().isoformat()


def display_name(user) -> str:
    return user.full_name or user.username or str(user.id)


def format_duration(until: datetime | None) -> str:
    if not until:
        return ""
    seconds = max(0, int((until - datetime.now(UTC)).total_seconds()))
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes} دقیقه و {seconds} ثانیه" if seconds else f"{minutes} دقیقه"


async def register_current_group(message: Message, db: Database) -> None:
    if message.chat.type in {"group", "supergroup"}:
        await db.register_group(message.chat.id, message.chat.title or "Telegram group")


async def get_active_player(message: Message, db: Database):
    if not message.from_user:
        return None
    await register_current_group(message, db)
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.answer("اول باید عضو بازی بشی: /join 🎓")
        return None
    settings = await db.settings(message.chat.id)
    if settings["game_enabled"] != "1":
        await message.answer("🎮 بازی فعلاً توسط مدیر غیرفعال است.")
        return None
    until = parse_time(player["lock_until"])
    if until and until > datetime.now(UTC):
        await message.answer(f"🚪 فعلاً از امکانات بازی محرومی. زمان باقی‌مانده: {format_duration(until)}")
        return None
    if until:
        await db.update_player(message.chat.id, message.from_user.id, {"lock_until": None})
    await db.update_player(message.chat.id, message.from_user.id, {"last_active": utc_now()})
    return player


async def apply_real_mute(bot: Bot, chat_id: int, target_id: int, minutes: int, owner_id: int) -> tuple[bool, str]:
    """Mute only an enrolled non-admin player in a supergroup. Fail closed."""
    try:
        chat = await bot.get_chat(chat_id)
        if chat.type != "supergroup":
            return False, "سکوت واقعی فقط در سوپرگروه تلگرام پشتیبانی می‌شود."
        bot_user = await bot.get_me()
        bot_member = await bot.get_chat_member(chat_id, bot_user.id)
        if bot_member.status != "administrator" or not getattr(bot_member, "can_restrict_members", False):
            return False, "ربات دسترسی محدود کردن اعضا را ندارد."
        target = await bot.get_chat_member(chat_id, target_id)
        if target_id in {bot_user.id, owner_id}:
            return False, "کاربر محافظت‌شده است."
        if target.status in {"creator", "administrator", "restricted", "left", "kicked"}:
            return False, "مدیران، سازنده و اعضای خارج‌شده قابل جریمه نیستند."
        until = datetime.now(UTC) + timedelta(minutes=max(1, min(minutes, 30)))
        permissions = ChatPermissions(
            can_send_messages=False,
            can_send_audios=False,
            can_send_documents=False,
            can_send_photos=False,
            can_send_videos=False,
            can_send_video_notes=False,
            can_send_voice_notes=False,
            can_send_polls=False,
            can_send_other_messages=False,
            can_add_web_page_previews=False,
            can_react_to_messages=False,
        )
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=target_id,
            permissions=permissions,
            use_independent_chat_permissions=True,
            until_date=until,
        )
        return True, "سکوت واقعی با موفقیت اعمال شد."
    except (TelegramBadRequest, TelegramForbiddenError) as exc:
        return False, f"تلگرام اجازهٔ سکوت نداد: {str(exc)[:140]}"


async def punish_player(message: Message, bot: Bot, db: Database, player, settings: dict[str, str], owner_id: int) -> str:
    chat_id = message.chat.id
    user_id = message.from_user.id
    available: list[str] = []
    if settings["bot_lockout_enabled"] == "1":
        available.append("bot")
    if settings["real_mutes_enabled"] == "1" and int(player["consent_real_mute"]):
        available.append("mute")
    if not available:
        await db.audit(chat_id, "attendance_no_punishment_configured", target_id=user_id)
        return "😅 بدشانسی آوردی، ولی مدیر بازی هیچ مجازاتی فعال نکرده!"

    selected = random.choice(available)
    if selected == "mute":
        minutes = int(settings["real_mute_minutes"])
        success, detail = await apply_real_mute(bot, chat_id, user_id, minutes, owner_id)
        if success:
            await db.audit(chat_id, "real_mute", target_id=user_id, details=f"{minutes} minutes")
            return f"🔇 {html.escape(display_name(message.from_user))} برای {minutes} دقیقه از چت سکوت گرفت!"
        # A failed Telegram mute never turns into a permanent/unclear restriction.
        if settings["bot_lockout_enabled"] != "1":
            await db.audit(chat_id, "real_mute_failed", target_id=user_id, details=detail)
            return f"⚠️ مجازات واقعی اجرا نشد؛ {detail}"
        await db.audit(chat_id, "real_mute_fallback", target_id=user_id, details=detail)

    base = int(settings["bot_lockout_minutes"])
    minutes = punishment_lock_minutes(int(player["resilience_skill"]), base_minutes=base)
    until = datetime.now(UTC) + timedelta(minutes=minutes)
    await db.update_player(chat_id, user_id, {"lock_until": until.isoformat(timespec="seconds")})
    await db.audit(chat_id, "bot_lockout", target_id=user_id, details=f"{minutes} minutes")
    return f"🚪 {html.escape(display_name(message.from_user))} از امکانات بازی برای {minutes} دقیقه محروم شد!"


@router.message(Command("start", "help"))
async def help_command(message: Message, db: Database) -> None:
    if message.chat.type == "private":
        await message.answer("سلام! من ربات مدرسه RPG هستم. من را به گروه اضافه کن و برای فعال‌سازی بازی /join را بزن.")
        return
    await register_current_group(message, db)
    await message.answer(
        "🎓 <b>مدرسه RPG</b>\n\n"
        "/join — عضویت در بازی\n"
        "/profile — پروفایل و آمار\n"
        "/daily — جایزهٔ روزانه\n"
        "/question — سؤال روز\n"
        "/skills — مهارت‌ها\n"
        "/upgrade economy — ارتقای مهارت\n"
        "/collect — دریافت درآمد آفلاین\n"
        "/inventory — کیف وسایل | /shop — فروشگاه\n"
        "/accept_mutes و /revoke_mutes — پذیرش یا لغو سکوت واقعی\n"
        "/challenge — روی پیام یک نفر ریپلای کن و چالش بده\n"
        "/leaderboard — برترین دانش‌آموزها\n"
        "/shop و /buy coffee — فروشگاه | /inventory — کیف وسایل\n\n"
        "یا بنویس: <b>استاد حاضر</b> یا <b>حاضر</b> 😎",
        parse_mode="HTML",
    )


@router.message(Command("join"))
async def join_command(message: Message, db: Database) -> None:
    if message.chat.type not in {"group", "supergroup"} or not message.from_user or message.from_user.is_bot:
        await message.answer("برای عضویت، این دستور را داخل گروه بفرست.")
        return
    await register_current_group(message, db)
    created = await db.join_player(message.chat.id, message.from_user.id, message.from_user.username, display_name(message.from_user))
    settings = await db.settings(message.chat.id)
    mute_note = (
        "\n\n🔇 سکوت واقعی گروه فقط در صورت فعال بودن توسط مالک و پذیرش جداگانهٔ خودت ممکن است. "
        "برای پذیرش قوانین و فعال کردن امکان آن، /accept_mutes را بزن. "
        "هر زمان هم خواستی می‌توانی با /revoke_mutes انصراف بدهی."
        if settings["real_mutes_enabled"] == "1" else
        "\n\n🔇 سکوت واقعی فعلاً خاموش است؛ اگر بعداً فعال شود، باز هم به پذیرش جداگانهٔ خودت نیاز دارد."
    )
    if created:
        await message.answer(
            f"🎓 {html.escape(display_name(message.from_user))} وارد مدرسه شد! پروفایلت ساخته شد.\n"
            "قوانین بازی: اعلام حضور ۵۰/۵۰ است؛ ممکن است پاداش بگیری یا برای مدتی از امکانات بازی محروم شوی."
            + mute_note + "\n\nبرای شروع «استاد حاضر» بگو.",
        )
    else:
        await message.answer("تو از قبل دانش‌آموز این مدرسه‌ای! خوش برگشتی 😎" + mute_note)


@router.message(Command("accept_mutes"))
async def accept_mutes_command(message: Message, db: Database) -> None:
    if message.chat.type not in {"group", "supergroup"} or not message.from_user:
        await message.answer("این دستور را داخل گروه اجرا کن.")
        return
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.answer("اول با /join وارد بازی شو.")
        return
    settings = await db.settings(message.chat.id)
    if settings["real_mutes_enabled"] != "1":
        await message.answer("سکوت واقعی فعلاً توسط مالک بازی خاموش است. بعداً می‌توانی دوباره این دستور را بزنی.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {"consent_real_mute": 1})
    minutes = int(settings["real_mute_minutes"])
    await message.answer(
        f"✅ پذیرش ثبت شد. از این به بعد، در صورت باختن در اعلام حضور، "
        f"ممکن است به‌صورت تصادفی تا {minutes} دقیقه سکوت واقعی گروه اعمال شود. "
        "هر زمان خواستی با /revoke_mutes این پذیرش را لغو کن. اگر مدت مجازات تغییر کند، باید دوباره پذیرش بدهی."
    )


@router.message(Command("revoke_mutes"))
async def revoke_mutes_command(message: Message, db: Database) -> None:
    if message.chat.type not in {"group", "supergroup"} or not message.from_user:
        await message.answer("این دستور را داخل گروه اجرا کن.")
        return
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.answer("تو عضو بازی نیستی.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {"consent_real_mute": 0})
    await message.answer("✅ پذیرش سکوت واقعی لغو شد. از این به بعد فقط محرومیت داخل بازی ممکن است.")


@router.message(Command("profile", "stats"))
async def profile_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    now = datetime.now(UTC)
    collected_at = parse_time(player["last_passive_collect"]) or now
    hours = max(0, (now - collected_at).total_seconds() / 3600)
    income = passive_income(hours, int(player["business_skill"]), cap_hours=int(settings["passive_cap_hours"]))
    level = level_for_xp(int(player["xp"]))
    text = (
        f"🎓 <b>پروندهٔ دانش‌آموزی {html.escape(player['first_name'])}</b>\n\n"
        f"⭐ Level: <b>{level}</b>\n"
        f"✨ XP: <b>{player['xp']}</b> (تا سطح بعدی: {xp_to_next_level(int(player['xp']))})\n"
        f"🪙 Coins: <b>{player['coins']}</b>\n"
        f"💤 درآمد آفلاین آماده: <b>{income}</b> سکه\n\n"
        f"📚 مهارت‌ها: اقتصاد {player['economy_skill']} | درس {player['study_skill']} | شانس {player['luck_skill']}\n"
        f"🏦 سرمایه‌گذاری {player['business_skill']} | مقاومت {player['resilience_skill']}\n"
        f"\n🗓️ عضو از: {str(player['joined_at'])[:10]}"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("skills"))
async def skills_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    lines = ["🧠 <b>مهارت‌های تو</b>", "برای ارتقا: <code>/upgrade economy</code>", ""]
    for key, info in SKILLS.items():
        level = int(player[f"{key}_skill"])
        lines.append(f"{info['name']} — سطح {level}: {info['description']} (هزینهٔ بعدی: {skill_cost(key, level)} سکه)")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("upgrade"))
async def upgrade_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    key = (command.args or "").strip().lower()
    if key not in SKILLS:
        await message.answer("مهارت نامعتبره. یکی از این‌ها رو انتخاب کن: economy, study, luck, business, resilience")
        return
    column = f"{key}_skill"
    current = int(player[column])
    cost = skill_cost(key, current)
    if int(player["coins"]) < cost:
        await message.answer(f"🪙 برای ارتقا به {cost} سکه نیاز داری؛ موجودی تو {player['coins']} سکه است.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {"coins": int(player["coins"]) - cost, column: current + 1})
    await message.answer(f"⬆️ {SKILLS[key]['name']} به سطح {current + 1} ارتقا پیدا کرد! ({cost} سکه خرج شد)")


@router.message(Command("daily"))
async def daily_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    today = today_key()
    if player["last_daily"] == today:
        await message.answer("🎁 جایزهٔ امروزت رو گرفتی! فردا دوباره سر بزن.")
        return
    settings = await db.settings(message.chat.id)
    coins = int(settings["daily_coins"])
    xp = int(settings["daily_xp"])
    new_xp = int(player["xp"]) + xp
    await db.update_player(message.chat.id, message.from_user.id, {
        "coins": int(player["coins"]) + coins, "xp": new_xp, "last_daily": today,
    })
    await message.answer(f"🎁 جایزهٔ روزانه! +{coins} سکه و +{xp} XP\nسطح فعلی: {level_for_xp(new_xp)}")


@router.message(Command("question", "quiz"))
async def question_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    today = today_key()
    if player["last_question"] == today:
        await message.answer("🧩 سؤال امروزت رو قبلاً جواب دادی. فردا سؤال تازه داریم!")
        return
    question = pick_question()
    question_id = await db.create_question(message.chat.id, message.from_user.id, json.dumps(question, ensure_ascii=False))
    await db.update_player(message.chat.id, message.from_user.id, {"last_question": today})
    await message.answer(
        f"🧩 <b>سؤال روز</b>\n{question['q']}",
        reply_markup=question_keyboard(question_id, tuple(question["options"])),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("q:"))
async def question_answer(callback: CallbackQuery, db: Database) -> None:
    try:
        _, raw_id, raw_answer = callback.data.split(":", 2)
        question_id, answer = int(raw_id), int(raw_answer)
    except (ValueError, AttributeError):
        await callback.answer("این سؤال معتبر نیست.", show_alert=True)
        return
    row = await db.question(question_id)
    if not row or row["user_id"] != callback.from_user.id or row["chat_id"] != callback.message.chat.id:
        await callback.answer("این سؤال برای تو نیست.", show_alert=True)
        return
    if row["answered"]:
        await callback.answer("این سؤال قبلاً پاسخ داده شده.", show_alert=True)
        return
    player = await db.player(row["chat_id"], row["user_id"])
    if not player:
        await callback.answer("اول باید عضو بازی باشی.", show_alert=True)
        return
    payload = json.loads(row["question_json"])
    if parse_time(player["lock_until"]) and parse_time(player["lock_until"]) > datetime.now(UTC):
        await callback.answer("تا پایان محرومیت نمی‌تونی از امکانات بازی استفاده کنی.", show_alert=True)
        return
    if not await db.answer_question(question_id):
        await callback.answer("این سؤال قبلاً ثبت شده.", show_alert=True)
        return
    await db.update_player(row["chat_id"], row["user_id"], {"last_question": today_key(), "last_active": utc_now()})
    if answer == int(payload["a"]):
        reward = question_reward(int(player["study_skill"]))
        await db.update_player(row["chat_id"], row["user_id"], {
            "xp": int(player["xp"]) + reward.xp,
            "coins": int(player["coins"]) + reward.coins,
        })
        result = f"✅ آفرین! جواب درست بود. +{reward.xp} XP و +{reward.coins} سکه."
    else:
        result = f"❌ جواب درست نبود. جواب صحیح: {payload['options'][int(payload['a'])]}"
    await callback.message.edit_text(f"{payload['q']}\n\n{result}")
    await callback.answer("ثبت شد!")


@router.message(Command("collect"))
async def collect_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    now = datetime.now(UTC)
    last = parse_time(player["last_passive_collect"]) or now
    hours = max(0, (now - last).total_seconds() / 3600)
    cap = int(settings["passive_cap_hours"])
    coins = passive_income(hours, int(player["business_skill"]), cap_hours=cap)
    if coins <= 0:
        await message.answer("💤 هنوز درآمد آفلاین قابل دریافت نداری. کمی بعد دوباره امتحان کن.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {
        "coins": int(player["coins"]) + coins, "last_passive_collect": now.isoformat(timespec="seconds"),
    })
    await message.answer(f"🏦 درآمد آفلاین جمع‌آوری شد: +{coins} سکه! (حداکثر {cap} ساعت ذخیره می‌شود)")


@router.message(Command("leaderboard", "top"))
async def leaderboard_command(message: Message, db: Database) -> None:
    if message.chat.type in {"group", "supergroup"} and not await get_active_player(message, db):
        return
    await register_current_group(message, db)
    rows = await db.leaderboard(message.chat.id, 10)
    if not rows:
        await message.answer("هنوز کسی عضو بازی نشده. با /join شروع کن!")
        return
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>جدول افتخار مدرسه</b>"]
    for index, row in enumerate(rows):
        mark = medals[index] if index < 3 else f"{index + 1}."
        lines.append(f"{mark} {html.escape(row['first_name'])} — {level_for_xp(int(row['xp']))} lvl | {row['xp']} XP")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("shop"))
async def shop_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    await message.answer(
        "🛍️ <b>فروشگاه مدرسه</b>\n\n"
        "☕ <code>/buy coffee</code> — قهوه: ۲۵ سکه؛ با /use coffee، پانزده XP می‌گیری.\n"
        "📓 <code>/buy notebook</code> — دفترچه: ۴۵ سکه؛ با /use notebook، سی XP می‌گیری.\n"
        "🍀 <code>/buy charm</code> — طلسم شانس: ۶۰ سکه؛ با /use charm، در حضور موفق بعدی ۲۰ سکهٔ اضافه می‌گیری.\n\n"
        f"موجودی فعلی: {player['coins']} سکه",
        parse_mode="HTML",
    )


@router.message(Command("buy"))
async def buy_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    item = (command.args or "").strip().lower()
    catalog = {"coffee": (25, "☕ قهوه"), "notebook": (45, "📓 دفترچه"), "charm": (60, "🍀 طلسم شانس")}
    if item not in catalog:
        await message.answer("وسیله رو نمی‌شناسم. /shop رو ببین.")
        return
    cost, name = catalog[item]
    if int(player["coins"]) < cost:
        await message.answer(f"برای خرید {name} به {cost} سکه نیاز داری.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {"coins": int(player["coins"]) - cost})
    await db.add_inventory(message.chat.id, message.from_user.id, item)
    await message.answer(f"✅ {name} به کیف تو اضافه شد. برای دیدن وسایل: /inventory")


@router.message(Command("inventory", "bag"))
async def inventory_command(message: Message, db: Database) -> None:
    if not await get_active_player(message, db):
        return
    items = await db.inventory(message.chat.id, message.from_user.id)
    names = {"coffee": "☕ قهوه", "notebook": "📓 دفترچه", "charm": "🍀 طلسم شانس"}
    lines = ["🎒 <b>کیف مدرسه</b>"]
    lines.extend(f"{names.get(key, key)} × {count}" for key, count in items.items() if count > 0)
    if len(lines) == 1:
        lines.append("کیفت خالیه. /shop رو ببین!")
    lines.append("برای استفاده: <code>/use coffee</code>")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("use"))
async def use_item_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    item = (command.args or "").strip().lower()
    effects = {"coffee": (15, "☕ قهوه نوشیدی: +۱۵ XP!"), "notebook": (30, "📓 یک جلسه درس خوندی: +۳۰ XP!")}
    if item not in {"coffee", "notebook", "charm"}:
        await message.answer("این وسیله قابل استفاده نیست. /inventory رو ببین.")
        return
    consumed = await db.consume_inventory(message.chat.id, message.from_user.id, item)
    if not consumed:
        await message.answer("این وسیله توی کیفت نیست. اول /shop رو ببین.")
        return
    if item == "charm":
        await db.update_player(message.chat.id, message.from_user.id, {"attendance_charms": int(player["attendance_charms"]) + 1})
        await message.answer("🍀 طلسم شانس فعال شد! در اعلام حضور موفق بعدی، ۲۰ سکهٔ اضافه می‌گیری.")
        return
    xp, response = effects[item]
    await db.update_player(message.chat.id, message.from_user.id, {"xp": int(player["xp"]) + xp})
    await message.answer(response)


@router.message(Command("challenge"))
async def challenge_command(message: Message, db: Database) -> None:
    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.answer("برای چالش، روی پیام بازیکن موردنظرت ریپلای کن و /challenge بفرست.")
        return
    challenger = await get_active_player(message, db)
    if not challenger:
        return
    settings = await db.settings(message.chat.id)
    if settings["pvp_enabled"] != "1":
        await message.answer("🎯 چالش‌ها فعلاً توسط مدیر بازی غیرفعال شده‌اند.")
        return
    target_user = message.reply_to_message.from_user
    if target_user.is_bot or target_user.id == message.from_user.id:
        await message.answer("این بازیکن نمی‌تونه حریف مناسبی باشه 😅")
        return
    target = await db.player(message.chat.id, target_user.id)
    if not target:
        await message.answer("حریفت هنوز عضو بازی نیست. اول باید /join بزنه.")
        return
    challenge_id = await db.create_challenge(message.chat.id, message.from_user.id, target_user.id)
    await message.answer(
        f"🎯 {html.escape(display_name(message.from_user))}، {html.escape(display_name(target_user))} رو به یک چالش دوستانه دعوت کرد!\n"
        "حریف باید خودش قبول کنه.",
        reply_markup=challenge_keyboard(challenge_id),
    )


@router.callback_query(F.data.startswith("challenge:"))
async def challenge_callback(callback: CallbackQuery, db: Database) -> None:
    try:
        _, action, raw_id = callback.data.split(":", 2)
        challenge_id = int(raw_id)
    except (ValueError, AttributeError):
        await callback.answer("درخواست نامعتبره.", show_alert=True)
        return
    challenge = await db.challenge(challenge_id)
    if not challenge or challenge["status"] != "pending" or challenge["chat_id"] != callback.message.chat.id:
        await callback.answer("این چالش دیگه فعال نیست.", show_alert=True)
        return
    if callback.from_user.id != challenge["target_id"]:
        await callback.answer("فقط کسی که دعوت شده می‌تونه جواب بده.", show_alert=True)
        return
    if action not in {"yes", "no"}:
        await callback.answer("گزینهٔ نامعتبر.", show_alert=True)
        return
    if action == "no":
        if not await db.finish_challenge(challenge_id, "declined"):
            await callback.answer("این چالش قبلاً پاسخ داده شده.", show_alert=True)
            return
        await callback.message.edit_text("🙅 چالش رد شد. همه با هم دوستیم!")
        await callback.answer("چالش رد شد.")
        return
    left = await db.player(challenge["chat_id"], challenge["challenger_id"])
    right = await db.player(challenge["chat_id"], challenge["target_id"])
    if not left or not right:
        await db.finish_challenge(challenge_id, "cancelled")
        await callback.answer("یکی از بازیکن‌ها دیگر عضو بازی نیست.", show_alert=True)
        return
    for participant in (left, right):
        until = parse_time(participant["lock_until"])
        if until and until > datetime.now(UTC):
            await db.finish_challenge(challenge_id, "cancelled")
            await callback.answer("یکی از بازیکن‌ها در حال حاضر محروم است.", show_alert=True)
            return
    if not await db.finish_challenge(challenge_id, "accepted"):
        await callback.answer("این چالش قبلاً پاسخ داده شده.", show_alert=True)
        return
    left_power = level_for_xp(int(left["xp"])) * 2 + int(left["luck_skill"]) + int(left["resilience_skill"])
    right_power = level_for_xp(int(right["xp"])) * 2 + int(right["luck_skill"]) + int(right["resilience_skill"])
    left_score = max(1, left_power + random.randint(0, 12))
    right_score = max(1, right_power + random.randint(0, 12))
    winner_id = challenge["challenger_id"] if left_score >= right_score else challenge["target_id"]
    winner = left if winner_id == challenge["challenger_id"] else right
    loser = right if winner_id == challenge["challenger_id"] else left
    winner_id_other = challenge["target_id"] if winner_id == challenge["challenger_id"] else challenge["challenger_id"]
    await db.update_player(challenge["chat_id"], winner_id, {"xp": int(winner["xp"]) + 30, "coins": int(winner["coins"]) + 25})
    await db.update_player(challenge["chat_id"], winner_id_other, {"xp": int(loser["xp"]) + 5})
    await callback.message.edit_text(
        f"🏁 نتیجهٔ چالش دوستانه!\n🏆 برنده: {html.escape(winner['first_name'])}\n"
        "+۳۰ XP و +۲۵ سکه برای برنده؛ +۵ XP برای بازیکن دوم."
    )
    await callback.answer("چالش تمام شد!")


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text.casefold().in_({"استاد حاضر", "حاضر"}))
async def attendance_message(message: Message, bot: Bot, db: Database, owner_id: int) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await register_current_group(message, db)
    settings = await db.settings(message.chat.id)
    if settings["game_enabled"] != "1":
        return
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.reply("برای اعلام حضور اول باید عضو بازی بشی: /join 🎓")
        return
    until = parse_time(player["lock_until"])
    if until and until > datetime.now(UTC):
        await message.reply(f"🚪 هنوز از امکانات بازی محرومی: {format_duration(until)}")
        return
    now = datetime.now(UTC)
    last = parse_time(player["last_attendance"])
    if last and (now - last).total_seconds() < ATTENDANCE_COOLDOWN_SECONDS:
        remaining = ATTENDANCE_COOLDOWN_SECONDS - int((now - last).total_seconds())
        await message.reply(f"⏳ حضور بعدی رو {max(1, remaining // 60)} دقیقهٔ دیگه اعلام کن.")
        return
    await db.update_player(message.chat.id, message.from_user.id, {"last_attendance": now.isoformat(timespec="seconds")})
    if attendance_roll():
        reward = attendance_reward(int(player["economy_skill"]))
        bonus = 0
        updates = {
            "xp": int(player["xp"]) + reward.xp,
            "coins": int(player["coins"]) + reward.coins,
            "last_active": utc_now(),
        }
        luck_level = int(player["luck_skill"])
        if luck_level and random.random() < min(0.05 * luck_level, 0.35):
            bonus += 5 + luck_level * 2
        if int(player["attendance_charms"]) > 0:
            bonus += 20
            updates["attendance_charms"] = int(player["attendance_charms"]) - 1
        if bonus:
            updates["coins"] += bonus
        await db.update_player(message.chat.id, message.from_user.id, updates)
        bonus_line = f"\n🍀 جایزهٔ اضافه: +{bonus} سکه" if bonus else ""
        await message.reply(f"✅ استاد گفت: آفرین! +{reward.xp} XP و +{reward.coins} سکه{bonus_line}")
    else:
        result = await punish_player(message, bot, db, player, settings, owner_id)
        await message.reply(f"❌ استاد گفت: امروز نه!\n{result}")
