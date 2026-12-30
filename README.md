# Astra — Telegram Group RPG Bot

A Persian classroom-themed, group-only RPG bot built with Python and aiogram 3. This is an independent implementation written from scratch; it does not use or copy another bot's private source code.

**Version:** 0.3.0 — ranks, tags, points, expanded shop/skills, and owner god-mode

## Features

- Per-group player accounts, XP, levels, coins, profiles, and leaderboard
- **8 ranks** (`/rank`): from تازه‌وارد to افسانهٔ آسترا — each rank adds passive coin/XP bonuses to attendance, questions, challenges, and daily rewards
- **Points** (`/points`): attendance +2, correct question +5, challenge win +10 / loss +2, daily +3 — with a dedicated leaderboard category
- **Profile tags** (`/tag`): 8 collectible tags bought once in the shop (or granted by the owner) and equipped with inline buttons; shown on profiles and leaderboards
- `استاد حاضر` or `حاضر`: a configurable reward-or-punishment roll (50% by default), with skill bonuses and a five-minute cooldown (reduced by the focus skill and the alarm-clock item)
- Fifteen unlockable achievements with rewards and profile titles
- Daily rewards with consecutive-day streaks, best-streak tracking, and 7/14/30-day milestones
- Ten configurable group events with real effects: surprise exam, school holiday, exam day, break time, inspector, career day, sports day, art festival, science fair, and field trip. Natural events start on a random chance with randomized gaps (1–2× the configured frequency) so they do not fire predictably on every command.
- **Ten bounded, upgradeable skills**: economy, intelligence, luck, investment, resilience, escape, charisma, creativity (free-item chance during events), focus (shorter attendance cooldown + question XP), and networking (challenge XP for both sides)
- **60 daily questions** with educational explanations shown after answering, plus 20 classroom jokes at `/joke`
- Capped offline income collected with `/collect` (headphones item boosts it ×1.5)
- Friendly PvP challenges with acceptance, cooldowns, protected admins, and rankings
- **24 shop items** with an inline buy keyboard: instant XP food, timed XP/probability/income boosts, lottery tickets, protection passes/shields, VIP title, and tag items
- Paginated leaderboards for XP, level, coins, attendance, points, streaks, achievements, and PvP wins
- **Hints everywhere**: contextual next-step suggestions after joining, cooldowns, failed purchases, wrong answers, and more; `/tips` for quick strategy tips
- Admin-only `/mute` and `/unmute` commands for direct group moderation
- **Owner god-mode**: the owner bypasses every game restriction (no cooldowns, no lockouts, challenges anyone, plays even when features are disabled) and can run powerful commands in groups or private chat — see below
- Two configurable punishment paths: an in-game bot lockout, or an optional temporary Telegram group mute
- SQLite persistence and an audit log for punishment and owner actions

## Important permission and consent design

- Owner functionality is available **only** to the Telegram user ID in `OWNER_TELEGRAM_ID`. The settings panel and its callback buttons work in the owner's private chat; owner commands also work when the owner sends them in a group. Other members' attempts are silently ignored (message commands) or rejected (panel buttons).
- Real group mutes are **off by default**.
- Players must explicitly send `/accept_mutes` after the owner has enabled real mutes. They can withdraw consent at any time with `/revoke_mutes`. If the owner changes the real-mute duration or re-enables the feature, everyone must opt in again.
- A real mute can only target an enrolled player who consented, is not a group administrator/creator, and is not the bot owner. The bot checks that it is a Telegram supergroup administrator with `can_restrict_members` before applying the mute.
- The direct `/mute` and `/unmute` moderation commands are separate from game punishments: the invoker must be a group administrator with **Restrict members**, and the bot must also have that permission. These commands do not require player enrollment or game mute consent.
- Real mutes are temporary (1–10 minutes) and Telegram automatically expires the restriction. If Telegram refuses a mute and in-game lockout is enabled, the bot falls back to the in-game lockout instead.
- The bot does not need every administrator permission. Grant only **Restrict members** if you want the real-mute feature. For the rest of the game, add it as a group member or administrator according to your group's needs.
- Group administrators with **Restrict members** can reply to a user's message with `/mute 30m` (also accepts `2h` or `1d`, up to 30 days) or `/unmute`. These commands apply to Telegram group membership directly and do not require player enrollment or `/accept_mutes`.
- Challenges are score-based in-game contests. A target must accept before one can begin.

Telegram documents `restrictChatMember` as a supergroup operation requiring administrator rights and the appropriate restriction permission: <https://core.telegram.org/bots/api#restrictchatmember>.

## Quick start

### 1. Create the bot

1. Open Telegram's official `@BotFather` and create a bot with `/newbot`.
2. Copy the API token. Treat it like a password; do not post it in chat or commit it to Git.
3. Find your numeric Telegram user ID (for example via `@userinfobot`). This is used to lock the owner panel to your account.

### 2. Install

Requires **Python 3.11+**.

