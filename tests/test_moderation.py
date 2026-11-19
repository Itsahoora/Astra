from datetime import timedelta

import pytest

from bot.handlers.group import parse_mute_duration


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("30", timedelta(minutes=30)),
        ("30m", timedelta(minutes=30)),
        ("2h", timedelta(hours=2)),
        ("1d", timedelta(days=1)),
        ("30d", timedelta(days=30)),
    ],
)
def test_parse_mute_duration(value, expected):
    assert parse_mute_duration(value) == expected


@pytest.mark.parametrize(
    "value",
    [None, "", "0", "31d", "1w", "1h extra", "-2m", "999999999999999999999999999d"],
)
def test_reject_invalid_or_too_long_mute_duration(value):
    assert parse_mute_duration(value) is None
