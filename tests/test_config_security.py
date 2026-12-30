"""Guards for startup configuration validation and secret-safe error handling."""

import asyncio
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from bot.config import load_settings
from bot.handlers.group import _last_command_at, is_rate_limited
from bot.main import OwnerContextMiddleware, SecretRedactingFilter, make_error_handler

VALID_TOKEN = "123456789:" + "A" * 35


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", VALID_TOKEN)
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "42")
    monkeypatch.setenv("OWNER_TELEGRAM_IDS", "")
    monkeypatch.setenv("DATABASE_PATH", "./data/test.sqlite3")
    monkeypatch.setenv("LOG_LEVEL", "INFO")


def test_load_settings_accepts_valid_configuration():
    settings = load_settings()
    assert settings.bot_token == VALID_TOKEN
    assert settings.owner_id == 42
    assert settings.owner_ids == frozenset({42})
    assert settings.log_level == "INFO"
    assert settings.database_path == Path("data/test.sqlite3")


@pytest.mark.parametrize(
    "token",
    ["", "replace_with_botfather_token", "replace_me", "your_bot_token", "12345:short", "not-a-token"],
)
def test_load_settings_rejects_missing_or_placeholder_token(monkeypatch, token):
    monkeypatch.setenv("BOT_TOKEN", token)
    with pytest.raises(RuntimeError, match="BOT_TOKEN"):
        load_settings()


@pytest.mark.parametrize("owner_id", ["", "0", "-5", "your_numeric_telegram_user_id", "abc"])
def test_load_settings_rejects_invalid_owner_id(monkeypatch, owner_id):
    monkeypatch.setenv("OWNER_TELEGRAM_ID", owner_id)
    with pytest.raises(RuntimeError, match="OWNER_TELEGRAM_ID"):
        load_settings()


def test_load_settings_rejects_invalid_log_level(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "LOUD")
    with pytest.raises(RuntimeError, match="LOG_LEVEL"):
        load_settings()


def test_load_settings_collects_multiple_owner_ids(monkeypatch):
    monkeypatch.setenv("OWNER_TELEGRAM_IDS", "42, 99")
    settings = load_settings()
    assert settings.owner_id == 42
    assert settings.owner_ids == frozenset({42, 99})


@pytest.mark.parametrize("raw", ["your_numeric_telegram_user_id", "42,abc", "0,99", "-1"])
def test_load_settings_rejects_invalid_extra_owner_ids(monkeypatch, raw):
    monkeypatch.setenv("OWNER_TELEGRAM_IDS", raw)
    with pytest.raises(RuntimeError, match="OWNER_TELEGRAM_IDS"):
        load_settings()


def test_owner_context_middleware_marks_every_configured_owner():
    async def scenario():
        middleware = OwnerContextMiddleware(frozenset({42, 99}))
        seen: list[int] = []

        async def handler(event, data):
            seen.append(data["owner_id"])

        for user_id in (42, 99, 7, None):
            sender = SimpleNamespace(id=user_id) if user_id else None
            event = SimpleNamespace(event=SimpleNamespace(from_user=sender))
            await middleware(handler, event, {})

        return seen

    assert asyncio.run(scenario()) == [42, 99, -1, -1]


def test_secret_redacting_filter_scrubs_token_from_all_record_fields():
    redactor = SecretRedactingFilter(VALID_TOKEN)
    record = logging.LogRecord(
        "bot", logging.ERROR, __file__, 1, "failed with %s", (f"error: {VALID_TOKEN}",), None
    )
    assert redactor.filter(record)
    assert VALID_TOKEN not in str(record.msg)
    assert VALID_TOKEN not in str(record.args)
    assert "[REDACTED]" in str(record.args)


def test_error_handler_does_not_expose_credentials(caplog):
    async def scenario():
        handler = make_error_handler(VALID_TOKEN)
        event = SimpleNamespace(
            event=SimpleNamespace(),
            exception=RuntimeError(f"request to https://api.telegram.org/bot{VALID_TOKEN}/getMe failed"),
        )
        await handler(event)

    with caplog.at_level(logging.ERROR, logger="bot.main"):
        asyncio.run(scenario())
    assert VALID_TOKEN not in caplog.text
    assert "[REDACTED]" in caplog.text


def test_rate_limiter_throttles_repeated_commands():
    _last_command_at.clear()
    assert is_rate_limited(-100, 7, "joke", window=10.0) is False
    assert is_rate_limited(-100, 7, "joke", window=10.0) is True
    assert is_rate_limited(-100, 8, "joke", window=10.0) is False
    assert is_rate_limited(-100, 7, "profile", window=10.0) is False
    _last_command_at.clear()
