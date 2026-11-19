from __future__ import annotations

import html
import json
import random
import re
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, ChatPermissions, Message

from ..database import Database, parse_time, utc_now
from ..game import (
    ACHIEVEMENTS,
    GROUP_EVENTS,
    ITEMS,
    SKILL_ALIASES,
    SKILLS,
    TITLES,
    attendance_reward,
    challenge_target_allowed,
    level_for_xp,
    passive_income,
    pick_question,
    punishment_lock_minutes,
    question_reward,
    skill_cost,
    xp_to_next_level,
)
from ..help import get_command_help, get_contextual_help, get_help_text, get_quick_tips
from ..keyboards import (
    challenge_keyboard,
    leaderboard_keyboard,
    question_keyboard,
    titles_keyboard,
)
from ..progression import ensure_group_event, unlock_eligible_achievements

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


def parse_mute_duration(value: str | None) -> timedelta | None:
    if not value:
        return None
    match = re.fullmatch(r"(\d+)\s*([mhd]?)", value.strip().casefold())
    if not match:
        return None
    try:
        amount = int(match.group(1))
    except ValueError:
        return None
    unit = match.group(2) or "m"
    limits = {"m": 30 * 24 * 60, "h": 30 * 24, "d": 30}
    if amount < 1 or amount > limits[unit]:
        return None
    if unit == "h":
        return timedelta(hours=amount)
    if unit == "d":
        return timedelta(days=amount)
    return timedelta(minutes=amount)


def describe_duration(duration: timedelta) -> str:
    if duration.days:
        return f"{duration.days} روز"
    hours, remainder = divmod(int(duration.total_seconds()), 3600)
    if hours:
        minutes = remainder // 60
        return f"{hours} ساعت" + (f" و {minutes} دقیقه" if minutes else "")
    return f"{int(duration.total_seconds() // 60)} دقیقه"


async def register_current_group(message: Message, db: Database) -> None:
    if message.chat.type in {"group", "supergroup"}:
        await db.register_group(message.chat.id, message.chat.title or "Telegram group")


async def notify_event_start(message: Message, db: Database, settings: dict[str, str]):
    event, started, holiday_players = await ensure_group_event(
        db, message.chat.id, settings, now=datetime.now(UTC)
    )
    if started and event:
        definition = GROUP_EVENTS[event["event_key"]]
        extra = (
            f"\nهمهٔ {holiday_players} دانش‌آموز ثبت‌شده "
            f"+{event['reward_coins']} سکه و +{event['reward_xp']} XP گرفتند."
            if event["event_key"] == "school_holiday" else
            f"\nاین رویداد {settings['event_duration_minutes']} دقیقه فعال است."
        )
        await message.answer(f"{definition['name']}\n{definition['description']}{extra}")
    return event


async def notify_achievements(
    message: Message, db: Database, settings: dict[str, str], *, user_id: int | None = None,
) -> None:
    user_id = user_id or (message.from_user.id if message.from_user else None)
    if settings["achievements_enabled"] != "1" or user_id is None:
        return
    unlocked = await unlock_eligible_achievements(
        db,
        message.chat.id,
        user_id,
        local_hour=datetime.now(LOCAL_TZ).hour,
        skill_max_level=int(settings["skill_max_level"]),
    )
    for achievement_id in unlocked:
        achievement = ACHIEVEMENTS[achievement_id]
        await message.answer(
            f"{achievement['icon']} <b>نشان تازه: {achievement['name']}</b>\n"
            f"{achievement['description']}\n"
            f"جایزه: +{achievement['xp']} XP و +{achievement['coins']} سکه",
            parse_mode="HTML",
        )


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
    await notify_event_start(message, db, settings)
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        return None
    await notify_achievements(message, db, settings)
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


async def admin_can_moderate(message: Message, bot: Bot) -> bool:
    if message.chat.type != "supergroup" or not message.from_user:
        await message.reply("این دستور فقط در سوپرگروه قابل استفاده است.")
        return False
    try:
        bot_user = await bot.get_me()
        bot_member = await bot.get_chat_member(message.chat.id, bot_user.id)
        if bot_member.status != "administrator" or not getattr(bot_member, "can_restrict_members", False):
            await message.reply("ربات باید مدیر گروه باشد و دسترسی «محدود کردن اعضا» داشته باشد.")
            return False
        actor = await bot.get_chat_member(message.chat.id, message.from_user.id)
    except TelegramAPIError as exc:
        await message.reply(f"بررسی دسترسی مدیران ناموفق بود: {html.escape(str(exc)[:140])}")
        return False

    if actor.status == "creator":
        return True
    if actor.status == "administrator" and getattr(actor, "can_restrict_members", False):
        return True
    await message.reply("فقط مدیر گروهی که دسترسی محدود کردن اعضا دارد می‌تواند از این دستور استفاده کند.")
    return False


