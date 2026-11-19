# Sampadac — Telegram Group RPG Bot

A Persian classroom-themed, group-only RPG bot. This is an independent implementation built from scratch; it does not use or copy another bot's private source code.

**Version:** 0.2.0 — progression, events, and moderation expansion

## Features in v0.2.0

- Per-group player accounts, XP, levels, coins, profiles, and leaderboard
- `استاد حاضر` or `حاضر`: a configurable reward-or-punishment roll (50% by default), with skill bonuses and a five-minute cooldown
- Seven unlockable achievements with rewards and profile titles
- Daily rewards with consecutive-day streaks and 7/14/30-day milestones
- Configurable group events: surprise exam, school holiday, exam day, break time, and inspector
- Seven bounded, upgradeable skills: economy, intelligence, luck, investment, resilience, escape, and charisma
- Capped offline income collected with `/collect`
- Friendly PvP challenges with acceptance, cooldowns, protected admins/owner, and rankings
- Collectible shop items with timed effects, protection, XP bonuses, profile cosmetics, and transaction history
- Paginated leaderboards for XP, level, coins, attendance, streaks, achievements, and PvP wins
- Admin-only `/mute` and `/unmute` commands for direct group moderation
- Private owner-only settings panel at `/panel`
- Owner-only player balance/XP adjustment, bot statistics, and group announcements
- Two configurable punishment paths: an in-game bot lockout, or an optional temporary Telegram group mute
- SQLite persistence and an audit log for punishment actions

## Important permission and consent design

- The owner panel is available **only** to the Telegram user ID in `OWNER_TELEGRAM_ID`, and only in that user's private chat with the bot. Group members cannot open it or use its callback buttons.
- Real group mutes are **off by default**.
- Players must explicitly send `/accept_mutes` after the owner has enabled real mutes. They can withdraw consent at any time with `/revoke_mutes`. If the owner changes the real-mute duration or re-enables the feature, everyone must opt in again.
- A real mute can only target an enrolled player who consented, is not a group administrator/creator, and is not the bot owner. The bot checks that it is a Telegram supergroup administrator with `can_restrict_members` before applying the mute.
- The direct `/mute` and `/unmute` moderation commands are separate from game punishments: the invoker must be a group administrator with **Restrict members**, and the bot must also have that permission. These commands do not require player enrollment or game mute consent.
- Real mutes are temporary (1–10 minutes) and Telegram automatically expires the restriction. If Telegram refuses a mute and in-game lockout is enabled, the bot falls back to the in-game lockout instead.
- The bot does not need every administrator permission. Grant only **Restrict members** if you want the real-mute feature. For the rest of the game, add it as a group member or administrator according to your group's needs.
- Group administrators with **Restrict members** can reply to a user's message with `/mute 30m` (also accepts `2h` or `1d`, up to 30 days) or `/unmute`. These commands apply to Telegram group membership directly and do not require game enrollment or `/accept_mutes`.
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
2. Promote it to administrator if you want it to receive ordinary group messages, use `/mute` and `/unmute`, or enforce configured real mutes. Grant **Restrict members** for moderation; do not grant unrelated permissions.
3. In the group, send `/help` or `/join`. The group is added to the owner's settings list.
4. Each player sends `/join` to create their own account.
5. Send the Persian phrase `استاد حاضر` to roll for attendance.
6. Open the bot's private chat from the owner account and send `/panel` to configure the group.

For actual Telegram mutes, the group must be a **supergroup**, the bot must have `can_restrict_members`, and each affected player must have explicitly opted in with `/accept_mutes`. The real-mute toggle remains off until the owner enables it in the panel.

## Player commands

| Command | Purpose |
|---|---|
| `/join` | Join the game in a group |
| `/profile` | View XP, level, coins, skills, and offline income |
| `/daily` | Claim the daily reward |
| `/question` | Get the daily question |
| `/skills` | View skill levels and upgrade costs |
| `/upgrade economy` | Upgrade a skill (`study`/`intelligence`, `luck`, `business`, `resilience`, `escape`, `charisma` also work) |
| `/collect` | Collect capped offline income |
| `/leaderboard` | View the group leaderboard |
| `/challenge` | Reply to an enrolled player's message with `/challenge` to invite them to a friendly challenge |
| `/achievements` | View unlocked and locked achievements |
| `/title` | Equip an unlocked profile title |
| `/mute 30m` | Reply to a member's message to mute them for a custom duration (group admins only; supports `m`, `h`, `d`, up to 30 days) |
| `/unmute` | Reply to a restricted member's message to remove their mute (group admins only) |
| `/shop` | View items |
| `/buy energy` | Buy an item (see `/shop` for the full catalog) |
| `/inventory` | View your items |
| `/use energy` | Use an item |
| `/accept_mutes` | Explicitly opt in to real group mutes when enabled by the owner |
| `/revoke_mutes` | Withdraw consent to real group mutes |
| `/help` | Show help |
| `/panel` | Private owner-only control panel |

The leaderboard has inline category and pagination buttons. Mute commands work in Telegram supergroups; the bot and the invoking administrator both need the **Restrict members** permission.

## Owner controls

Only the single Telegram account configured by `OWNER_TELEGRAM_ID` can use owner functionality, and all owner actions require the owner's private chat with the bot.

The private `/panel` is per-group and controls:

- Game, attendance, daily rewards, questions, skills, achievements, streaks, inventory, titles, events, PvP, and leaderboards on/off
- Attendance success probability and reward multiplier
- Daily coins and XP, and offline-income cap
- Event frequency, duration, and rewards
- Skill maximum levels and upgrade price multiplier
- In-game lockout on/off and duration (5–30 minutes)
- Real group mute on/off and duration (1–10 minutes)

Additional private owner commands:

| Command | Purpose |
|---|---|
| `/adminstats` | View registered group, player, economy, PvP, and transaction totals |
| `/adjust group_id user_id coins_delta xp_delta` | Atomically adjust a player's coins and XP; negative values cannot create a negative balance |
| `/broadcast message` | Send an announcement to registered groups |

The owner ID check is performed for `/panel`, each owner callback, and every owner command. Keep `.env` private.

## Data and backups

Player information, group settings, rewards, achievements, event history, and transaction records are stored locally in `data/school_rpg.sqlite3`. Startup applies additive, repeatable SQLite migrations and preserves existing player balances and XP. Back up that file while the bot is stopped. Do not upload the database publicly; it contains Telegram user IDs and group activity data.

## Development checks

```bash
pip install -r requirements-dev.txt
python -m compileall -q .
pytest -q
```

## Current limitations / next milestones

Events start lazily when a player interacts with a group after the configured interval; the bot does not run a separate scheduler. Database backup/export and a web dashboard are not included. The bot should be run continuously on a trusted computer or server for reliable group availability.
