from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def question_keyboard(question_id: int, options: tuple[str, ...]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{index + 1}. {option}", callback_data=f"q:{question_id}:{index}")]
        for index, option in enumerate(options)
    ])


def challenge_keyboard(challenge_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🎯 قبول چالش", callback_data=f"challenge:yes:{challenge_id}"),
        InlineKeyboardButton(text="رد کردن", callback_data=f"challenge:no:{challenge_id}"),
    ]])


def owner_groups_keyboard(groups) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"🏫 {row['title'][:35]}", callback_data=f"owner:group:{row['chat_id']}")]
            for row in groups]
    return InlineKeyboardMarkup(inline_keyboard=rows or [[InlineKeyboardButton(text="هنوز گروهی ثبت نشده", callback_data="owner:none")]])


def owner_group_keyboard(chat_id: int, values: dict[str, str], title: str) -> InlineKeyboardMarkup:
    mute_label = "✅ روشن" if values["real_mutes_enabled"] == "1" else "❌ خاموش"
    pvp_label = "✅ روشن" if values["pvp_enabled"] == "1" else "❌ خاموش"
    game_label = "✅ روشن" if values["game_enabled"] == "1" else "❌ خاموش"
    lock_label = f"⏱️ {values['bot_lockout_minutes']} دقیقه"
    mute_time_label = f"🔇 {values['real_mute_minutes']} دقیقه"
    lock_enabled = "✅ فعال" if values["bot_lockout_enabled"] == "1" else "❌ غیرفعال"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🎮 بازی: {game_label}", callback_data=f"owner:toggle:game_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎯 چالش‌ها: {pvp_label}", callback_data=f"owner:toggle:pvp_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🚫 محرومیت ربات: {lock_enabled}", callback_data=f"owner:toggle:bot_lockout_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"مدت محرومیت ربات: {lock_label}", callback_data=f"owner:cycle:bot_lockout_minutes:{chat_id}")],
        [InlineKeyboardButton(text=f"🔇 سکوت واقعی گروه: {mute_label}", callback_data=f"owner:toggle:real_mutes_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"مدت سکوت واقعی: {mute_time_label}", callback_data=f"owner:cycle:real_mute_minutes:{chat_id}")],
        [InlineKeyboardButton(text=f"🎁 جایزهٔ روزانه: {values['daily_coins']} سکه", callback_data=f"owner:cycle:daily_coins:{chat_id}")],
        [InlineKeyboardButton(text=f"✨ XP روزانه: {values['daily_xp']}", callback_data=f"owner:cycle:daily_xp:{chat_id}")],
        [InlineKeyboardButton(text=f"💤 سقف درآمد آفلاین: {values['passive_cap_hours']} ساعت", callback_data=f"owner:cycle:passive_cap_hours:{chat_id}")],
        [InlineKeyboardButton(text="⬅️ فهرست گروه‌ها", callback_data="owner:groups")],
    ])