async def moderation_target(message: Message, bot: Bot):
    replied = message.reply_to_message
    if not replied or not replied.from_user:
        await message.reply("برای این دستور باید روی پیام کاربر موردنظر ریپلای کنی.")
        return None
    user = replied.from_user
    if user.is_bot:
        await message.reply("نمی‌توان ربات‌ها را با این دستور محدود کرد.")
        return None
    try:
        target = await bot.get_chat_member(message.chat.id, user.id)
    except TelegramAPIError as exc:
        await message.reply(f"بررسی عضویت کاربر ناموفق بود: {html.escape(str(exc)[:140])}")
        return None
    if target.status in {"creator", "administrator"}:
        await message.reply("نمی‌توان مدیر یا سازندهٔ گروه را محدود کرد.")
        return None
    if target.status in {"left", "kicked"}:
        await message.reply("این کاربر دیگر عضو گروه نیست.")
        return None
    return target


@router.message(Command("mute"))
async def admin_mute_command(message: Message, command: CommandObject, bot: Bot, db: Database) -> None:
    if not await admin_can_moderate(message, bot):
        return
    duration = parse_mute_duration(command.args)
    if duration is None:
        await message.reply("مدت نامعتبر است. نمونه: ریپلای کن و `/mute 30m`، `/mute 2h` یا `/mute 1d` بفرست. سقف: ۳۰ روز.")
        return
    target = await moderation_target(message, bot)
    if not target:
        return
    until = datetime.now(UTC) + duration
    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target.user.id,
            permissions=ChatPermissions(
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
            ),
            use_independent_chat_permissions=True,
            until_date=until,
        )
    except TelegramAPIError as exc:
        await message.reply(f"اعمال سکوت ناموفق بود: {html.escape(str(exc)[:140])}")
        return
    await db.audit(
        message.chat.id,
        "admin_mute",
        actor_id=message.from_user.id,
        target_id=target.user.id,
        details=f"{int(duration.total_seconds())} seconds",
    )
    await message.reply(
        f"🔇 {html.escape(display_name(target.user))} برای {describe_duration(duration)} محدود شد."
    )


@router.message(Command("unmute"))
async def admin_unmute_command(message: Message, bot: Bot, db: Database) -> None:
    if not await admin_can_moderate(message, bot):
        return
    target = await moderation_target(message, bot)
    if not target:
        return
    if target.status != "restricted":
        await message.reply("این کاربر در حال حاضر محدود نیست.")
        return
    try:
        chat = await bot.get_chat(message.chat.id)
        permissions = chat.permissions
        if not permissions or not permissions.model_dump(exclude_none=True):
            await message.reply("دسترسی‌های پیش‌فرض گروه قابل تشخیص نیست؛ سکوت برداشته نشد.")
            return
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target.user.id,
            permissions=permissions,
            use_independent_chat_permissions=True,
        )
    except TelegramAPIError as exc:
        await message.reply(f"برداشتن سکوت ناموفق بود: {html.escape(str(exc)[:140])}")
        return
    await db.audit(
        message.chat.id,
        "admin_unmute",
        actor_id=message.from_user.id,
        target_id=target.user.id,
    )
    await message.reply(f"🔊 محدودیت {html.escape(display_name(target.user))} برداشته شد.")


async def punish_player(
    message: Message,
    bot: Bot,
    db: Database,
    player,
    settings: dict[str, str],
    owner_id: int,
    *,
    selected: str | None = None,
) -> str:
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

    if selected not in available:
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
        defense = await db.consume_game_defense(chat_id, user_id, random.random())
        if defense == "pass":
            await db.record_attendance_survival(chat_id, user_id)
            await db.audit(chat_id, "homework_pass", target_id=user_id, details="real mute fallback")
            return "🎟️ برگهٔ معافیتت جلوی محرومیت داخل بازی را گرفت."
        if defense == "escaped":
            await db.record_attendance_survival(chat_id, user_id)
            await db.audit(chat_id, "escape_skill", target_id=user_id, details="real mute fallback")
            return "🏃 با مهارت فرارت از محرومیت داخل بازی جان سالم به در بردی!"

    base = int(settings["bot_lockout_minutes"])
    minutes = punishment_lock_minutes(int(player["resilience_skill"]), base_minutes=base)
    until = datetime.now(UTC) + timedelta(minutes=minutes)
    await db.update_player(chat_id, user_id, {"lock_until": until.isoformat(timespec="seconds")})
    await db.audit(chat_id, "bot_lockout", target_id=user_id, details=f"{minutes} minutes")
    return f"🚪 {html.escape(display_name(message.from_user))} از امکانات بازی برای {minutes} دقیقه محروم شد!"


