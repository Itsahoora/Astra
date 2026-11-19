# مدرسه RPG — Telegram Group Bot

A Persian classroom-themed, group-only RPG bot. This is an independent implementation built from scratch; it does not use or copy another bot's private source code.

**Version:** 0.1.0 — playable foundation

## Features in v0.1.0

- Per-group player accounts, XP, levels, coins, profiles, and leaderboard
- `استاد حاضر` or `حاضر`: a fixed 50/50 reward-or-punishment roll, with a five-minute cooldown
- Daily reward and one daily multiple-choice question
- Five upgradeable skills: economy, study, luck, business, and resilience
- Capped offline income collected with `/collect`
- Friendly player challenges: the target must accept before the result is calculated
- Small consumable shop and inventory
- Private owner-only settings panel at `/panel`
- Two configurable punishment paths: an in-game bot lockout, or an optional temporary Telegram group mute
- SQLite persistence and an audit log for punishment actions

## Important permission and consent design

- The owner panel is available **only** to the Telegram user ID in `OWNER_TELEGRAM_ID`, and only in that user's private chat with the bot. Group members cannot open it or use its callback buttons.
- Real group mutes are **off by default**.
- Players must explicitly send `/accept_mutes` after the owner has enabled real mutes. They can withdraw consent at any time with `/revoke_mutes`. If the owner changes the real-mute duration or re-enables the feature, everyone must opt in again.
- A real mute can only target an enrolled player who consented, is not a group administrator/creator, and is not the bot owner. The bot checks that it is a Telegram supergroup administrator with `can_restrict_members` before applying the mute.
- Real mutes are temporary (1–10 minutes) and Telegram automatically expires the restriction. If Telegram refuses a mute and in-game lockout is enabled, the bot falls back to the in-game lockout instead.
- The bot does not need every administrator permission. Grant only **Restrict members** if you want the real-mute feature. For the rest of the game, add it as a group member or administrator according to your group's needs.
- Challenges are score-based in-game contests. A target must accept before one can begin.

Telegram documents `restrictChatMember` as a supergroup operation requiring administrator rights and the appropriate restriction permission: <https://core.telegram.org/bots/api#restrictchatmember>.

## 1. Create the bot

1. Open Telegram's official `@BotFather` and create a bot with `/newbot`.
2. Copy the API token. Treat it like a password; do not post it in chat or commit it to Git.
3. Find your numeric Telegram user ID. This is used to lock the owner panel to your account.

## 2. Install on Windows 11

Open PowerShell in this project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Edit `.env`:

```dotenv
BOT_TOKEN=your_botfather_token
OWNER_TELEGRAM_ID=your_numeric_telegram_user_id
DATABASE_PATH=./data/school_rpg.sqlite3
LOG_LEVEL=INFO
```

Then start it:

```powershell
python run.py
```

## 3. Install on Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
$EDITOR .env
python run.py
```

## 4. Add it to your group

1. Add the bot to your school-friends group.
2. Promote it to administrator only if you want it to receive ordinary group messages and/or enforce real mutes. For real mutes, grant **Restrict members**; do not grant unrelated permissions.
3. In the group, send `/help` or `/join`. The group is added to the owner's settings list.
4. Each player sends `/join` to create their own account.
5. Send the Persian phrase `استاد حاضر` to roll for attendance.
6. Open the bot's private chat from the owner account and send `/panel` to configure the group.

For actual Telegram mutes, the group must be a **supergroup**, the bot must have `can_restrict_members`, and each affected player must have explicitly opted in with `/accept_mutes`. The real-mute toggle remains off until the owner enables it in the panel.

## Commands

| Command | Purpose |
|---|---|
| `/join` | Join the game in a group |
| `/profile` | View XP, level, coins, skills, and offline income |
| `/daily` | Claim the daily reward |
| `/question` | Get the daily question |
| `/skills` | View skill levels and upgrade costs |
| `/upgrade economy` | Upgrade a skill (`study`, `luck`, `business`, `resilience` also work) |
| `/collect` | Collect capped offline income |
| `/leaderboard` | View the group leaderboard |
| `/challenge` | Reply to an enrolled player's message with `/challenge` to invite them to a friendly challenge |
| `/shop` | View items |
| `/buy coffee` | Buy an item |
| `/inventory` | View your items |
| `/use coffee` | Use an item |
| `/accept_mutes` | Explicitly opt in to real group mutes when enabled by the owner |
| `/revoke_mutes` | Withdraw consent to real group mutes |
| `/help` | Show help |
| `/panel` | Private owner-only control panel |

## Owner panel settings

The private panel is per-group and currently controls:

- Game on/off
- Friendly challenges on/off
- In-game lockout on/off and duration (5–30 minutes)
- Real group mute on/off and duration (1–10 minutes)
- Daily coins, daily XP, and offline-income cap

The owner ID check is performed for both `/panel` and every owner callback. Keep `.env` private.

## Data and backups

Player information and group settings are stored locally in `data/school_rpg.sqlite3`. Back up that file while the bot is stopped. Do not upload the database publicly; it contains Telegram user IDs and group activity data.

## Development checks

```bash
pip install -r requirements-dev.txt
python -m compileall -q .
pytest -q
```

## Current limitations / next milestones

This is a first playable foundation, not a final production release. It does not yet include localization settings, a full admin audit viewer, advanced shop effects, recurring events, database backups from the owner panel, or a web dashboard. The bot should be run continuously on a trusted computer or server for reliable group availability.
