from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from ..database import Database
from ..keyboards import owner_group_keyboard, owner_groups_keyboard

router = Router(name="owner_controls")


def is_owner_private(user_id: int, chat_type: str, owner_id: int) -> bool:
    return user_id == owner_id and chat_type == "private"


@router.message(Command("panel"))
async def owner_panel(message: Message, db: Database, owner_id: int) -> None:
    if message.chat.type != "private" or not message.from_user or message.from_user.id != owner_id:
        # Do not expose whether an owner account is configured.
        return
    groups = await db.groups()
    await message.answer(
        "🛠️ <b>پنل تنظیمات Sampadac</b>\n\n"
        "این پنل خصوصی است و فقط حساب مالک ربات به آن دسترسی دارد.\n"
        "یک گروه را انتخاب کن.\n"
        "فرمان‌های مالک در همین گفت‌وگوی خصوصی: /adminstats، /adjust و /broadcast",
        reply_markup=owner_groups_keyboard(groups),
        parse_mode="HTML",
    )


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
        try:
            chat = await bot.get_chat(chat_id)
            if chat.type != "supergroup":
                await callback.answer("سکوت واقعی فقط در سوپرگروه قابل استفاده است.", show_alert=True)
                return
            me = await bot.get_me()
            member = await bot.get_chat_member(chat_id, me.id)
            if member.status != "administrator" or not getattr(member, "can_restrict_members", False):
                await callback.answer("اول به ربات دسترسی محدود کردن اعضا بده و دوباره امتحان کن.", show_alert=True)
                return
        except TelegramAPIError:
            await callback.answer("وضعیت دسترسی ربات قابل بررسی نیست؛ تنظیم روشن نشد.", show_alert=True)
            return
    if key == "real_mutes_enabled" and new_value == "1":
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
    if not message.from_user or not is_owner_private(message.from_user.id, message.chat.type, owner_id):
        return
    stats = await db.statistics()
    await message.answer(
        "📊 <b>آمار Sampadac</b>\n"
        f"گروه‌ها: {stats['groups']} | بازیکنان: {stats['players']}\n"
        f"مجموع XP: {stats['xp']} | موجودی سکه‌ها: {stats['coins']}\n"
        f"چالش‌های انجام‌شده: {stats['challenges']}\n"
        f"تراکنش‌های امروز: {stats['transactions_today']}",
        parse_mode="HTML",
    )


@router.message(Command("adjust"))
async def owner_adjust(message: Message, command: CommandObject, db: Database, owner_id: int) -> None:
    if not message.from_user or not is_owner_private(message.from_user.id, message.chat.type, owner_id):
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
    if not message.from_user or not is_owner_private(message.from_user.id, message.chat.type, owner_id):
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
            await bot.send_message(int(group["chat_id"]), f"📢 <b>اطلاعیهٔ Sampadac</b>\n\n{escaped}")
            sent += 1
        except TelegramAPIError:
            failed += 1
    await message.answer(f"📣 ارسال تمام شد؛ موفق: {sent} | ناموفق: {failed}")