@router.message(Command("start", "help"))
async def help_command(message: Message, command: CommandObject, db: Database) -> None:
    if message.chat.type == "private":
        await message.answer(
            "سلام! من ربات <b>Sampadac</b> هستم. 🎓\n\n"
            "من رو به گروه اضافه کن و برای فعال‌سازی بازی <code>/join</code> رو بزن.\n\n"
            "برای راهنمای کامل: <code>/help</code>\n"
            "برای راهنمای یه دستور خاص: <code>/help <دستور></code> (مثال: <code>/help daily</code>)",
            parse_mode="HTML",
        )
        return

    await register_current_group(message, db)

    # Check if user asked for specific command help
    if command.args:
        specific_help = get_command_help(command.args.strip())
        if specific_help:
            await message.answer(specific_help, parse_mode="HTML")
            return
        # If command not found, show general help with a note
        await message.answer(
            f"دستور «{html.escape(command.args.strip())}» پیدا نشد.\n\n"
            f"{get_help_text()}",
            parse_mode="HTML",
        )
        return

    # Show full help
    await message.answer(get_help_text(), parse_mode="HTML")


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
            "قوانین بازی: اعلام حضور با احتمال پیش‌فرض ۵۰٪ موفق می‌شود؛ ممکن است پاداش بگیری یا برای مدتی از امکانات بازی محروم شوی."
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
    stats = await db.player_statistics(message.chat.id, message.from_user.id)
    title_id = player["equipped_title"] if settings["titles_enabled"] == "1" else None
    title = TITLES.get(title_id, {}).get("name") if title_id else None
    unlocked = await db.unlocked_achievements(message.chat.id, message.from_user.id)
    achievement_line = ""
    if settings["achievements_enabled"] == "1":
        achievement_names = [str(ACHIEVEMENTS[key]["name"]) for key in unlocked if key in ACHIEVEMENTS]
        achievement_line = f"\n🏅 نشان‌ها: {', '.join(achievement_names) if achievement_names else 'هنوز نشانی نداری'}"
    energy = await db.active_effect(message.chat.id, message.from_user.id, "energy")
    energy_line = f"\n⚡ نوشابهٔ انرژی‌زا تا {energy['expires_at'][:16]} فعال است." if energy else ""
    text = (
        f"🎓 <b>پروندهٔ دانش‌آموزی {html.escape(player['first_name'])}</b>\n\n"
        f"🎭 عنوان: <b>{html.escape(title or 'بدون عنوان')}</b>\n"
        f"⭐ Level: <b>{level}</b>\n"
        f"✨ XP: <b>{player['xp']}</b> (تا سطح بعدی: {xp_to_next_level(int(player['xp']))})\n"
        f"🪙 Coins: <b>{player['coins']}</b>\n"
        f"🔥 زنجیرهٔ روزانه: <b>{stats['daily_streak']}</b>\n"
        f"🎓 حضور: <b>{stats['attendance_attempts']}</b> بار "
        f"({stats['attendance_successes']} موفق، {stats['survived_attempts']} جان‌به‌در‌برده)\n"
        f"🏆 چالش: <b>{stats['challenge_wins']} برد / {stats['challenge_losses']} باخت</b>\n"
        f"💤 درآمد آفلاین آماده: <b>{income}</b> سکه\n\n"
        f"📚 مهارت‌ها: اقتصاد {player['economy_skill']} | هوش {player['study_skill']} | شانس {player['luck_skill']}\n"
        f"🏦 سرمایه‌گذاری {player['business_skill']} | مقاومت {player['resilience_skill']} "
        f"| فرار {player['escape_skill']} | کاریزما {player['charisma_skill']}"
        f"{achievement_line}{energy_line}"
        f"\n🗓️ عضو از: {str(player['joined_at'])[:10]}"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("skills"))
async def skills_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["skills_enabled"] != "1":
        await message.answer("🧠 ارتقای مهارت‌ها فعلاً غیرفعال است.")
        return
    lines = ["🧠 <b>مهارت‌های تو</b>", "برای ارتقا: <code>/upgrade economy</code>", ""]
    max_level = int(settings["skill_max_level"])
    for key, info in SKILLS.items():
        level = int(player[f"{key}_skill"])
        cost = (
            f"هزینهٔ بعدی: {skill_cost(key, level, price_multiplier=float(settings['skill_price_multiplier']))} سکه"
            if level < max_level else "سطح نهایی"
        )
        lines.append(f"{info['name']} — سطح {level}/{max_level}: {info['description']} ({cost})")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("achievements"))
async def achievements_command(message: Message, db: Database) -> None:
    if not await get_active_player(message, db):
        return
    settings = await db.settings(message.chat.id)
    if settings["achievements_enabled"] != "1":
        await message.answer("🏅 نشان‌ها فعلاً غیرفعال هستند.")
        return
    unlocked = set(await db.unlocked_achievements(message.chat.id, message.from_user.id))
    lines = ["🏅 <b>نشان‌های سمپادک</b>"]
    for key, achievement in ACHIEVEMENTS.items():
        mark = "✅" if key in unlocked else "🔒"
        lines.append(f"{mark} {achievement['icon']} <b>{achievement['name']}</b> — {achievement['description']}")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("title"))
