from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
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
        "🛠️ <b>پنل تنظیمات مدرسه RPG</b>\n\n"
        "این پنل خصوصی است و فقط حساب مالک ربات به آن دسترسی دارد.\n"
        "یک گروه را انتخاب کن:",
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
    if key not in {"game_enabled", "pvp_enabled", "real_mutes_enabled", "bot_lockout_enabled"}:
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
    choices = {
        "bot_lockout_minutes": [5, 10, 15, 20, 30],
        "real_mute_minutes": [1, 2, 3, 5, 10],
        "daily_coins": [20, 35, 50, 75, 100],
        "daily_xp": [10, 20, 30, 40, 50],
        "passive_cap_hours": [6, 12, 18, 24],
    }
    if key not in choices:
        await callback.answer("این گزینه قابل تغییر نیست.", show_alert=True)
        return
    values = await db.settings(chat_id)
    current = int(values[key])
    options = choices[key]
    try:
        next_value = options[(options.index(current) + 1) % len(options)]
    except ValueError:
        next_value = options[0]
    await db.set_setting(chat_id, key, str(next_value))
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
