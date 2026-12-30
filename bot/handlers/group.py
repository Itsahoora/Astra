from __future__ import annotations

import html
import json
import random
import re
import time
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
    POINTS,
    RANKS,
    SKILL_ALIASES,
    SKILLS,
    TAGS,
    TITLES,
    attendance_reward,
    attendance_roll,
    challenge_target_allowed,
    creativity_item_chance,
    focus_cooldown_seconds,
    focus_question_xp,
    level_for_xp,
    networking_xp_bonus,
    next_rank,
    passive_income,
    pick_joke,
    pick_question,
    punishment_lock_minutes,
    question_reward,
    rank_bonus,
    rank_for_level,
    skill_cost,
    tag_id_from_item,
    xp_to_next_level,
)
from ..help import get_command_help, get_contextual_help, get_help_text, get_quick_tips
from ..keyboards import (
    challenge_keyboard,
    leaderboard_keyboard,
    question_keyboard,
    shop_keyboard,
    tags_keyboard,
    titles_keyboard,
)
from ..progression import ensure_group_event, unlock_eligible_achievements

router = Router(name="group_game")
LOCAL_TZ = ZoneInfo("Asia/Tehran")
ATTENDANCE_COOLDOWN_SECONDS = 5 * 60
LEADERBOARD_CATEGORIES = {
    "xp", "level", "coins", "attendance", "streak", "achievements", "pvp", "points",
}
STALE_EDIT_MARKERS = ("message is not modified", "message can't be edited", "query is too old")
COMMAND_THROTTLE_WINDOW = 2.0
COMMAND_THROTTLE_MAX_ENTRIES = 4096
_last_command_at: dict[tuple[int, int, str], float] = {}


def is_rate_limited(chat_id: int, user_id: int, key: str, *, window: float = COMMAND_THROTTLE_WINDOW) -> bool:
    """Best-effort in-process flood protection for chatty read commands."""
    now = time.monotonic()
    bucket = (chat_id, user_id, key)
    previous = _last_command_at.get(bucket)
    if previous is not None and now - previous < window:
        return True
    if len(_last_command_at) >= COMMAND_THROTTLE_MAX_ENTRIES:
        cutoff = now - max(window, 60.0)
        for old_key, timestamp in list(_last_command_at.items()):
            if timestamp < cutoff:
                del _last_command_at[old_key]
        if len(_last_command_at) >= COMMAND_THROTTLE_MAX_ENTRIES:
            _last_command_at.clear()
    _last_command_at[bucket] = now
    return False


def is_owner_user(message: Message, owner_id: int) -> bool:
    return bool(message.from_user and message.from_user.id == owner_id)


def format_expiry(expires_at: str | None) -> str:
    until = parse_time(expires_at)
    return until.astimezone(LOCAL_TZ).strftime("%H:%M") if until else "—"


async def safe_edit_text(message: Message, text: str, **kwargs) -> bool:
    """Ignore stale-keyboard double clicks; surface every other Telegram error."""
    try:
        await message.edit_text(text, **kwargs)
        return True
    except TelegramBadRequest as exc:
        if any(marker in str(exc).casefold() for marker in STALE_EDIT_MARKERS):
            return False
        raise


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
    compact: bool = False,
) -> str | None:
    """Notify about new achievements; return a short note when compact mode is used."""
    user_id = user_id or (message.from_user.id if message.from_user else None)
    if settings["achievements_enabled"] != "1" or user_id is None:
        return None
    unlocked = await unlock_eligible_achievements(
        db,
        message.chat.id,
        user_id,
        local_hour=datetime.now(LOCAL_TZ).hour,
        skill_max_level=int(settings["skill_max_level"]),
    )
    if not unlocked:
        return None
    if compact:
        labels = [
            f"{ACHIEVEMENTS[key]['icon']} {ACHIEVEMENTS[key]['name']}" for key in sorted(unlocked)
        ]
        return f"🏅 نشان تازه: {', '.join(labels)}"
    for achievement_id in unlocked:
        achievement = ACHIEVEMENTS[achievement_id]
        await message.answer(
            f"{achievement['icon']} <b>نشان تازه: {achievement['name']}</b>\n"
            f"{achievement['description']}\n"
            f"جایزه: +{achievement['xp']} XP و +{achievement['coins']} سکه",
            parse_mode="HTML",
        )
    return None


async def get_active_player(message: Message, db: Database, owner_id: int = 0):
    if not message.from_user:
        return None
    await register_current_group(message, db)
    is_owner = message.from_user.id == owner_id
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        if is_owner and message.chat.type in {"group", "supergroup"}:
            # The owner is auto-enrolled and never blocked by game gates.
            await db.join_player(
                message.chat.id, message.from_user.id, message.from_user.username,
                display_name(message.from_user),
            )
            player = await db.player(message.chat.id, message.from_user.id)
        if not player:
            await message.answer("اول باید عضو بازی بشی: /join 🎓\n💡 بعدش «استاد حاضر» بگو و /daily رو بزن!")
            return None
    settings = await db.settings(message.chat.id)
    if settings["game_enabled"] != "1" and not is_owner:
        await message.answer("🎮 بازی فعلاً توسط مدیر غیرفعال است.")
        return None
    await notify_event_start(message, db, settings)
    player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        return None
    await notify_achievements(message, db, settings)
    until = parse_time(player["lock_until"])
    if until and until > datetime.now(UTC) and not is_owner:
        await message.answer(
            f"🚪 فعلاً از امکانات بازی محرومی. زمان باقی‌مانده: {format_duration(until)}\n"
            "💡 مهارت 🛡️ مقاومت (/upgrade resilience) مدت محرومیت رو کم می‌کنه."
        )
        return None
    if until:
        await db.update_player(message.chat.id, message.from_user.id, {"lock_until": None})
    await db.update_player(message.chat.id, message.from_user.id, {"last_active": utc_now()})
    return player


async def apply_real_mute(
    bot: Bot, chat_id: int, target_id: int, minutes: int, owner_id: int,
    owner_ids: frozenset[int] = frozenset(),
) -> tuple[bool, str]:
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
        if target_id in {bot_user.id, owner_id} or target_id in owner_ids:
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