async def title_command(message: Message, db: Database) -> None:
    if not await get_active_player(message, db):
        return
    settings = await db.settings(message.chat.id)
    if settings["titles_enabled"] != "1":
        await message.answer("🎭 شخصی‌سازی عنوان‌ها فعلاً غیرفعال است.")
        return
    title_ids = await db.player_titles(message.chat.id, message.from_user.id)
    names = [TITLES[key]["name"] for key in title_ids if key in TITLES]
    await message.answer(
        "🎭 <b>عنوان دلخواهت را انتخاب کن</b>\n"
        + ("عنوان‌های آزادشده: " + "، ".join(names) if names else "هنوز عنوانی آزاد نکرده‌ای؛ نشان‌ها را بگیر!")
        + "\nبا انتخاب عنوان، آن در پروفایل نمایش داده می‌شود.",
        reply_markup=titles_keyboard(title_ids),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("title:"))
async def title_callback(callback: CallbackQuery, db: Database) -> None:
    if callback.message.chat.type not in {"group", "supergroup"}:
        await callback.answer("این گزینه فقط در گروه قابل استفاده است.", show_alert=True)
        return
    settings = await db.settings(callback.message.chat.id)
    if settings["titles_enabled"] != "1":
        await callback.answer("عنوان‌ها فعلاً غیرفعال هستند.", show_alert=True)
        return
    title_id = callback.data.removeprefix("title:")
    if title_id != "none" and title_id not in TITLES:
        await callback.answer("عنوان نامعتبر است.", show_alert=True)
        return
    if not await db.equip_title(
        callback.message.chat.id,
        callback.from_user.id,
        None if title_id == "none" else title_id,
    ):
        await callback.answer("این عنوان را هنوز آزاد نکرده‌ای.", show_alert=True)
        return
    label = TITLES[title_id]["name"] if title_id != "none" else "بدون عنوان"
    await callback.answer(f"عنوان فعال شد: {label}")


@router.message(Command("upgrade"))
async def upgrade_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["skills_enabled"] != "1":
        await message.answer("🧠 ارتقای مهارت‌ها فعلاً غیرفعال است.")
        return
    key = (command.args or "").strip().lower()
    key = SKILL_ALIASES.get(key, key)
    if key not in SKILLS:
        await message.answer("مهارت نامعتبره. از /skills فهرست مهارت‌ها را ببین.")
        return
    column = f"{key}_skill"
    current = int(player[column])
    max_level = int(settings["skill_max_level"])
    if current >= max_level:
        await message.answer("این مهارت به بالاترین سطح رسیده است.")
        return
    cost = skill_cost(key, current, price_multiplier=float(settings["skill_price_multiplier"]))
    result = await db.upgrade_skill(message.chat.id, message.from_user.id, key, cost=cost, max_level=max_level)
    if not result:
        await message.answer("پروفایل بازیکن پیدا نشد.")
        return
    if result["status"] == "funds":
        await message.answer(f"🪙 برای ارتقا به {cost} سکه نیاز داری؛ موجودی تو {player['coins']} سکه است.")
        return
    if result["status"] == "max":
        await message.answer("این مهارت به بالاترین سطح رسیده است.")
        return
    await message.answer(f"⬆️ {SKILLS[key]['name']} به سطح {result['level']} ارتقا پیدا کرد! ({cost} سکه خرج شد)")
    await notify_achievements(message, db, settings)


@router.message(Command("daily"))
async def daily_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["daily_enabled"] != "1":
        await message.answer("🎁 جایزهٔ روزانه فعلاً غیرفعال است.")
        return
    today_date = datetime.now(LOCAL_TZ).date()
    claim = await db.claim_daily(
        message.chat.id,
        message.from_user.id,
        today=today_date.isoformat(),
        yesterday=(today_date - timedelta(days=1)).isoformat(),
        base_coins=int(settings["daily_coins"]),
        base_xp=int(settings["daily_xp"]),
        streaks_enabled=settings["streaks_enabled"] == "1",
    )
    if not claim:
        await message.answer("پروفایل بازیکن پیدا نشد.")
        return
    if claim.get("already_claimed"):
        await message.answer("🎁 جایزهٔ امروزت رو گرفتی! فردا دوباره سر بزن.")
        return
    milestone = " 🎉 جایزهٔ نقطه‌عطف!" if claim["streak"] in {7, 14, 30} else ""
    await message.answer(
        f"🎁 جایزهٔ روزانه! +{claim['coins']} سکه و +{claim['xp']} XP\n"
        f"🔥 زنجیرهٔ متوالی: {claim['streak']} روز{milestone}\n"
        f"سطح فعلی: {level_for_xp(claim['total_xp'])}"
    )
    await notify_achievements(message, db, settings)


