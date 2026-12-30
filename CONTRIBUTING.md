# Contributing to Astra

Thanks for helping improve Astra. This guide is meant to keep collaboration simple for a small team.

## Ground rules

- Keep changes focused and easy to review.
- Do not commit secrets (`.env`, bot tokens, real user IDs in examples beyond placeholders).
- Do not commit local runtime data (`data/`, SQLite databases, logs).
- Preserve existing game behavior unless the change is intentional and documented.
- Prefer small pull requests over large mixed refactors.

## Local setup

1. Install Python 3.11+.
2. Create and activate a virtual environment.
3. Install dependencies:
   - `pip install -r requirements-dev.txt`
4. Copy `.env.example` to `.env` and fill in your own local values.
5. Run the bot locally:
   - `python run.py`

Use a separate test bot/token and a test Telegram group for development. Do not test against real users.

## Branch strategy

- `main` — stable, review-ready code.
- `dev` — integration branch for ongoing work.
- `feature/<short-name>` — new features.
- `fix/<short-name>` — bug fixes.
- `chore/<short-name>` — docs/tooling/maintenance.

Recommended flow:

1. Pull latest `dev`.
2. Create a feature/fix branch from `dev`.
3. Make changes and run checks locally.
4. Open a pull request into `dev`.
5. After review/testing, merge `dev` into `main` for a stable release point.

## Development workflow

Before opening a PR, run:

```bash
python -m compileall -q bot tests run.py
ruff check .
pytest -q
```

If a check cannot run in your environment, note it clearly in the PR.

## Pull requests

Please include:

- What changed and why.
- Any config/env changes (`.env.example` / README updates if needed).
- How you tested (commands run, manual test steps).
- Screenshots/log excerpts only when useful (redact secrets and private IDs).

Keep PRs reviewable:

- One concern per PR when possible.
- Update or add tests for bug fixes and gameplay logic changes.
- Avoid unrelated formatting-only churn.

## Coding notes

- Python style is enforced with Ruff (see `pyproject.toml`).
- Keep user-facing Persian text consistent with the existing bot tone.
- Validate and sanitize user-controlled input.
- Never hardcode credentials; use environment variables via `bot/config.py`.
- Be careful with Telegram permissions/moderation features; prefer safe defaults.

## Reporting issues

Use GitHub Issues with clear reproduction steps, expected behavior, and actual behavior.
For security issues, follow `SECURITY.md` instead of opening a public issue.
