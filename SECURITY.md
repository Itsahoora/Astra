# Security Policy

## Supported versions

This project is currently maintained on the latest `main`/`dev` code. Security fixes are applied to current branches; older snapshots may not receive patches.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for a security vulnerability.

Instead, report it privately to the repository maintainer/owner with:

- A clear description of the issue and potential impact.
- Steps to reproduce (proof of concept if safe).
- Affected files/components.
- Any suggested fix or mitigation.

If private maintainer contact is not available, open a minimal issue asking for a private reporting channel **without** disclosing exploit details.

## What to include / avoid

- Do include: affected version/commit, reproduction steps, logs with secrets removed.
- Do not include: real bot tokens, `.env` contents, private chat logs, or personal user data.

## Security notes for this project

- Keep `BOT_TOKEN` and `.env` private (never commit them).
- Rotate the bot token immediately if it is exposed.
- Run the bot with least-privilege Telegram permissions (only grant admin rights needed for moderation features).
- Real group-mute/moderation actions should be tested in a controlled test group, not with real users.
- SQLite data in `data/` may contain Telegram IDs and group activity; treat it as sensitive.