@router.message(Command("question", "quiz"))
async def question_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["questions_enabled"] != "1":
        await message.answer("🧩 سؤال روز فعلاً غیرفعال است.")
        return
    today = today_key()
    if player["last_question"] == today:
        await message.answer("🧩 سؤال امروزت رو قبلاً جواب دادی. فردا سؤال تازه داریم!")
        return
    question = pick_question()
    event = await db.active_event(message.chat.id) if settings["events_enabled"] == "1" else None
    if event and event["event_key"] == "surprise_exam":
        question["event_bonus_xp"] = int(event["reward_xp"])
    question_id = await db.create_daily_question(
        message.chat.id,
        message.from_user.id,
        today=today,
        question_json=json.dumps(question, ensure_ascii=False),
    )
    if question_id is None:
        await message.answer("🧩 سؤال امروزت رو قبلاً گرفتی. فردا سؤال تازه داریم!")
        return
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
    settings = await db.settings(row["chat_id"])
    if settings["game_enabled"] != "1" or settings["questions_enabled"] != "1":
        await callback.answer("بازی یا سؤال روز در حال حاضر غیرفعال است.", show_alert=True)
        return
    payload = json.loads(row["question_json"])
    if parse_time(player["lock_until"]) and parse_time(player["lock_until"]) > datetime.now(UTC):
        await callback.answer("تا پایان محرومیت نمی‌تونی از امکانات بازی استفاده کنی.", show_alert=True)
        return
    options = payload.get("options")
    correct_index = payload.get("a")
    if not isinstance(options, list | tuple) or not isinstance(correct_index, int) or not 0 <= answer < len(options):
        await callback.answer("ساختار سؤال نامعتبر است.", show_alert=True)
        return
    correct = answer == correct_index
    reward = question_reward(int(player["study_skill"])) if correct else None
    result_data = await db.resolve_question(
        question_id,
        row["chat_id"],
        row["user_id"],
        correct=correct,
        reward_xp=reward.xp if reward else 0,
        reward_coins=reward.coins if reward else 0,
        event_bonus_xp=int(payload.get("event_bonus_xp", 0)),
    )
    if not result_data:
        await callback.answer("این سؤال قبلاً ثبت شده.", show_alert=True)
        return
    if correct:
        result = f"✅ آفرین! جواب درست بود. +{result_data['xp']} XP و +{result_data['coins']} سکه."
    else:
        result = f"❌ جواب درست نبود. جواب صحیح: {options[correct_index]}"
    await callback.message.edit_text(f"{payload['q']}\n\n{result}")
    await callback.answer("ثبت شد!")
    await notify_achievements(callback.message, db, settings, user_id=row["user_id"])


@router.message(Command("collect"))
async def collect_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    cap = int(settings["passive_cap_hours"])
    coins = await db.collect_passive_income(
        message.chat.id,
        message.from_user.id,
        now=datetime.now(UTC),
        cap_hours=cap,
    )
    if coins <= 0:
        await message.answer("💤 هنوز درآمد آفلاین قابل دریافت نداری. کمی بعد دوباره امتحان کن.")
        return
    await message.answer(f"🏦 درآمد آفلاین جمع‌آوری شد: +{coins} سکه! (حداکثر {cap} ساعت ذخیره می‌شود)")
    await notify_achievements(message, db, settings)


@router.message(Command("leaderboard", "top"))
async def leaderboard_command(message: Message, db: Database) -> None:
    if message.chat.type in {"group", "supergroup"} and not await get_active_player(message, db):
        return
    await register_current_group(message, db)
    if (await db.settings(message.chat.id))["leaderboard_enabled"] != "1":
        await message.answer("🏆 رتبه‌بندی فعلاً توسط مالک غیرفعال است.")
        return
    await send_leaderboard(message, db, "xp", 0)