async def admin_can_moderate(message: Message, bot: Bot, owner_id: int = 0) -> bool:
    if message.chat.type != "supergroup" or not message.from_user:
        await message.reply("این دستور فقط در سوپرگروه قابل استفاده است.")
        return False
    try:
        bot_user = await bot.get_me()
        bot_member = await bot.get_chat_member(message.chat.id, bot_user.id)
        if bot_member.status != "administrator" or not getattr(bot_member, "can_restrict_members", False):
            await message.reply("ربات باید مدیر گروه باشد و دسترسی «محدود کردن اعضا» داشته باشد.")
            return False
        if message.from_user.id == owner_id:
            return True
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
async def admin_mute_command(message: Message, command: CommandObject, bot: Bot, db: Database, owner_id: int) -> None:
    if not await admin_can_moderate(message, bot, owner_id):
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
async def admin_unmute_command(message: Message, bot: Bot, db: Database, owner_id: int) -> None:
    if not await admin_can_moderate(message, bot, owner_id):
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
    *,
    owner_id: int,
    owner_ids: frozenset[int] = frozenset(),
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
        success, detail = await apply_real_mute(bot, chat_id, user_id, minutes, owner_id, owner_ids)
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
async def help_command(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "help"
    ):
        return
    if message.chat.type == "private":
        if command.args:
            specific_help = get_command_help(command.args.strip())
            if specific_help:
                await message.answer(specific_help, parse_mode="HTML")
                return
        await message.answer(
            "سلام! من ربات <b>Astra</b> هستم. 🎓\n\n"
            "من رو به گروه اضافه کن و برای فعال‌سازی بازی <code>/join</code> رو بزن.\n\n"
            "برای راهنمای کامل: <code>/help</code>\n"
            "برای راهنمای یه دستور خاص: <code>/help &lt;دستور&gt;</code> (مثال: <code>/help daily</code>)",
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
            + mute_note + "\n\n" + get_contextual_help("new_player"),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "تو از قبل دانش‌آموز این مدرسه‌ای! خوش برگشتی 😎" + mute_note
            + "\n💡 ادامه بده: «استاد حاضر»، /daily، /question یا /profile."
        )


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
async def profile_command(message: Message, db: Database, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "profile"
    ):
        return
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    now = datetime.now(UTC)
    collected_at = parse_time(player["last_passive_collect"]) or now
    hours = max(0, (now - collected_at).total_seconds() / 3600)
    income = passive_income(hours, int(player["business_skill"]), cap_hours=int(settings["passive_cap_hours"]))
    level = level_for_xp(int(player["xp"]))
    rank = rank_for_level(level)
    stats = await db.player_statistics(message.chat.id, message.from_user.id)
    title_id = player["equipped_title"] if settings["titles_enabled"] == "1" else None
    title = TITLES.get(title_id, {}).get("name") if title_id else None
    tag_id = player["equipped_tag"]
    tag = TAGS.get(tag_id, {}).get("name") if tag_id else None
    unlocked = await db.unlocked_achievements(message.chat.id, message.from_user.id)
    achievement_line = ""
    if settings["achievements_enabled"] == "1":
        achievement_names = [str(ACHIEVEMENTS[key]["name"]) for key in unlocked if key in ACHIEVEMENTS]
        achievement_line = f"\n🏅 نشان‌ها: {', '.join(achievement_names) if achievement_names else 'هنوز نشانی نداری'}"
    effect_lines = []
    for effect_key, label in (
        ("energy", "⚡ نوشابهٔ انرژی‌زا"), ("double_xp", "✨ دوبرابر XP"),
        ("lucky_charm", "🍀 شانس‌آور"), ("headphones", "🎧 هدفون"), ("alarm", "⏰ ساعت زنگ‌دار"),
    ):
        effect = await db.active_effect(message.chat.id, message.from_user.id, effect_key)
        if effect:
            effect_lines.append(f"\n{label} تا {format_expiry(effect['expires_at'])} (به وقت ایران) فعال است.")
    text = (
        f"🎓 <b>پروندهٔ دانش‌آموزی {html.escape(player['first_name'])}</b>\n\n"
        f"🎖️ رتبه: <b>{rank['icon']} {rank['name']}</b> (/rank)\n"
        f"🎭 عنوان: <b>{html.escape(title or 'بدون عنوان')}</b>"
        + (f" | 🏷️ تگ: <b>{html.escape(str(tag))}</b>" if tag else "") + "\n"
        f"⭐ Level: <b>{level}</b>\n"
        f"✨ XP: <b>{player['xp']}</b> (تا سطح بعدی: {xp_to_next_level(int(player['xp']))})\n"
        f"🪙 Coins: <b>{player['coins']}</b> | 🎯 امتیاز: <b>{stats['points']}</b> (/points)\n"
        f"🔥 زنجیرهٔ روزانه: <b>{stats['daily_streak']}</b> (رکورد: {stats['best_streak']})\n"
        f"🎓 حضور: <b>{stats['attendance_attempts']}</b> بار "
        f"({stats['attendance_successes']} موفق، {stats['survived_attempts']} جان‌به‌در‌برده)\n"
        f"🧩 سؤال درست: <b>{stats['questions_correct']}</b> | "
        f"🏆 چالش: <b>{stats['challenge_wins']} برد / {stats['challenge_losses']} باخت</b>\n"
        f"💤 درآمد آفلاین آماده: <b>{income}</b> سکه (/collect)\n\n"
        f"📚 مهارت‌ها: اقتصاد {player['economy_skill']} | هوش {player['study_skill']} | شانس {player['luck_skill']}\n"
        f"🏦 سرمایه‌گذاری {player['business_skill']} | مقاومت {player['resilience_skill']} "
        f"| فرار {player['escape_skill']} | کاریزما {player['charisma_skill']}\n"
        f"🎨 خلاقیت {player['creativity_skill']} | تمرکز {player['focus_skill']} "
        f"| شبکه‌سازی {player['networking_skill']}"
        f"{achievement_line}{''.join(effect_lines)}"
        f"\n🗓️ عضو از: {str(player['joined_at'])[:10]}"
        "\n\n💡 قدم بعدی: /skills برای ارتقا، /shop برای خرید، /rank برای رتبهٔ بعدی"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("skills"))
