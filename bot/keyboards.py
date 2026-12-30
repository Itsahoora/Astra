from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from .game import ITEMS, TAGS, TITLES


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

def leaderboard_keyboard(category: str, page: int, *, has_next: bool = True) -> InlineKeyboardMarkup:
    categories = [
        ("xp", "⭐ XP"), ("level", "🎓 سطح"), ("coins", "🪙 سکه"), ("points", "🎯 امتیاز"),
        ("attendance", "📅 حضور"), ("streak", "🔥 پیاپی"), ("achievements", "🏅 نشان"), ("pvp", "🏆 چالش"),
    ]
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"lb:{key}:0") for key, label in categories[start:start + 3]]
        for start in range(0, len(categories), 3)
    ]
    pager = []
    if page > 0:
        pager.append(InlineKeyboardButton(text="⬅️ قبلی", callback_data=f"lb:{category}:{page - 1}"))
    pager.append(InlineKeyboardButton(text=f"صفحه {page + 1}", callback_data="lb:noop:0"))
    if has_next:
        pager.append(InlineKeyboardButton(text="بعدی ➡️", callback_data=f"lb:{category}:{page + 1}"))
    rows.append(pager)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def shop_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=f"{item['name']} — {item['cost']}🪙", callback_data=f"buy:{key}")
        for key, item in ITEMS.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=[buttons[start:start + 2] for start in range(0, len(buttons), 2)])

def tags_keyboard(tag_ids: list[str]) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="🚫 بدون تگ", callback_data="tag:none")]]
    for tag_id in tag_ids:
        tag = TAGS.get(tag_id)
        if tag:
            rows.append([InlineKeyboardButton(text=str(tag["name"]), callback_data=f"tag:{tag_id.replace(' ', '_')}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def titles_keyboard(title_ids: list[str]) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="بدون عنوان", callback_data="title:none")]]
    for title_id in title_ids:
        title = TITLES.get(title_id)
        if title:
            rows.append([InlineKeyboardButton(text=title["name"], callback_data=f"title:{title_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_groups_keyboard(groups) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"🏫 {row['title'][:35]}", callback_data=f"owner:group:{row['chat_id']}")]
            for row in groups]
    return InlineKeyboardMarkup(inline_keyboard=rows or [[InlineKeyboardButton(text="هنوز گروهی ثبت نشده", callback_data="owner:none")]])


def owner_group_keyboard(chat_id: int, values: dict[str, str], title: str) -> InlineKeyboardMarkup:
    def enabled(key: str) -> str:
        return "✅ روشن" if values[key] == "1" else "❌ خاموش"

    lock_label = f"⏱️ {values['bot_lockout_minutes']} دقیقه"
    mute_time_label = f"🔇 {values['real_mute_minutes']} دقیقه"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🎮 بازی: {enabled('game_enabled')}", callback_data=f"owner:toggle:game_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎯 چالش‌ها: {enabled('pvp_enabled')}", callback_data=f"owner:toggle:pvp_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🏆 رتبه‌بندی: {enabled('leaderboard_enabled')}", callback_data=f"owner:toggle:leaderboard_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🏅 نشان‌ها: {enabled('achievements_enabled')}", callback_data=f"owner:toggle:achievements_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🔥 زنجیرهٔ روزانه: {enabled('streaks_enabled')}", callback_data=f"owner:toggle:streaks_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎲 رویدادها: {enabled('events_enabled')}", callback_data=f"owner:toggle:events_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎒 فروشگاه: {enabled('inventory_enabled')}", callback_data=f"owner:toggle:inventory_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎭 عنوان‌ها: {enabled('titles_enabled')}", callback_data=f"owner:toggle:titles_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎁 جایزهٔ روزانه: {enabled('daily_enabled')}", callback_data=f"owner:toggle:daily_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🧩 سؤال روز: {enabled('questions_enabled')}", callback_data=f"owner:toggle:questions_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🧠 مهارت‌ها: {enabled('skills_enabled')}", callback_data=f"owner:toggle:skills_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🎓 اعلام حضور: {enabled('attendance_enabled')}", callback_data=f"owner:toggle:attendance_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"🚪 مجازات داخل بازی: {enabled('bot_lockout_enabled')}", callback_data=f"owner:toggle:bot_lockout_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"مدت محرومیت ربات: {lock_label}", callback_data=f"owner:cycle:bot_lockout_minutes:{chat_id}")],
        [InlineKeyboardButton(text=f"🔇 سکوت واقعی گروه: {enabled('real_mutes_enabled')}", callback_data=f"owner:toggle:real_mutes_enabled:{chat_id}")],
        [InlineKeyboardButton(text=f"مدت سکوت واقعی: {mute_time_label}", callback_data=f"owner:cycle:real_mute_minutes:{chat_id}")],
        [InlineKeyboardButton(text=f"🎁 جایزهٔ روزانه: {values['daily_coins']} سکه", callback_data=f"owner:cycle:daily_coins:{chat_id}")],
        [InlineKeyboardButton(text=f"✨ XP روزانه: {values['daily_xp']}", callback_data=f"owner:cycle:daily_xp:{chat_id}")],
        [InlineKeyboardButton(text=f"💤 سقف درآمد آفلاین: {values['passive_cap_hours']} ساعت", callback_data=f"owner:cycle:passive_cap_hours:{chat_id}")],
        [InlineKeyboardButton(text=f"🎲 شانس حضور: {values['attendance_probability']}", callback_data=f"owner:cycle:attendance_probability:{chat_id}")],
        [InlineKeyboardButton(text=f"🎁 ضریب پاداش حضور: ×{values['attendance_reward_multiplier']}", callback_data=f"owner:cycle:attendance_reward_multiplier:{chat_id}")],
        [InlineKeyboardButton(text=f"⏰ فاصلهٔ رویداد: {values['event_frequency_hours']} ساعت", callback_data=f"owner:cycle:event_frequency_hours:{chat_id}")],
        [InlineKeyboardButton(text=f"🎲 شانس رویداد: {values['event_chance_percent']}%", callback_data=f"owner:cycle:event_chance_percent:{chat_id}")],
        [InlineKeyboardButton(text=f"⌛ مدت رویداد: {values['event_duration_minutes']} دقیقه", callback_data=f"owner:cycle:event_duration_minutes:{chat_id}")],
        [InlineKeyboardButton(text=f"🎁 پاداش رویداد: {values['event_reward_coins']} سکه", callback_data=f"owner:cycle:event_reward_coins:{chat_id}")],
        [InlineKeyboardButton(text=f"✨ XP رویداد: {values['event_reward_xp']}", callback_data=f"owner:cycle:event_reward_xp:{chat_id}")],
        [InlineKeyboardButton(text=f"📈 سقف مهارت: {values['skill_max_level']}", callback_data=f"owner:cycle:skill_max_level:{chat_id}")],
        [InlineKeyboardButton(text=f"💰 ضریب قیمت مهارت: ×{values['skill_price_multiplier']}", callback_data=f"owner:cycle:skill_price_multiplier:{chat_id}")],
        [InlineKeyboardButton(text="⬅️ فهرست گروه‌ها", callback_data="owner:groups")],
    ])