async def send_leaderboard(
    message: Message, db: Database, category: str, page: int, *, edit: bool = False,
) -> None:
    labels = {
        "xp": "بیشترین XP", "level": "بالاترین سطح", "coins": "ثروتمندترین",
        "attendance": "بیشترین حضور", "streak": "بهترین زنجیره",
        "achievements": "بیشترین نشان", "pvp": "رتبهٔ چالش",
    }
    rows = await db.leaderboard(message.chat.id, limit=11, offset=page * 10, category=category)
    if not rows:
        text = "برای این رتبه‌بندی بازیکنی پیدا نشد. صفحهٔ اول را با /leaderboard ببین."
        markup = leaderboard_keyboard(category, page, has_next=False)
        if edit:
            await message.edit_text(text, reply_markup=markup)
        else:
            await message.answer(text, reply_markup=markup)
        return
    has_next = len(rows) > 10
    rows = rows[:10]
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"🏆 <b>جدول افتخار — {labels[category]}</b>"]
    settings = await db.settings(message.chat.id)
    for index, row in enumerate(rows, start=page * 10):
        mark = medals[index] if index < 3 else f"{index + 1}."
        value = {
            "xp": f"{row['xp']} XP",
            "level": f"سطح {level_for_xp(int(row['xp']))}",
            "coins": f"{row['coins']} سکه",
            "attendance": f"{row['attendance_attempts']} حضور",
            "streak": f"{row['daily_streak']} روز",
            "achievements": f"{row['achievement_count']} نشان",
            "pvp": f"{row['challenge_wins']} برد",
        }[category]
        title = TITLES.get(row["equipped_title"], {}).get("name") if settings["titles_enabled"] else None
        title_text = f" — {html.escape(title)}" if title else ""
        lines.append(f"{mark} {html.escape(row['first_name'])}{title_text} — {value}")
    markup = leaderboard_keyboard(category, page, has_next=has_next)
    if edit:
        await message.edit_text("\n".join(lines), reply_markup=markup, parse_mode="HTML")
    else:
        await message.answer("\n".join(lines), reply_markup=markup, parse_mode="HTML")


@router.callback_query(F.data.startswith("lb:"))
async def leaderboard_callback(callback: CallbackQuery, db: Database) -> None:
    try:
        _, category, raw_page = callback.data.split(":", 2)
        page = int(raw_page)
    except (ValueError, AttributeError):
        await callback.answer("صفحه‌بندی نامعتبر است.", show_alert=True)
        return
    if category == "noop":
        await callback.answer()
        return
    settings = await db.settings(callback.message.chat.id)
    if settings["game_enabled"] != "1" or settings["leaderboard_enabled"] != "1":
        await callback.answer("رتبه‌بندی فعلاً غیرفعال است.", show_alert=True)
        return
    category_feature = {"achievements": "achievements_enabled", "pvp": "pvp_enabled"}.get(category)
    if category_feature and settings[category_feature] != "1":
        await callback.answer("این بخش رتبه‌بندی فعلاً غیرفعال است.", show_alert=True)
        return
    if category not in {"xp", "level", "coins", "attendance", "streak", "achievements", "pvp"}:
        await callback.answer("رتبه‌بندی نامعتبر است.", show_alert=True)
        return
    if not 0 <= page <= 1000:
        await callback.answer("شمارهٔ صفحه نامعتبر است.", show_alert=True)
        return
    try:
        await send_leaderboard(callback.message, db, category, page, edit=True)
    except ValueError:
        await callback.answer("رتبه‌بندی نامعتبر است.", show_alert=True)
        return
    await callback.answer()


@router.message(Command("shop"))
async def shop_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1":
        await message.answer("🛍️ فروشگاه فعلاً غیرفعال است.")
        return
    lines = ["🛍️ <b>فروشگاه Sampadac</b>", ""]
    lines.extend(
        f"{item['name']} — {item['cost']} سکه: {item['description']} <code>/buy {key}</code>"
        for key, item in ITEMS.items()
    )
    lines.append(f"\nموجودی فعلی: {player['coins']} سکه")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("buy"))
async def buy_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1":
        await message.answer("🛍️ فروشگاه فعلاً غیرفعال است.")
        return
    item = (command.args or "").strip().lower()
    if item not in ITEMS:
        await message.answer("وسیله رو نمی‌شناسم. /shop رو ببین.")
        return
    definition = ITEMS[item]
    cost = int(definition["cost"])
    if not await db.purchase_item(message.chat.id, message.from_user.id, item):
        await message.answer(f"برای خرید {definition['name']} به {cost} سکه نیاز داری.")
        return
    await message.answer(f"✅ {definition['name']} خریداری شد. برای دیدن وسایل: /inventory")


@router.message(Command("inventory", "bag"))
async def inventory_command(message: Message, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1":
        await message.answer("🎒 کیف وسایل فعلاً غیرفعال است.")
        return
    items = await db.inventory(message.chat.id, message.from_user.id)
    lines = ["🎒 <b>کیف مدرسه</b>"]
    lines.extend(
        f"{ITEMS[key]['name'] if key in ITEMS else key} × {count}"
        for key, count in items.items() if count > 0
    )
    if len(lines) == 1:
        lines.append("کیفت خالیه. /shop رو ببین!")
    lines.append(
        f"🍀 طلسم آماده: {player['attendance_charms']} | 🎟️ معافیت: {player['homework_passes']} | "
        f"🖊️ سؤال طلایی: {player['golden_pen_charges']}"
    )
    energy = await db.active_effect(message.chat.id, message.from_user.id, "energy")
    if energy:
        lines.append(f"⚡ نوشابهٔ انرژی‌زا فعال تا {energy['expires_at'][:16]}")
    lines.append("برای استفاده: <code>/use coffee</code>")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("use"))
