from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from ..database import Database
from ..game import ACHIEVEMENTS, GROUP_EVENTS, ITEMS, SKILL_ALIASES, SKILLS, TAGS
from ..keyboards import owner_group_keyboard, owner_groups_keyboard

router = Router(name="owner_controls")

def is_owner_private(user_id: int, chat_type: str, owner_id: int) -> bool:
    return user_id == owner_id and chat_type == "private"

def is_owner_message(message: Message, owner_id: int) -> bool:
    return bool(message.from_user) and message.from_user.id == owner_id

def resolve_owner_target(message: Message, parts: list[str]) -> tuple[int, int, list[str]] | None:
    """Group: reply target or first arg is user_id. Private: group_id user_id prefix."""
    if message.chat.type in {"group", "supergroup"}:
        replied = message.reply_to_message
        if replied and replied.from_user and not replied.from_user.is_bot:
            return message.chat.id, replied.from_user.id, parts
        if not parts:
            return None
        try:
            return message.chat.id, int(parts[0]), parts[1:]
        except ValueError:
            return None
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]), int(parts[1]), parts[2:]
    except ValueError:
        return None

def resolve_owner_chat(message: Message, parts: list[str]) -> tuple[int, list[str]] | None:
    """Group: current chat. Private: first arg is group_id."""
    if message.chat.type in {"group", "supergroup"}:
        return message.chat.id, parts
    if not parts:
        return None
    try:
        return int(parts[0]), parts[1:]
    except ValueError:
        return None


async def ensure_owner_group(message: Message, db: Database, chat_id: int) -> bool:
    """Register the current group, or reject unknown group IDs typed in private."""
    if message.chat.type in {"group", "supergroup"} and chat_id == message.chat.id:
        await db.register_group(chat_id, getattr(message.chat, "title", None) or "Telegram group")
        return True
    known = {int(row["chat_id"]) for row in await db.groups()}
    if chat_id not in known:
        await message.answer("این گروه در فهرست ربات نیست؛ اول ربات را به گروه اضافه کن.")
        return False
    return True


async def real_mute_permissions_ok(bot: Bot, chat_id: int) -> tuple[bool, str]:
    """Shared guard used by both the panel and /setsetting before enabling real mutes."""
    try:
        chat = await bot.get_chat(chat_id)
        if chat.type != "supergroup":
            return False, "سکوت واقعی فقط در سوپرگروه قابل استفاده است."
        me = await bot.get_me()
        member = await bot.get_chat_member(chat_id, me.id)
        if member.status != "administrator" or not getattr(member, "can_restrict_members", False):
            return False, "اول به ربات دسترسی محدود کردن اعضا بده و دوباره امتحان کن."
    except TelegramAPIError:
        return False, "وضعیت دسترسی ربات قابل بررسی نیست؛ تنظیم روشن نشد."
    return True, ""