async def skills_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["skills_enabled"] != "1" and not is_owner_user(message, owner_id):
        await message.answer("🧠 ارتقای مهارت‌ها فعلاً غیرفعال است.")
        return
    lines = [
        "🧠 <b>مهارت‌های تو</b>",
        "برای ارتقا: <code>/upgrade economy</code> (نام فارسی هم قبوله: <code>/upgrade اقتصاد</code>)",
        "",
    ]
    max_level = int(settings["skill_max_level"])
    for key, info in SKILLS.items():
        level = int(player[f"{key}_skill"])
        cost = (
            f"هزینهٔ بعدی: {skill_cost(key, level, price_multiplier=float(settings['skill_price_multiplier']))} سکه"
            if level < max_level else "سطح نهایی"
        )
        lines.append(f"{info['name']} — سطح {level}/{max_level}: {info['description']} ({cost})")
    lines.append(f"\n🪙 موجودی: {player['coins']} سکه — همهٔ مهارت‌ها اثر واقعی دارن!")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("achievements"))
async def achievements_command(message: Message, db: Database, owner_id: int) -> None:
    if not await get_active_player(message, db, owner_id):
        return
    settings = await db.settings(message.chat.id)
    if settings["achievements_enabled"] != "1" and not is_owner_user(message, owner_id):
        await message.answer("🏅 نشان‌ها فعلاً غیرفعال هستند.")
        return
    unlocked = set(await db.unlocked_achievements(message.chat.id, message.from_user.id))
    lines = ["🏅 <b>نشان‌های Astra</b>"]
    for key, achievement in ACHIEVEMENTS.items():
        mark = "✅" if key in unlocked else "🔒"
        lines.append(f"{mark} {achievement['icon']} <b>{achievement['name']}</b> — {achievement['description']}")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("title"))