async def use_item_command(message: Message, command: CommandObject, db: Database) -> None:
    player = await get_active_player(message, db)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1":
        await message.answer("🎒 استفاده از وسایل فعلاً غیرفعال است.")
        return
    item = (command.args or "").strip().lower()
    if item not in ITEMS:
        await message.answer("این وسیله قابل استفاده نیست. /inventory رو ببین.")
        return
    if not await db.use_item(message.chat.id, message.from_user.id, item):
        await message.answer("این وسیله توی کیفت نیست. اول /shop رو ببین.")
        return
    await message.answer(f"✅ {ITEMS[item]['name']} فعال شد: {ITEMS[item]['description']}.")
    await notify_achievements(message, db, settings)


@router.message(Command("challenge"))
async def challenge_command(message: Message, bot: Bot, db: Database, owner_id: int) -> None:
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
    if target_user.is_bot or target_user.id == message.from_user.id or target_user.id == owner_id:
        await message.answer("این بازیکن نمی‌تونه حریف مناسبی باشه 😅")
        return
    try:
        challenger_member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        target_member = await bot.get_chat_member(message.chat.id, target_user.id)
    except TelegramAPIError:
        await message.answer("برای بررسی امن وضعیت مدیر حریف، ربات باید مدیر گروه باشد.")
        return
    if not challenge_target_allowed(
        challenger_id=message.from_user.id,
        target_id=target_user.id,
        owner_id=owner_id,
        target_is_bot=target_user.is_bot,
        target_status=target_member.status,
        challenger_status=challenger_member.status,
    ):
        await message.answer("مدیران و سازندهٔ گروه را نمی‌توان به چالش دعوت کرد.")
        return
    target = await db.player(message.chat.id, target_user.id)
    if not target:
        await message.answer("حریفت هنوز عضو بازی نیست. اول باید /join بزنه.")
        return
    challenge_id = await db.create_challenge(message.chat.id, message.from_user.id, target_user.id)
    if not challenge_id:
        await message.answer("⏳ برای جلوگیری از اسپم، هر ۶ ساعت فقط یک چالش می‌تونی شروع کنی؛ حریف تکراری هم تا ۲۴ ساعت در دسترس نیست.")
        return
    await message.answer(
        f"🎯 {html.escape(display_name(message.from_user))}، {html.escape(display_name(target_user))} رو به یک چالش دوستانه دعوت کرد!\n"
        "حریف باید خودش قبول کنه.",
        reply_markup=challenge_keyboard(challenge_id),
    )