@router.message(Command("panel"))
async def owner_panel(message: Message, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        # Do not expose whether an owner account is configured.
        return
    if message.chat.type != "private":
        await message.answer("پنل تنظیمات فقط در چت خصوصی ربات قابل استفاده است.")
        return
    groups = await db.groups()
    await message.answer(
        "🛠️ <b>پنل تنظیمات Astra</b>\n\n"
        "این پنل فقط برای حساب مالک ربات در چت خصوصی است.\n"
        "یک گروه را انتخاب کن.\n"
        "فرمان‌های مالک: /adminstats، /adjust، /broadcast و /ownerhelp برای قدرت‌های ویژه",
        reply_markup=owner_groups_keyboard(groups),
        parse_mode="HTML",
    )

OWNER_HELP_TEXT = (
        "👑 <b>قدرت‌های مالک — دسترسی نامحدود</b>\n\n"
        "در گروه: روی پیام بازیکن ریپلای کن یا شناسه‌اش را بده.\n"
        "در خصوصی: اول شناسهٔ گروه، بعد شناسهٔ بازیکن.\n\n"
        "💰 <code>/give [user] coins [xp]</code> — سکه/XP بده (یا کم کن)\n"
        "🎯 <code>/setpoints [user] N</code> — امتیاز را تنظیم کن\n"
        "🧠 <code>/setskill [user] skill 0-10</code> — سطح مهارت\n"
        "🏷️ <code>/grant [user] tag|all</code> — تگ رایگان بده\n"
        "🏅 <code>/unlock [user] achievement|all</code> — نشان بده\n"
        "🎒 <code>/giveitem [user] item [count]</code> — آیتم بده\n"
        "⏳ <code>/resetcooldown [user|all]</code> — صفر کردن کول‌داون‌ها و محرومیت\n"
        "🎲 <code>/forceevent event_key [minutes]</code> — شروع فوری رویداد\n"
        "⚙️ <code>/setsetting key value</code> — تغییر هر تنظیم گروه\n"
        "📊 <code>/adminstats</code> | 💰 <code>/adjust group user coins xp</code> | 📣 <code>/broadcast متن</code>\n\n"
        f"🎲 رویدادها: {', '.join(GROUP_EVENTS)}\n"
        f"🧠 مهارت‌ها: {', '.join(SKILLS)}\n"
        f"🏷️ تگ‌ها: {', '.join(TAGS)}\n"
        f"🏅 نشان‌ها: {', '.join(ACHIEVEMENTS)}\n"
        f"🎒 آیتم‌ها: {', '.join(ITEMS)}\n\n"
        "💡 مالک در بازی هم محدود نمی‌شود: بدون کول‌داون، بدون محرومیت، چالش با همه."
)


@router.message(Command("ownerhelp", "godhelp"))
async def owner_help(message: Message, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    await message.answer(OWNER_HELP_TEXT, parse_mode="HTML")


@router.callback_query(F.data == "owner:groups")
async def owner_back(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if not is_owner_private(callback.from_user.id, callback.message.chat.type, owner_id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return
    groups = await db.groups()
    await callback.message.edit_text(
        "🛠️ <b>پنل تنظیمات</b>\nیک گروه را انتخاب کن:",
        reply_markup=owner_groups_keyboard(groups),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("owner:group:"))
async def owner_select_group(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if not is_owner_private(callback.from_user.id, callback.message.chat.type, owner_id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit(":", 1)[1])
    except (ValueError, AttributeError):
        await callback.answer("گروه نامعتبر است.", show_alert=True)
        return
    known = {int(row["chat_id"]): row["title"] for row in await db.groups()}
    if chat_id not in known:
        await callback.answer("این گروه در فهرست نیست.", show_alert=True)
        return
    values = await db.settings(chat_id)
    await callback.message.edit_text(
        f"⚙️ <b>تنظیمات: {html.escape(known[chat_id])}</b>\n\n"
        "همهٔ تغییرات فقط روی همین گروه اعمال می‌شوند.\n"
        "سکوت واقعی گروه به‌صورت پیش‌فرض خاموش است.",
        reply_markup=owner_group_keyboard(chat_id, values, known[chat_id]),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("owner:toggle:"))
async def owner_toggle(callback: CallbackQuery, db: Database, bot: Bot, owner_id: int) -> None:
    if not is_owner_private(callback.from_user.id, callback.message.chat.type, owner_id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return
    try:
        _, _, key, raw_chat_id = callback.data.split(":", 3)
        chat_id = int(raw_chat_id)
    except (ValueError, AttributeError):
        await callback.answer("تنظیم نامعتبر است.", show_alert=True)
        return
    known = {int(row["chat_id"]) for row in await db.groups()}
    if chat_id not in known:
        await callback.answer("این گروه در فهرست نیست.", show_alert=True)
        return
    settings = await db.settings(chat_id)
    if key not in {
        "game_enabled", "pvp_enabled", "leaderboard_enabled", "real_mutes_enabled", "bot_lockout_enabled",
        "achievements_enabled", "streaks_enabled", "events_enabled", "inventory_enabled",
        "titles_enabled", "daily_enabled", "questions_enabled", "skills_enabled", "attendance_enabled",
    }:
        await callback.answer("این گزینه قابل تغییر نیست.", show_alert=True)
        return
    new_value = "0" if settings[key] == "1" else "1"
    if key == "real_mutes_enabled" and new_value == "1":
        allowed, reason = await real_mute_permissions_ok(bot, chat_id)
        if not allowed:
            await callback.answer(reason, show_alert=True)
            return
        await db.reset_real_mute_consents(chat_id)
    await db.set_setting(chat_id, key, new_value)
    await db.audit(chat_id, f"owner_toggle_{key}", actor_id=callback.from_user.id, details=new_value)
    known = {int(row["chat_id"]): row["title"] for row in await db.groups()}
    updated = await db.settings(chat_id)
    await callback.message.edit_reply_markup(reply_markup=owner_group_keyboard(chat_id, updated, known.get(chat_id, "Group")))
    await callback.answer("تنظیم ذخیره شد.")


@router.callback_query(F.data.startswith("owner:cycle:"))
async def owner_cycle(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if not is_owner_private(callback.from_user.id, callback.message.chat.type, owner_id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return
    try:
        _, _, key, raw_chat_id = callback.data.split(":", 3)
        chat_id = int(raw_chat_id)
    except (ValueError, AttributeError):
        await callback.answer("تنظیم نامعتبر است.", show_alert=True)
        return
    known = {int(row["chat_id"]) for row in await db.groups()}
    if chat_id not in known:
        await callback.answer("این گروه در فهرست نیست.", show_alert=True)
        return
    choices: dict[str, list[str]] = {
        "bot_lockout_minutes": ["5", "10", "15", "20", "30"],
        "real_mute_minutes": ["1", "2", "3", "5", "10"],
        "daily_coins": ["20", "35", "50", "75", "100"],
        "daily_xp": ["10", "20", "30", "40", "50"],
        "passive_cap_hours": ["6", "12", "18", "24"],
        "attendance_probability": ["0.4", "0.5", "0.6"],
        "attendance_reward_multiplier": ["0.5", "1", "1.5", "2"],
        "event_frequency_hours": ["6", "12", "24", "48", "72", "168"],
        "event_chance_percent": ["10", "25", "50", "100"],
        "event_duration_minutes": ["15", "30", "60", "120", "240"],
        "event_reward_coins": ["5", "10", "20", "50"],
        "event_reward_xp": ["5", "15", "25", "50"],
        "skill_max_level": ["5", "10"],
        "skill_price_multiplier": ["1", "1.5", "2"],
    }
    if key not in choices:
        await callback.answer("این گزینه قابل تغییر نیست.", show_alert=True)
        return
    values = await db.settings(chat_id)
    options = choices[key]
    try:
        next_value = options[(options.index(values[key]) + 1) % len(options)]
    except ValueError:
        next_value = options[0]
    await db.set_setting(chat_id, key, next_value)
    if key == "real_mute_minutes":
        await db.reset_real_mute_consents(chat_id)
    await db.audit(chat_id, f"owner_set_{key}", actor_id=callback.from_user.id, details=str(next_value))
    known = {int(row["chat_id"]): row["title"] for row in await db.groups()}
    updated = await db.settings(chat_id)
    await callback.message.edit_reply_markup(reply_markup=owner_group_keyboard(chat_id, updated, known.get(chat_id, "Group")))
    if key == "real_mute_minutes":
        await callback.answer(f"مدت جدید: {next_value} دقیقه؛ پذیرش همهٔ بازیکن‌ها برای این مدت دوباره لازم است.")
    else:
        await callback.answer(f"مقدار جدید ذخیره شد: {next_value}")


@router.callback_query(F.data == "owner:none")
async def owner_no_groups(callback: CallbackQuery, owner_id: int) -> None:
    if not is_owner_private(callback.from_user.id, callback.message.chat.type, owner_id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return
    await callback.answer("ربات را به گروه اضافه کن؛ سپس /join یا /help را در گروه اجرا کن.", show_alert=True)


@router.message(Command("adminstats"))
async def owner_stats(message: Message, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    stats = await db.statistics()
    await message.answer(
        "📊 <b>آمار Astra</b>\n"
        f"گروه‌ها: {stats['groups']} | بازیکنان: {stats['players']}\n"
        f"مجموع XP: {stats['xp']} | موجودی سکه‌ها: {stats['coins']}\n"
        f"چالش‌های انجام‌شده: {stats['challenges']}\n"
        f"تراکنش‌های امروز: {stats['transactions_today']}",
        parse_mode="HTML",
    )


@router.message(Command("adjust"))
async def owner_adjust(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    if len(parts) != 4:
        await message.answer("<code>/adjust group_id user_id coins_delta xp_delta</code>", parse_mode="HTML")
        return
    try:
        chat_id, user_id, coins_delta, xp_delta = map(int, parts)
    except ValueError:
        await message.answer("شناسه‌ها و مقدار تغییر باید عدد باشند.")
        return
    if abs(coins_delta) > 100_000 or abs(xp_delta) > 100_000:
        await message.answer("مقدار تغییر نمی‌تواند بیشتر از ۱۰۰٬۰۰۰ باشد.")
        return
    if not await db.change_balance(
        chat_id, user_id, coins_delta=coins_delta, xp_delta=xp_delta,
        reason="owner_adjustment", actor_id=owner_id,
    ):
        await message.answer("بازیکن پیدا نشد یا نتیجه باعث موجودی منفی می‌شود.")
        return
    await db.audit(
        chat_id, "owner_balance_adjustment", actor_id=owner_id, target_id=user_id,
        details=f"coins={coins_delta},xp={xp_delta}",
    )
    await message.answer("✅ تغییر موجودی و XP ثبت شد.")


@router.message(Command("broadcast"))
async def owner_broadcast(message: Message, command: CommandObject, bot: Bot, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    text = (command.args or "").strip()
    if not text:
        await message.answer("فرمت: /broadcast متن اطلاعیه")
        return
    escaped = html.escape(text[:3500])
    sent = 0
    failed = 0
    for group in await db.groups():
        try:
            await bot.send_message(int(group["chat_id"]), f"📢 <b>اطلاعیهٔ Astra</b>\n\n{escaped}")
            sent += 1
        except TelegramAPIError:
            failed += 1
    await message.answer(f"📣 ارسال تمام شد؛ موفق: {sent} | ناموفق: {failed}")

@router.message(Command("give"))
async def owner_give(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) < 1:
        await message.answer("فرمت: /give [user_id] coins [xp] — در گروه روی پیام بازیکن ریپلای کن.")
        return
    chat_id, user_id, rest = target
    try:
        coins_delta = int(rest[0])
        xp_delta = int(rest[1]) if len(rest) > 1 else 0
    except ValueError:
        await message.answer("مقدار سکه و XP باید عدد باشد.")
        return
    if abs(coins_delta) > 100_000 or abs(xp_delta) > 100_000:
        await message.answer("مقدار تغییر نمی‌تواند بیشتر از ۱۰۰٬۰۰۰ باشد.")
        return
    if not await db.change_balance(
        chat_id, user_id, coins_delta=coins_delta, xp_delta=xp_delta,
        reason="owner_give", actor_id=owner_id,
    ):
        await message.answer("بازیکن پیدا نشد یا نتیجه باعث موجودی منفی می‌شود.")
        return
    await db.audit(chat_id, "owner_give", actor_id=owner_id, target_id=user_id, details=f"coins={coins_delta},xp={xp_delta}")
    await message.answer(f"✅ اعمال شد: {coins_delta:+} سکه و {xp_delta:+} XP برای {user_id}.")

@router.message(Command("setpoints"))
async def owner_setpoints(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) != 1:
        await message.answer("فرمت: /setpoints [user_id] N")
        return
    chat_id, user_id, rest = target
    try:
        points = int(rest[0])
    except ValueError:
        await message.answer("امتیاز باید عدد باشد.")
        return
    if points < 0 or not await db.player(chat_id, user_id):
        await message.answer("بازیکن پیدا نشد یا امتیاز نامعتبر است (باید ۰ یا بیشتر باشد).")
        return
    await db.update_player(chat_id, user_id, {"points": points})
    await db.audit(chat_id, "owner_setpoints", actor_id=owner_id, target_id=user_id, details=str(points))
    await message.answer(f"🎯 امتیاز {user_id} روی {points} تنظیم شد.")

@router.message(Command("setskill"))
async def owner_setskill(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) != 2:
        await message.answer(f"فرمت: /setskill [user_id] skill 0-10\nمهارت‌ها: {', '.join(SKILLS)}")
        return
    chat_id, user_id, rest = target
    skill = SKILL_ALIASES.get(rest[0].lower(), rest[0].lower())
    try:
        level = int(rest[1])
        changed = await db.set_skill_level(chat_id, user_id, skill, level)
    except ValueError:
        await message.answer(f"مهارت یا سطح نامعتبر است. مهارت‌ها: {', '.join(SKILLS)} (سطح ۰ تا ۱۰)")
        return
    if not changed:
        await message.answer("بازیکن پیدا نشد.")
        return
    await db.audit(chat_id, "owner_setskill", actor_id=owner_id, target_id=user_id, details=f"{skill}={level}")
    await message.answer(f"🧠 مهارت {skill} بازیکن {user_id} روی سطح {level} تنظیم شد.")

@router.message(Command("grant"))
async def owner_grant_tag(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) != 1:
        await message.answer(f"فرمت: /grant [user_id] tag|all\nتگ‌ها: {', '.join(TAGS)}")
        return
    chat_id, user_id, rest = target
    requested = rest[0].lower().replace("_", " ")
    tag_ids = list(TAGS) if requested == "all" else [requested]
    granted = [tag_id for tag_id in tag_ids if await db.grant_tag(chat_id, user_id, tag_id)]
    if not granted:
        await message.answer("تگ نامعتبر است یا بازیکن پیدا نشد. /ownerhelp فهرست تگ‌ها را نشان می‌دهد.")
        return
    await db.audit(chat_id, "owner_grant_tag", actor_id=owner_id, target_id=user_id, details=",".join(granted))
    await message.answer(f"🏷️ تگ‌های {', '.join(granted)} به {user_id} داده شد (/tag).")

@router.message(Command("unlock"))
async def owner_unlock(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) != 1:
        await message.answer(f"فرمت: /unlock [user_id] achievement|all\nنشان‌ها: {', '.join(ACHIEVEMENTS)}")
        return
    chat_id, user_id, rest = target
    requested = rest[0].lower()
    keys = list(ACHIEVEMENTS) if requested == "all" else [requested]
    unlocked = [key for key in keys if await db.unlock_achievement(chat_id, user_id, key)]
    if not unlocked:
        await message.answer("نشان نامعتبر است، بازیکن پیدا نشد یا قبلاً باز شده. /ownerhelp فهرست را نشان می‌دهد.")
        return
    await db.audit(chat_id, "owner_unlock", actor_id=owner_id, target_id=user_id, details=",".join(unlocked))
    await message.answer(f"🏅 نشان‌های {', '.join(unlocked)} برای {user_id} باز شد.")

@router.message(Command("giveitem"))
async def owner_giveitem(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    target = resolve_owner_target(message, parts)
    if not target or len(target[2]) < 1:
        await message.answer(f"فرمت: /giveitem [user_id] item [count]\nآیتم‌ها: {', '.join(ITEMS)}")
        return
    chat_id, user_id, rest = target
    item = rest[0].lower()
    if item not in ITEMS:
        await message.answer(f"آیتم نامعتبر است. آیتم‌ها: {', '.join(ITEMS)}")
        return
    try:
        count = int(rest[1]) if len(rest) > 1 else 1
    except ValueError:
        await message.answer("تعداد باید عدد باشد.")
        return
    if not 1 <= count <= 100 or not await db.player(chat_id, user_id):
        await message.answer("بازیکن پیدا نشد یا تعداد نامعتبر است (۱ تا ۱۰۰).")
        return
    await db.add_inventory(chat_id, user_id, item, count)
    await db.audit(chat_id, "owner_giveitem", actor_id=owner_id, target_id=user_id, details=f"{item}x{count}")
    await message.answer(f"🎒 {count}× {ITEMS[item]['name']} به {user_id} داده شد (/inventory و /use).")

@router.message(Command("resetcooldown", "resetcd"))
async def owner_resetcooldown(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    chat_target = resolve_owner_chat(message, parts)
    if not chat_target:
        await message.answer("فرمت: /resetcooldown [user_id|all] — در گروه بدون آرگومان یعنی خودت.")
        return
    chat_id, rest = chat_target
    if rest and rest[0].lower() == "all":
        user_id = None
    elif rest:
        try:
            user_id = int(rest[0])
        except ValueError:
            await message.answer("شناسه باید عدد یا all باشد.")
            return
    elif message.chat.type in {"group", "supergroup"}:
        replied = message.reply_to_message
        user_id = replied.from_user.id if replied and replied.from_user else message.from_user.id
    else:
        await message.answer("در خصوصی شناسهٔ بازیکن یا all لازم است.")
        return
    changed = await db.clear_cooldowns(chat_id, user_id)
    await db.audit(chat_id, "owner_resetcooldown", actor_id=owner_id, target_id=user_id, details=str(changed))
    await message.answer(f"⏳ کول‌داون‌ها و محرومیت {changed} بازیکن صفر شد.")

@router.message(Command("forceevent"))
async def owner_forceevent(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    chat_target = resolve_owner_chat(message, parts)
    if not chat_target or len(chat_target[1]) < 1:
        await message.answer(f"فرمت: /forceevent event_key [minutes]\nرویدادها: {', '.join(GROUP_EVENTS)}")
        return
    chat_id, rest = chat_target
    if not await ensure_owner_group(message, db, chat_id):
        return
    event_key = rest[0].lower()
    if event_key not in GROUP_EVENTS:
        await message.answer(f"رویداد نامعتبر است. رویدادها: {', '.join(GROUP_EVENTS)}")
        return
    settings = await db.settings(chat_id)
    try:
        minutes = int(rest[1]) if len(rest) > 1 else int(settings["event_duration_minutes"])
    except ValueError:
        await message.answer("مدت باید عدد (دقیقه) باشد.")
        return
    result = await db.start_event_now(
        chat_id, event_key, duration_minutes=minutes,
        reward_coins=int(settings["event_reward_coins"]), reward_xp=int(settings["event_reward_xp"]),
        frequency_hours=int(settings["event_frequency_hours"]),
    )
    if not result:
        await message.answer("شروع رویداد ناموفق بود.")
        return
    await db.audit(chat_id, "owner_forceevent", actor_id=owner_id, details=f"{event_key}:{minutes}m")
    definition = GROUP_EVENTS[event_key]
    holiday_note = f"\n🎁 {result['holiday_players']} بازیکن پاداش تعطیلی گرفتند." if result["holiday_players"] else ""
    await message.answer(
        f"🎲 رویداد «{definition['name']}» برای {minutes} دقیقه شروع شد!{holiday_note}\n"
        "💡 بازیکن‌ها با «استاد حاضر» ازش استفاده می‌کنن."
    )

@router.message(Command("setsetting"))
async def owner_setsetting(
    message: Message, command: CommandObject, db: Database, owner_id: int, bot: Bot | None = None,
) -> None:
    if not is_owner_message(message, owner_id):
        return
    parts = (command.args or "").split()
    chat_target = resolve_owner_chat(message, parts)
    if not chat_target or len(chat_target[1]) != 2:
        await message.answer("فرمت: /setsetting key value — مثلاً /setsetting attendance_probability 0.7")
        return
    chat_id, rest = chat_target
    key, value = rest[0], rest[1]
    if not await ensure_owner_group(message, db, chat_id):
        return
    if key == "real_mutes_enabled" and value == "1" and bot is not None:
        allowed, reason = await real_mute_permissions_ok(bot, chat_id)
        if not allowed:
            await message.answer(reason)
            return
    try:
        await db.set_setting(chat_id, key, value)
    except ValueError as exc:
        await message.answer(f"تنظیم نامعتبر: {html.escape(str(exc))}")
        return
    if key in {"real_mutes_enabled", "real_mute_minutes"}:
        await db.reset_real_mute_consents(chat_id)
    await db.audit(chat_id, "owner_setsetting", actor_id=owner_id, details=f"{key}={value}")
    await message.answer(f"⚙️ {key} = {value} ذخیره شد.")