async def title_command(message: Message, db: Database, owner_id: int) -> None:
    if not await get_active_player(message, db, owner_id):
        return
    settings = await db.settings(message.chat.id)
    if settings["titles_enabled"] != "1" and not is_owner_user(message, owner_id):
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
async def title_callback(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if callback.message.chat.type not in {"group", "supergroup"}:
        await callback.answer("این گزینه فقط در گروه قابل استفاده است.", show_alert=True)
        return
    settings = await db.settings(callback.message.chat.id)
    if settings["titles_enabled"] != "1" and callback.from_user.id != owner_id:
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
async def upgrade_command(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["skills_enabled"] != "1" and not is_owner_user(message, owner_id):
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
async def daily_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    is_owner = is_owner_user(message, owner_id)
    if settings["daily_enabled"] != "1" and not is_owner:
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
        bypass_cooldowns=is_owner,
    )
    if not claim:
        await message.answer("پروفایل بازیکن پیدا نشد.")
        return
    if claim.get("already_claimed"):
        await message.answer("🎁 جایزهٔ امروزت رو گرفتی! فردا دوباره سر بزن.\n💡 حالا /question رو امتحان کن یا «استاد حاضر» بگو.")
        return
    milestone = " 🎉 جایزهٔ نقطه‌عطف!" if claim["streak"] in {7, 14, 30} else ""
    await message.answer(
        f"🎁 جایزهٔ روزانه! +{claim['coins']} سکه، +{claim['xp']} XP و +{claim['points']} امتیاز\n"
        f"🔥 زنجیرهٔ متوالی: {claim['streak']} روز{milestone}\n"
        f"سطح فعلی: {level_for_xp(claim['total_xp'])}\n"
        "💡 قدم بعدی: «استاد حاضر» بگو یا /question رو جواب بده."
    )
    await notify_achievements(message, db, settings)


@router.message(Command("question", "quiz"))
async def question_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    is_owner = is_owner_user(message, owner_id)
    if settings["questions_enabled"] != "1" and not is_owner:
        await message.answer("🧩 سؤال روز فعلاً غیرفعال است.")
        return
    today = today_key()
    if player["last_question"] == today and not is_owner:
        await message.answer("🧩 سؤال امروزت رو قبلاً جواب دادی. فردا سؤال تازه داریم!")
        return
    question = pick_question()
    event = await db.active_event(message.chat.id) if settings["events_enabled"] == "1" else None
    if event and event["event_key"] == "surprise_exam":
        question["event_bonus_xp"] = int(event["reward_xp"])
    elif event and event["event_key"] == "science_fair":
        question["event_multiplier"] = 2
    question_id = await db.create_daily_question(
        message.chat.id,
        message.from_user.id,
        today=today,
        question_json=json.dumps(question, ensure_ascii=False),
        bypass_cooldowns=is_owner,
    )
    if question_id is None:
        await message.answer("🧩 سؤال امروزت رو قبلاً گرفتی. فردا سؤال تازه داریم!")
        return
    event_note = ""
    if event and event["event_key"] == "surprise_exam":
        event_note = "\n📝 امتحان یهویی: جواب درست XP اضافه هم داره!"
    elif event and event["event_key"] == "science_fair":
        event_note = "\n🔬 جشنوارهٔ علمی: XP سؤال دوبرابره!"
    await message.answer(
        f"🧩 <b>سؤال روز</b>\n{html.escape(str(question['q']))}{event_note}",
        reply_markup=question_keyboard(question_id, tuple(question["options"])),
        parse_mode="HTML",
    )

@router.callback_query(F.data.startswith("q:"))
async def question_answer(callback: CallbackQuery, db: Database, owner_id: int) -> None:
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
    is_owner = callback.from_user.id == owner_id
    if (settings["game_enabled"] != "1" or settings["questions_enabled"] != "1") and not is_owner:
        await callback.answer("بازی یا سؤال روز در حال حاضر غیرفعال است.", show_alert=True)
        return
    try:
        payload = json.loads(row["question_json"])
        event_multiplier = int(payload.get("event_multiplier", 1))
        event_bonus_xp = int(payload.get("event_bonus_xp", 0))
    except (ValueError, TypeError, AttributeError):
        await callback.answer("ساختار سؤال نامعتبر است.", show_alert=True)
        return
    lock_until = parse_time(player["lock_until"])
    if lock_until and lock_until > datetime.now(UTC) and not is_owner:
        await callback.answer("تا پایان محرومیت نمی‌تونی از امکانات بازی استفاده کنی.", show_alert=True)
        return
    if not isinstance(payload, dict):
        await callback.answer("ساختار سؤال نامعتبر است.", show_alert=True)
        return
    options = payload.get("options")
    correct_index = payload.get("a")
    if (
        not isinstance(options, list | tuple)
        or not isinstance(correct_index, int)
        or not 0 <= answer < len(options)
        or not 0 <= correct_index < len(options)
        or not 1 <= event_multiplier <= 2
        or not 0 <= event_bonus_xp <= 1000
    ):
        await callback.answer("ساختار سؤال نامعتبر است.", show_alert=True)
        return
    correct = answer == correct_index
    reward = question_reward(int(player["study_skill"])) if correct else None
    reward_xp = reward.xp if reward else 0
    reward_coins = reward.coins if reward else 0
    if correct:
        reward_xp += focus_question_xp(int(player["focus_skill"]))
        reward_xp *= event_multiplier
        boosted = rank_bonus(reward_xp, reward_coins, level=level_for_xp(int(player["xp"])))
        reward_xp, reward_coins = boosted.xp, boosted.coins
    result_data = await db.resolve_question(
        question_id,
        row["chat_id"],
        row["user_id"],
        correct=correct,
        reward_xp=reward_xp,
        reward_coins=reward_coins,
        event_bonus_xp=event_bonus_xp,
    )
    if not result_data:
        await callback.answer("این سؤال قبلاً ثبت شده.", show_alert=True)
        return
    if correct:
        result = (
            f"✅ آفرین! جواب درست بود. +{result_data['xp']} XP، +{result_data['coins']} سکه "
            f"و +{POINTS['question']} امتیاز."
        )
    else:
        result = f"❌ جواب درست نبود. جواب صحیح: {html.escape(str(options[correct_index]))}"
    explanation = payload.get("explanation")
    why = f"\n💡 {html.escape(str(explanation))}" if explanation else ""
    hint = "\n📚 با /upgrade study جواب‌های درست XP بیشتری می‌گیرن." if not correct else ""
    await safe_edit_text(
        callback.message,
        f"{html.escape(str(payload.get('q', '')))}\n\n{result}{why}{hint}",
        parse_mode=None,
    )
    note = await notify_achievements(callback.message, db, settings, user_id=row["user_id"], compact=True)
    await callback.answer(("ثبت شد!" + (f" {note}" if note else ""))[:200])


@router.message(Command("collect"))
async def collect_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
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
        await message.answer("💤 هنوز درآمد آفلاین قابل دریافت نداری. کمی بعد دوباره امتحان کن.\n💡 /upgrade business درآمد آفلاین رو زیاد می‌کنه.")
        return
    await message.answer(f"🏦 درآمد آفلاین جمع‌آوری شد: +{coins} سکه! (حداکثر {cap} ساعت ذخیره می‌شود)\n💡 خرجش کن: /shop")
    await notify_achievements(message, db, settings)


@router.message(Command("leaderboard", "top"))
async def leaderboard_command(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("🏆 جدول افتخار فقط داخل گروه در دسترس است.")
        return
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "leaderboard"
    ):
        return
    if not await get_active_player(message, db, owner_id):
        return
    await register_current_group(message, db)
    if (await db.settings(message.chat.id))["leaderboard_enabled"] != "1":
        await message.answer("🏆 رتبه‌بندی فعلاً توسط مالک غیرفعال است.")
        return
    category = (command.args or "").strip().lower() or "xp"
    if category not in LEADERBOARD_CATEGORIES:
        await message.answer(
            f"دستهٔ رتبه\u200cبندی نامعتبر است: {html.escape(category)}\n"
            f"دسته\u200cها: {', '.join(sorted(LEADERBOARD_CATEGORIES))}"
        )
        return
    await send_leaderboard(message, db, category, 0)


async def send_leaderboard(
    message: Message, db: Database, category: str, page: int, *, edit: bool = False,
) -> None:
    labels = {
        "xp": "بیشترین XP", "level": "بالاترین سطح", "coins": "ثروتمندترین",
        "attendance": "بیشترین حضور موفق", "streak": "بهترین زنجیره",
        "achievements": "بیشترین نشان", "pvp": "رتبهٔ چالش", "points": "بیشترین امتیاز",
    }
    rows = await db.leaderboard(message.chat.id, limit=11, offset=page * 10, category=category)
    if not rows:
        text = "برای این رتبه‌بندی بازیکنی پیدا نشد. صفحهٔ اول را با /leaderboard ببین."
        markup = leaderboard_keyboard(category, page, has_next=False)
        if edit:
            await safe_edit_text(message, text, reply_markup=markup)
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
            "attendance": f"{row['attendance_successes']} حضور موفق",
            "streak": f"{row['daily_streak']} روز",
            "achievements": f"{row['achievement_count']} نشان",
            "pvp": f"{row['challenge_wins']} برد",
            "points": f"{row['points']} امتیاز",
        }[category]
        title = TITLES.get(row["equipped_title"], {}).get("name") if settings["titles_enabled"] == "1" else None
        title_text = f" — {html.escape(title)}" if title else ""
        tag = TAGS.get(row["equipped_tag"], {}).get("name")
        tag_text = f" {html.escape(str(tag))}" if tag else ""
        lines.append(f"{mark} {html.escape(row['first_name'])}{tag_text}{title_text} — {value}")
    markup = leaderboard_keyboard(category, page, has_next=has_next)
    if edit:
        await safe_edit_text(message, "\n".join(lines), reply_markup=markup, parse_mode="HTML")
    else:
        await message.answer("\n".join(lines), reply_markup=markup, parse_mode="HTML")