@router.callback_query(F.data.startswith("challenge:"))
async def challenge_callback(callback: CallbackQuery, bot: Bot, db: Database, owner_id: int) -> None:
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
    settings = await db.settings(challenge["chat_id"])
    if settings["game_enabled"] != "1" or settings["pvp_enabled"] != "1":
        await db.finish_challenge(challenge_id, "cancelled")
        await callback.answer("چالش‌ها در حال حاضر غیرفعال هستند.", show_alert=True)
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
    try:
        left_member = await bot.get_chat_member(challenge["chat_id"], challenge["challenger_id"])
        right_member = await bot.get_chat_member(challenge["chat_id"], challenge["target_id"])
    except TelegramAPIError:
        await callback.answer("وضعیت مدیران قابل بررسی نیست؛ چالش انجام نشد.", show_alert=True)
        return
    if not challenge_target_allowed(
        challenger_id=challenge["challenger_id"],
        target_id=challenge["target_id"],
        owner_id=owner_id,
        target_is_bot=False,
        target_status=right_member.status,
        challenger_status=left_member.status,
    ) or left_member.status in {"creator", "administrator", "left", "kicked"}:
        await db.finish_challenge(challenge_id, "cancelled")
        await callback.answer("مالک، مدیران یا اعضای خارج‌شده در چالش شرکت نمی‌کنند.", show_alert=True)
        return
    for participant in (left, right):
        until = parse_time(participant["lock_until"])
        if until and until > datetime.now(UTC):
            await db.finish_challenge(challenge_id, "cancelled")
            await callback.answer("یکی از بازیکن‌ها در حال حاضر محروم است.", show_alert=True)
            return
    left_power = (
        level_for_xp(int(left["xp"])) * 2 + int(left["luck_skill"])
        + int(left["resilience_skill"]) + int(left["charisma_skill"])
    )
    right_power = (
        level_for_xp(int(right["xp"])) * 2 + int(right["luck_skill"])
        + int(right["resilience_skill"]) + int(right["charisma_skill"])
    )
    left_score = left_power + random.randint(0, 12)
    right_score = right_power + random.randint(0, 12)
    winner_id = (
        random.choice([challenge["challenger_id"], challenge["target_id"]])
        if left_score == right_score
        else challenge["challenger_id"] if left_score > right_score else challenge["target_id"]
    )
    winner = left if winner_id == challenge["challenger_id"] else right
    loser = right if winner_id == challenge["challenger_id"] else left
    winner_xp = 30 + min(int(winner["charisma_skill"]), 10) * 2
    winner_coins = 25 + min(int(winner["charisma_skill"]), 10)
    result = await db.resolve_challenge(
        challenge_id, winner_id, winner_xp=winner_xp, winner_coins=winner_coins, loser_xp=5,
    )
    if not result:
        await callback.answer("این چالش قبلاً پاسخ داده شده.", show_alert=True)
        return
    await callback.message.edit_text(
        f"🏁 نتیجهٔ چالش دوستانه!\n🏆 برنده: {html.escape(winner['first_name'])}\n"
        f"+{winner_xp} XP و +{winner_coins} سکه برای برنده؛ +۵ XP برای بازیکن دوم."
    )
    await callback.answer("چالش تمام شد!")
    await notify_achievements(
        callback.message, db, settings, user_id=int(winner["user_id"])
    )
    await notify_achievements(
        callback.message, db, settings, user_id=int(loser["user_id"])
    )


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text.casefold().in_({"استاد حاضر", "حاضر"}))
async def attendance_message(message: Message, bot: Bot, db: Database, owner_id: int) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await register_current_group(message, db)
    settings = await db.settings(message.chat.id)
    if settings["game_enabled"] != "1":
        return
    if settings["attendance_enabled"] != "1":
        await message.reply("🎓 اعلام حضور فعلاً توسط مالک غیرفعال است.")
        return
    event = await notify_event_start(message, db, settings)
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.reply("برای اعلام حضور اول باید عضو بازی بشی: /join 🎓")
        return
    until = parse_time(player["lock_until"])
    if until and until > datetime.now(UTC):
        await message.reply(f"🚪 هنوز از امکانات بازی محرومی: {format_duration(until)}")
        return
    now = datetime.now(UTC)
    base_probability = float(settings["attendance_probability"])
    bonus_xp = 0
    bonus_coins = 0
    reward_multiplier = 1
    if event:
        if event["event_key"] == "exam_day":
            reward_multiplier = 2
        elif event["event_key"] == "break_time":
            bonus_coins = int(event["reward_coins"])
        elif event["event_key"] == "inspector":
            base_probability = min(0.95, base_probability + 0.1)
            bonus_xp = int(event["reward_xp"])
    reward = attendance_reward(int(player["economy_skill"]))
    attendance_multiplier = float(settings["attendance_reward_multiplier"])
    reward_xp = round(reward.xp * reward_multiplier * attendance_multiplier)
    reward_coins = round(reward.coins * reward_multiplier * attendance_multiplier)
    bonus_coins += int(event["reward_coins"]) if event and event["event_key"] == "exam_day" else 0
    luck_level = min(int(player["luck_skill"]), 10)
    if luck_level and random.random() < min(0.05 * luck_level, 0.35):
        bonus_coins += 5 + luck_level * 2
    available = []
    if settings["bot_lockout_enabled"] == "1":
        available.append("bot")
    if settings["real_mutes_enabled"] == "1" and int(player["consent_real_mute"]):
        available.append("mute")
    selected = random.choice(available) if available else None
    outcome = await db.record_attendance(
        message.chat.id,
        message.from_user.id,
        now=now,
        roll=random.random(),
        base_probability=base_probability,
        reward_xp=reward_xp,
        reward_coins=reward_coins,
        bonus_xp=bonus_xp,
        bonus_coins=bonus_coins,
        escape_roll=random.random(),
        game_only_punishment=selected == "bot",
        local_hour=datetime.now(LOCAL_TZ).hour,
        cooldown_seconds=ATTENDANCE_COOLDOWN_SECONDS,
    )
    if not outcome:
        await message.reply("پروفایل بازیکن پیدا نشد.")
        return
    if outcome["status"] == "cooldown":
        remaining = int(outcome["remaining"])
        await message.reply(f"⏳ حضور بعدی رو {max(1, remaining // 60)} دقیقهٔ دیگه اعلام کن.")
        return
    if outcome["status"] == "success":
        await message.reply(f"✅ استاد گفت: آفرین! +{outcome['xp']} XP و +{outcome['coins']} سکه")
    elif outcome["status"] == "protected":
        await message.reply("❌ استاد گفت: امروز نه!\n🎟️ برگهٔ معافیتت جلوی محرومیت داخل بازی را گرفت.")
    elif outcome["status"] == "escaped":
        await message.reply("❌ استاد گفت: امروز نه!\n🏃 با مهارت فرارت از محرومیت داخل بازی جان سالم به در بردی!")
    else:
        result = await punish_player(message, bot, db, player, settings, owner_id, selected=selected)
        await message.reply(f"❌ استاد گفت: امروز نه!\n{result}")
    await notify_achievements(message, db, settings)