Windows (PowerShell):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Linux / macOS:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
$EDITOR .env
```

Edit `.env`:

```dotenv
BOT_TOKEN=replace_with_botfather_token
OWNER_TELEGRAM_ID=your_numeric_telegram_user_id
DATABASE_PATH=./data/astra.sqlite3
LOG_LEVEL=INFO
```

Startup rejects unfilled template values and invalid tokens/owner IDs, so the bot will refuse to run until you provide real values. `.env` is ignored by Git; never commit it.

Then start it:

```bash
python run.py
```

The bot uses **long polling** only — no public webhook or inbound HTTP port is required.

### 3. Add it to your group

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
| `/upgrade economy` | Upgrade a skill (`study`/`intelligence`, `luck`, `business`, `resilience`, `escape`, `charisma`, `creativity`, `focus`, `networking` — Persian names also work) |
| `/collect` | Collect capped offline income |
| `/leaderboard` | View the group leaderboard (XP, level, coins, attendance, points, streaks, achievements, PvP) |
| `/rank` | View your rank, its perks, and the full rank ladder |
| `/points` | View your points and how each activity earns them |
| `/tag` | View and equip your profile tags with buttons |
| `/joke` | Get a random classroom joke |
| `/tips` | Quick tips to progress faster |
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

The leaderboard has inline category and pagination buttons. Mute commands work in Telegram supergroups; the bot and the invoking administrator both need the **Restrict members** permission.

## Owner controls

Only the single Telegram account configured by `OWNER_TELEGRAM_ID` can use owner functionality. The owner has **unrestricted access**: every game restriction is bypassed for the owner account (cooldowns, lockouts, feature toggles, challenge targeting), and owner commands work both in the owner's private chat and in groups.

The `/panel` (private chat) is per-group and controls:

- Game, attendance, daily rewards, questions, skills, achievements, streaks, inventory, titles, events, PvP, and leaderboards on/off
- Attendance success probability and reward multiplier
- Daily coins and XP, and offline-income cap
- Event frequency, start chance, duration, and rewards
- Skill maximum levels and upgrade price multiplier
- In-game lockout on/off and duration (5–30 minutes)
- Real group mute on/off and duration (1–10 minutes)

Owner commands (`/ownerhelp` shows the full reference in-chat):

| Command | Purpose |
|---|---|
| `/adminstats` | View registered group, player, economy, PvP, and transaction totals |
| `/adjust group_id user_id coins_delta xp_delta` | Atomically adjust a player's coins and XP; negative values cannot create a negative balance |
| `/broadcast message` | Send an announcement to registered groups |
| `/give [user_id] coins [xp]` | Give (or remove) coins/XP; in groups, reply to the target instead of passing an ID |
| `/setpoints [user_id] N` | Set a player's points |
| `/setskill [user_id] skill 0-10` | Set any skill level directly |
| `/grant [user_id] tag\\|all` | Grant profile tags for free |
| `/unlock [user_id] achievement\\|all` | Unlock achievements |
| `/giveitem [user_id] item [count]` | Add items to a player's inventory |
| `/resetcooldown [user_id\\|all]` | Clear cooldowns and in-game lockouts |
| `/forceevent event_key [minutes]` | Start any group event immediately |
| `/setsetting key value` | Change any group setting from a command |

In groups, player-targeting commands accept a reply to the target's message or an explicit user ID. In private chat, prefix the group ID (and user ID where applicable). Every owner action is written to the audit log. The owner ID check is performed for `/panel`, each owner callback, and every owner command. Keep `.env` private.

## Data, backups, and upgrading from the old database name

Player information, group settings, rewards, achievements, event history, and transaction records are stored locally in `data/astra.sqlite3`. Startup applies additive, repeatable SQLite migrations and preserves existing player balances and XP. Back up that file while the bot is stopped. Do not upload the database publicly; it contains Telegram user IDs and group activity data.

If you are upgrading from an earlier local checkout that used `data/school_rpg.sqlite3`, your existing data is **not deleted**. Either:

1. Rename `data/school_rpg.sqlite3` to `data/astra.sqlite3` (along with any `-wal`/`-shm` files while the bot is stopped), or
2. Keep the old filename and set `DATABASE_PATH=./data/school_rpg.sqlite3` in `.env`.

Both options keep all existing players, settings, and balances.

## Development checks

```bash
pip install -r requirements-dev.txt
python -m compileall -q bot tests run.py
python -m ruff check .
python -m pytest -q
```

## Run temporarily with GitHub Actions

Start the **Run Astra bot** workflow on demand from the repository's **Actions** tab. Before the first run, add `BOT_TOKEN` and `OWNER_TELEGRAM_ID` as repository Actions secrets. Choose 1, 5, or 10 minutes; the default is 10. The bot uses the runner's temporary filesystem, so its SQLite database is discarded when the job ends. This is for short runs, not continuous hosting.

## Collaboration

See [CONTRIBUTING.md](CONTRIBUTING.md) for the branch and pull-request workflow. In short: `main` is stable, `dev` is the integration branch, and work happens on short-lived `feature/`, `fix/`, or `chore/` branches targeting `dev`. Before pushing, pull the latest `dev` and resolve conflicts locally; CI runs compile, Ruff, and pytest on pushes and pull requests.

For security issues, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Current limitations / next milestones

Events start lazily when a player interacts with a group after the configured interval; the bot does not run a separate scheduler. Database backup/export and a web dashboard are not included. The bot should be run continuously on a trusted computer or server for reliable group availability.