@router.callback_query(F.data.startswith("lb:"))
async def leaderboard_callback(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    try:
        _, category, raw_page = callback.data.split(":", 2)
        page = int(raw_page)
    except (ValueError, AttributeError):
        await callback.answer("صفحه‌بندی نامعتبر است.", show_alert=True)
        return
    if callback.from_user.id != owner_id and is_rate_limited(
        callback.message.chat.id, callback.from_user.id, "lb", window=1.0
    ):
        await callback.answer()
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
    if category not in LEADERBOARD_CATEGORIES:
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
async def shop_command(message: Message, db: Database, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "shop"
    ):
        return
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1" and not is_owner_user(message, owner_id):
        await message.answer("🛍️ فروشگاه فعلاً غیرفعال است.")
        return
    lines = ["🛍️ <b>فروشگاه Astra</b>", "روی دکمهٔ هر کالا بزن تا بخری، یا <code>/buy نام‌کالا</code> بفرست.", ""]
    lines.extend(
        f"{item['name']} — {item['cost']} سکه: {item['description']}"
        for item in ITEMS.values()
    )
    lines.append(f"\n🪙 موجودی فعلی: {player['coins']} سکه")
    lines.append("💡 بعد از خرید: /inventory و بعد /use برای فعال‌سازی. تگ‌ها با /tag انتخاب می‌شن.")
    await message.answer("\n".join(lines), reply_markup=shop_keyboard(), parse_mode="HTML")


@router.message(Command("buy"))
async def buy_command(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1" and not is_owner_user(message, owner_id):
        await message.answer("🛍️ فروشگاه فعلاً غیرفعال است.")
        return
    item = (command.args or "").strip().lower()
    if item not in ITEMS:
        await message.answer("وسیله رو نمی‌شناسم. /shop رو ببین.\nمثال: <code>/buy coffee</code>", parse_mode="HTML")
        return
    definition = ITEMS[item]
    cost = int(definition["cost"])
    tag_id = tag_id_from_item(item)
    if tag_id and tag_id in await db.player_tags(message.chat.id, message.from_user.id):
        await message.answer(f"🏷️ تگ {definition['name']} رو قبلاً خریدی! با /tag انتخابش کن.")
        return
    if not await db.purchase_item(message.chat.id, message.from_user.id, item):
        await message.answer(
            f"🪙 برای خرید {definition['name']} به {cost} سکه نیاز داری؛ موجودی تو {player['coins']} سکه است.\n"
            "💡 سکه جمع کن: /daily، /collect، «استاد حاضر» یا /question."
        )
        return
    hint = "با /tag انتخابش کن." if tag_id else "برای استفاده: <code>/use " + item + "</code>"
    await message.answer(f"✅ {definition['name']} خریداری شد! {hint}", parse_mode="HTML")
    await notify_achievements(message, db, settings)

@router.callback_query(F.data.startswith("buy:"))
async def buy_callback(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if callback.message.chat.type not in {"group", "supergroup"}:
        await callback.answer("فروشگاه فقط در گروه کار می‌کنه.", show_alert=True)
        return
    item = callback.data.removeprefix("buy:")
    if item not in ITEMS:
        await callback.answer("این کالا معتبر نیست.", show_alert=True)
        return
    player = await db.player(callback.message.chat.id, callback.from_user.id)
    if not player:
        await callback.answer("اول /join بزن!", show_alert=True)
        return
    settings = await db.settings(callback.message.chat.id)
    if settings["inventory_enabled"] != "1" and callback.from_user.id != owner_id:
        await callback.answer("فروشگاه فعلاً غیرفعاله.", show_alert=True)
        return
    definition = ITEMS[item]
    tag_id = tag_id_from_item(item)
    if tag_id and tag_id in await db.player_tags(callback.message.chat.id, callback.from_user.id):
        await callback.answer("این تگ رو قبلاً خریدی! با /tag انتخابش کن.", show_alert=True)
        return
    if not await db.purchase_item(callback.message.chat.id, callback.from_user.id, item):
        await callback.answer(
            f"سکه کافی نداری! قیمت: {definition['cost']} — موجودی: {player['coins']}", show_alert=True,
        )
        return
    hint = "با /tag انتخابش کن." if tag_id else f"برای استفاده /use {item} رو بزن."
    note = await notify_achievements(callback.message, db, settings, user_id=callback.from_user.id, compact=True)
    await callback.answer((f"✅ {definition['name']} خریداری شد! {hint}" + (f" {note}" if note else ""))[:200], show_alert=True)


@router.message(Command("inventory", "bag"))
async def inventory_command(message: Message, db: Database, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "inventory"
    ):
        return
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1" and not is_owner_user(message, owner_id):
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
    for effect_key, label in (
        ("energy", "⚡ نوشابهٔ انرژی‌زا"), ("double_xp", "✨ دوبرابر XP"),
        ("lucky_charm", "🍀 شانس‌آور"), ("headphones", "🎧 هدفون"), ("alarm", "⏰ ساعت زنگ‌دار"),
    ):
        effect = await db.active_effect(message.chat.id, message.from_user.id, effect_key)
        if effect:
            lines.append(f"{label} فعال تا {format_expiry(effect['expires_at'])} (به وقت ایران)")
    owned_tags = await db.player_tags(message.chat.id, message.from_user.id)
    if owned_tags:
        lines.append("🏷️ تگ‌ها: " + "، ".join(TAGS[t]["name"] for t in owned_tags if t in TAGS) + " (/tag)")
    lines.append("برای استفاده: <code>/use coffee</code> — خرید تازه: /shop")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("use"))
async def use_item_command(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    settings = await db.settings(message.chat.id)
    if settings["inventory_enabled"] != "1" and not is_owner_user(message, owner_id):
        await message.answer("🎒 استفاده از وسایل فعلاً غیرفعال است.")
        return
    item = (command.args or "").strip().lower()
    if item not in ITEMS:
        await message.answer("این وسیله قابل استفاده نیست. /inventory رو ببین.\nمثال: <code>/use coffee</code>", parse_mode="HTML")
        return
    result = await db.use_item(message.chat.id, message.from_user.id, item)
    if not result:
        await message.answer("این وسیله توی کیفت نیست. اول از /shop بخرش.")
        return
    details = [f"✅ {ITEMS[item]['name']} استفاده شد!"]
    if result["xp"]:
        details.append(f"+{result['xp']} XP")
    if result["coins"]:
        details.append(f"+{result['coins']} سکه")
    detail = str(result.get("detail") or "")
    if detail.startswith("prize="):
        details.append(f"🎰 بردی {detail.removeprefix('prize=')} سکه!")
    elif detail.startswith("until="):
        until = parse_time(detail.removeprefix("until="))
        if until:
            details.append(f"⏳ فعال تا {until.astimezone(LOCAL_TZ).strftime('%H:%M')} (به وقت ایران)")
    elif detail.startswith("tag="):
        tag_id = detail.removeprefix("tag=")
        details.append(f"🏷️ تگ «{TAGS.get(tag_id, {}).get('name', tag_id)}» آزاد شد! با /tag انتخابش کن.")
    await message.answer(" ".join(details))
    await notify_achievements(message, db, settings)


@router.message(Command("challenge"))
async def challenge_command(
    message: Message, bot: Bot, db: Database, owner_id: int,
    owner_ids: frozenset[int] = frozenset(),
) -> None:
    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.answer("برای چالش، روی پیام بازیکن موردنظرت ریپلای کن و /challenge بفرست.")
        return
    challenger = await get_active_player(message, db, owner_id)
    if not challenger:
        return
    settings = await db.settings(message.chat.id)
    if settings["pvp_enabled"] != "1":
        await message.answer("🎯 چالش‌ها فعلاً توسط مدیر بازی غیرفعال شده‌اند.")
        return
    target_user = message.reply_to_message.from_user
    if target_user.is_bot or target_user.id == message.from_user.id:
        await message.answer("این بازیکن نمی‌تونه حریف مناسبی باشه 😅\n💡 روی پیام یک بازیکن دیگه ریپلای کن و /challenge بزن.")
        return
    try:
        challenger_member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        target_member = await bot.get_chat_member(message.chat.id, target_user.id)
    except TelegramAPIError:
        await message.answer("برای بررسی امن وضعیت مدیر حریف، ربات باید مدیر گروه باشد.")
        return
    owner_involved = bool(owner_ids & {message.from_user.id, target_user.id}) or owner_id in {
        message.from_user.id, target_user.id,
    }
    if owner_involved:
        # The owner may challenge anyone (and be challenged); only absent members are excluded.
        if target_member.status in {"left", "kicked"} or challenger_member.status in {"left", "kicked"}:
            await message.answer("عضو خارج‌شدهٔ گروه نمی‌تونه چالش کنه.")
            return
    elif not challenge_target_allowed(
        challenger_id=message.from_user.id,
        target_id=target_user.id,
        owner_id=owner_id,
        target_is_bot=target_user.is_bot,
        target_status=target_member.status,
        challenger_status=challenger_member.status,
        owner_ids=owner_ids,
    ):
        await message.answer("مدیران و سازندهٔ گروه را نمی‌توان به چالش دعوت کرد.")
        return
    target = await db.player(message.chat.id, target_user.id)
    if not target:
        await message.answer("حریفت هنوز عضو بازی نیست. اول باید /join بزنه.")
        return
    is_owner = message.from_user.id == owner_id
    challenge_id = await db.create_challenge(
        message.chat.id, message.from_user.id, target_user.id, bypass_cooldowns=is_owner,
    )
    if not challenge_id:
        await message.answer("⏳ برای جلوگیری از اسپم، هر ۶ ساعت فقط یک چالش می‌تونی شروع کنی؛ حریف تکراری هم تا ۲۴ ساعت در دسترس نیست.")
        return
    await message.answer(
        f"🎯 {html.escape(display_name(message.from_user))}، {html.escape(display_name(target_user))} رو به یک چالش دوستانه دعوت کرد!\n"
        "حریف باید خودش قبول کنه.",
        reply_markup=challenge_keyboard(challenge_id),
    )


@router.callback_query(F.data.startswith("challenge:"))
async def challenge_callback(
    callback: CallbackQuery, bot: Bot, db: Database, owner_id: int,
    owner_ids: frozenset[int] = frozenset(),
) -> None:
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
    owner_involved = bool(owner_ids & {challenge["challenger_id"], challenge["target_id"]}) or owner_id in {
        challenge["challenger_id"], challenge["target_id"],
    }
    if (settings["game_enabled"] != "1" or settings["pvp_enabled"] != "1") and not owner_involved:
        await db.finish_challenge(challenge_id, "cancelled")
        await callback.answer("چالش‌ها در حال حاضر غیرفعال هستند.", show_alert=True)
        return
    if action == "no":
        if not await db.finish_challenge(challenge_id, "declined"):
            await callback.answer("این چالش قبلاً پاسخ داده شده.", show_alert=True)
            return
        await safe_edit_text(callback.message, "🙅 چالش رد شد. همه با هم دوستیم!")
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
    if owner_involved:
        if left_member.status in {"left", "kicked"} or right_member.status in {"left", "kicked"}:
            await db.finish_challenge(challenge_id, "cancelled")
            await callback.answer("عضو خارج‌شدهٔ گروه در چالش شرکت نمی‌کند.", show_alert=True)
            return
    elif not challenge_target_allowed(
        challenger_id=challenge["challenger_id"],
        target_id=challenge["target_id"],
        owner_id=owner_id,
        target_is_bot=False,
        target_status=right_member.status,
        challenger_status=left_member.status,
        owner_ids=owner_ids,
    ) or left_member.status in {"creator", "administrator", "left", "kicked"}:
        await db.finish_challenge(challenge_id, "cancelled")
        await callback.answer("مالک، مدیران یا اعضای خارج‌شده در چالش شرکت نمی‌کنند.", show_alert=True)
        return
    for participant in (left, right):
        until = parse_time(participant["lock_until"])
        if until and until > datetime.now(UTC) and int(participant["user_id"]) != owner_id:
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
    winner_xp = 30 + min(int(winner["charisma_skill"]), 10) * 2 + networking_xp_bonus(int(winner["networking_skill"]))
    winner_coins = 25 + min(int(winner["charisma_skill"]), 10)
    boosted = rank_bonus(winner_xp, winner_coins, level=level_for_xp(int(winner["xp"])))
    winner_xp, winner_coins = boosted.xp, boosted.coins
    loser_xp = 5 + networking_xp_bonus(int(loser["networking_skill"]))
    result = await db.resolve_challenge(
        challenge_id, winner_id, winner_xp=winner_xp, winner_coins=winner_coins, loser_xp=loser_xp,
    )
    if not result:
        await callback.answer("این چالش قبلاً پاسخ داده شده.", show_alert=True)
        return
    winner_note = await notify_achievements(
        callback.message, db, settings, user_id=int(winner["user_id"]), compact=True,
    )
    loser_note = await notify_achievements(
        callback.message, db, settings, user_id=int(loser["user_id"]), compact=True,
    )
    notes = " ".join(note for note in (winner_note, loser_note) if note)
    await safe_edit_text(
        callback.message,
        f"🏁 نتیجهٔ چالش دوستانه!\n🏆 برنده: {html.escape(winner['first_name'])}\n"
        f"+{winner_xp} XP، +{winner_coins} سکه و +{POINTS['challenge_win']} امتیاز برای برنده؛ "
        f"+{loser_xp} XP و +{POINTS['challenge_loss']} امتیاز برای بازیکن دوم.\n"
        "💡 /upgrade networking XP چالش‌ها رو بیشتر می‌کنه."
    )
    await callback.answer(("چالش تمام شد!" + (f" {notes}" if notes else ""))[:200])


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text.casefold().in_({"استاد حاضر", "حاضر"}))
async def attendance_message(
    message: Message, bot: Bot, db: Database, owner_id: int,
    owner_ids: frozenset[int] = frozenset(),
) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await register_current_group(message, db)
    settings = await db.settings(message.chat.id)
    is_owner = message.from_user.id == owner_id
    if settings["game_enabled"] != "1" and not is_owner:
        return
    if settings["attendance_enabled"] != "1" and not is_owner:
        await message.reply("🎓 اعلام حضور فعلاً توسط مالک غیرفعال است.")
        return
    event = await notify_event_start(message, db, settings)
    player = await db.player(message.chat.id, message.from_user.id)
    if not player and is_owner:
        await db.join_player(
            message.chat.id, message.from_user.id, message.from_user.username,
            display_name(message.from_user),
        )
        player = await db.player(message.chat.id, message.from_user.id)
    if not player:
        await message.reply("برای اعلام حضور اول باید عضو بازی بشی: /join 🎓\n💡 بعدش /daily رو هم بزن!")
        return
    until = parse_time(player["lock_until"])
    if until and until > datetime.now(UTC) and not is_owner:
        await message.reply(f"🚪 هنوز از امکانات بازی محرومی: {format_duration(until)}")
        return
    now = datetime.now(UTC)
    base_probability = float(settings["attendance_probability"])
    bonus_xp = 0
    bonus_coins = 0
    reward_multiplier = 1
    economy_level = int(player["economy_skill"])
    if event:
        event_key = event["event_key"]
        if event_key == "exam_day":
            reward_multiplier = 2
        elif event_key == "break_time":
            bonus_coins = int(event["reward_coins"])
        elif event_key == "inspector":
            base_probability = min(0.95, base_probability + 0.1)
            bonus_xp = int(event["reward_xp"])
        elif event_key == "career_day":
            economy_level = min(10, economy_level * 2)
        elif event_key == "sports_day":
            bonus_xp = int(event["reward_xp"])
            bonus_coins = int(event["reward_coins"])
        elif event_key == "field_trip":
            bonus_coins = int(event["reward_coins"])
    reward = attendance_reward(economy_level)
    roll = 0.0 if is_owner else attendance_roll()
    attendance_multiplier = float(settings["attendance_reward_multiplier"])
    reward_xp = round(reward.xp * reward_multiplier * attendance_multiplier)
    reward_coins = round(reward.coins * reward_multiplier * attendance_multiplier)
    boosted = rank_bonus(reward_xp, reward_coins, level=level_for_xp(int(player["xp"])))
    reward_xp, reward_coins = boosted.xp, boosted.coins
    bonus_coins += int(event["reward_coins"]) if event and event["event_key"] == "exam_day" else 0
    luck_level = min(int(player["luck_skill"]), 10)
    if luck_level and random.random() < min(0.05 * luck_level, 0.35):
        bonus_coins += 5 + luck_level * 2
    available = []
    if settings["bot_lockout_enabled"] == "1" and not is_owner:
        available.append("bot")
    if settings["real_mutes_enabled"] == "1" and int(player["consent_real_mute"]) and not is_owner:
        available.append("mute")
    selected = random.choice(available) if available else None
    outcome = await db.record_attendance(
        message.chat.id,
        message.from_user.id,
        now=now,
        roll=roll,
        base_probability=base_probability,
        reward_xp=reward_xp,
        reward_coins=reward_coins,
        bonus_xp=bonus_xp,
        bonus_coins=bonus_coins,
        escape_roll=random.random(),
        game_only_punishment=selected == "bot",
        local_hour=datetime.now(LOCAL_TZ).hour,
        cooldown_seconds=focus_cooldown_seconds(
            int(player["focus_skill"]), base_seconds=ATTENDANCE_COOLDOWN_SECONDS,
        ),
        event_active=event is not None,
        bypass_cooldowns=is_owner,
    )
    if not outcome:
        await message.reply("پروفایل بازیکن پیدا نشد.")
        return
    if outcome["status"] == "cooldown":
        remaining = int(outcome["remaining"])
        await message.reply(
            f"⏳ حضور بعدی رو {max(1, remaining // 60)} دقیقهٔ دیگه اعلام کن.\n"
            "💡 تا اون موقع /question یا /daily رو بزن؛ /upgrade focus فاصلهٔ حضورها رو کم می‌کنه."
        )
        return
    if outcome["status"] == "success":
        extra = ""
        creativity_chance = creativity_item_chance(int(player["creativity_skill"]))
        if event and creativity_chance and random.random() < creativity_chance:
            drop_key = random.choice(["snack", "coffee", "notebook"])
            await db.add_inventory(message.chat.id, message.from_user.id, drop_key, 1)
            extra = f"\n🎨 خلاقیتت جواب داد! {ITEMS[drop_key]['name']} رایگان گرفتی (/use {drop_key})."
        if event and event["event_key"] == "art_festival" and random.random() < 0.25:
            await db.add_inventory(message.chat.id, message.from_user.id, "snack", 1)
            extra += "\n🎨 جشنوارهٔ هنر: یک خوراکی رایگان گرفتی!"
        await message.reply(
            f"✅ استاد گفت: آفرین! +{outcome['xp']} XP، +{outcome['coins']} سکه "
            f"و +{outcome['points']} امتیاز{extra}"
        )
    elif outcome["status"] == "protected":
        await message.reply("❌ استاد گفت: امروز نه!\n🎟️ برگهٔ معافیتت جلوی محرومیت داخل بازی را گرفت.")
    elif outcome["status"] == "escaped":
        await message.reply("❌ استاد گفت: امروز نه!\n🏃 با مهارت فرارت از محرومیت داخل بازی جان سالم به در بردی!")
    else:
        result = await punish_player(
            message, bot, db, player, settings, owner_id=owner_id, owner_ids=owner_ids, selected=selected,
        )
        await message.reply(f"❌ استاد گفت: امروز نه!\n{result}")
    await notify_achievements(message, db, settings)

@router.message(Command("joke", "jok"))
async def joke_command(message: Message, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "joke"
    ):
        return
    await message.answer(f"😂 {pick_joke()}\n\n💡 بازم جوک می‌خوای؟ دوباره /joke بزن!")

@router.message(Command("tips", "hint", "hints"))
async def tips_command(message: Message, owner_id: int) -> None:
    if message.from_user and message.from_user.id != owner_id and is_rate_limited(
        message.chat.id, message.from_user.id, "tips"
    ):
        return
    await message.answer(get_quick_tips(), parse_mode="HTML")

@router.message(Command("rank"))
async def rank_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    level = level_for_xp(int(player["xp"]))
    rank = rank_for_level(level)
    upcoming = next_rank(level)
    lines = [
        f"{rank['icon']} درجهٔ فعلی تو: <b>{rank['name']}</b> (سطح {level})",
        f"🎁 مزایای درجه: +{round(rank['xp_bonus'] * 100)}٪ XP و +{round(rank['coin_bonus'] * 100)}٪ سکه "
        + "روی پاداش حضور و جواب درست سؤال",
    ]
    if upcoming:
        lines.append(
            f"⏭️ درجهٔ بعدی: {upcoming['icon']} <b>{upcoming['name']}</b> در سطح {upcoming['min_level']} "
            f"({upcoming['min_level'] - level} سطح دیگه)"
        )
    else:
        lines.append("👑 تو بالاترین درجهٔ مدرسه رو داری!")
    lines.append("\n🪜 نردبان درجات:")
    lines.extend(
        f"{'▶️' if tier['min_level'] == rank['min_level'] else '▫️'} سطح {tier['min_level']}+ — "
        f"{tier['icon']} {tier['name']}"
        for tier in RANKS
    )
    lines.append("\n💡 با «استاد حاضر»، /question و /daily سریع‌تر سطح بگیر.")
    await message.answer("\n".join(lines), parse_mode="HTML")

@router.message(Command("tag", "tags"))
async def tag_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    owned = await db.player_tags(message.chat.id, message.from_user.id)
    equipped = player["equipped_tag"] or ""
    lines = ["🏷️ <b>تگ‌های نمایشی</b> — کنار اسمت در لیدربورد نشون داده می‌شن."]
    if equipped and equipped in TAGS:
        lines.append(f"تگ فعال: <b>{TAGS[equipped]['name']}</b>")
    if owned:
        lines.append("\nتگ‌های تو:")
        for tag_id in owned:
            tag = TAGS.get(tag_id)
            if tag:
                marker = " ✅" if tag_id == equipped else ""
                lines.append(f"{tag['name']}{marker}")
        lines.append("\n💡 با دکمه‌های زیر تگ فعال رو عوض کن.")
    else:
        lines.append("\nهنوز تگی نداری! از /shop یک تگ بخر (مثلاً 😎 خفن با ۱۵۰ سکه).")
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=tags_keyboard(owned) if owned else None,
    )

@router.callback_query(F.data.startswith("tag:"))
async def tag_callback(callback: CallbackQuery, db: Database) -> None:
    if callback.message.chat.type not in {"group", "supergroup"}:
        await callback.answer("این دکمه فقط داخل گروه کار می‌کنه.", show_alert=True)
        return
    tag_id = callback.data.split(":", 1)[1].replace("_", " ")
    if tag_id == "none":
        if not await db.equip_tag(callback.message.chat.id, callback.from_user.id, None):
            await callback.answer("اول با /start توی گروه ثبت‌نام کن.", show_alert=True)
            return
        await callback.answer("تگ برداشته شد.")
        await safe_edit_text(callback.message, "🏷️ تگ فعال برداشته شد. با /tag دوباره انتخاب کن.")
        return
    if tag_id not in TAGS:
        await callback.answer("تگ نامعتبره.", show_alert=True)
        return
    if not await db.equip_tag(callback.message.chat.id, callback.from_user.id, tag_id):
        await callback.answer("این تگ رو نداری؛ اول از /shop بخرش.", show_alert=True)
        return
    tag = TAGS[tag_id]
    await callback.answer(f"تگ {tag['name']} فعال شد!")
    await safe_edit_text(
        callback.message,
        f"🏷️ تگ فعال تو: <b>{tag['name']}</b>\n"
        "حالا کنار اسمت در /leaderboard دیده می‌شه 😎",
        parse_mode="HTML",
    )

@router.message(Command("points"))
async def points_command(message: Message, db: Database, owner_id: int) -> None:
    player = await get_active_player(message, db, owner_id)
    if not player:
        return
    lines = [
        f"🎯 امتیاز فعلی تو: <b>{player['points']}</b>",
        "\n<b>امتیازها چطور به دست میان؟</b>",
        f"✅ حضور موفق: +{POINTS['attendance']}",
        f"🧠 جواب درست سؤال: +{POINTS['question']}",
        f"🏆 برد در چالش: +{POINTS['challenge_win']}",
        f"🤝 شرکت در چالش (باخت): +{POINTS['challenge_loss']}",
        f"🎁 جایزهٔ روزانه: +{POINTS['daily']}",
        "\n💡 جدول امتیازها: /leaderboard و بعد دکمهٔ «🎯 امتیاز».",
    ]
    await message.answer("\n".join(lines), parse_mode="HTML")
