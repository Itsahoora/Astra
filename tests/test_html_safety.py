"""Guards against Telegram HTML parse errors (unsupported tags like <دستور>)."""

from html.parser import HTMLParser

from bot.handlers.owner import OWNER_HELP_TEXT
from bot.help import (
    HELP_CATEGORIES,
    HELP_ENTRIES,
    get_command_help,
    get_contextual_help,
    get_help_text,
    get_quick_tips,
)

ALLOWED_TAGS = {
    "b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "code", "pre",
    "a", "span", "tg-spoiler", "tg-emoji", "blockquote", "br",
}


class TelegramHTMLValidator(HTMLParser):
    """Mimics Telegram's strict entity parser: only known tags, proper nesting."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag not in ALLOWED_TAGS:
            self.errors.append(f"unsupported start tag <{tag}>")
            return
        if tag != "br":
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag not in ALLOWED_TAGS:
            self.errors.append(f"unsupported end tag </{tag}>")
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatched end tag </{tag}> (open: {self.stack})")
            return
        self.stack.pop()


def assert_valid_telegram_html(text: str, label: str) -> None:
    validator = TelegramHTMLValidator()
    validator.feed(text)
    validator.close()
    assert not validator.errors, f"{label}: {validator.errors}"
    assert not validator.stack, f"{label}: unclosed tags {validator.stack}"


def test_all_help_texts_are_valid_telegram_html() -> None:
    assert_valid_telegram_html(get_help_text(), "full help")
    for category in HELP_CATEGORIES:
        assert_valid_telegram_html(get_help_text(category), f"category {category}")
    assert_valid_telegram_html(get_quick_tips(), "quick tips")
    assert_valid_telegram_html(OWNER_HELP_TEXT, "owner help")


def test_command_help_is_valid_telegram_html() -> None:
    for entry in HELP_ENTRIES:
        text = get_command_help(entry.command)
        assert text is not None
        assert_valid_telegram_html(text, f"/{entry.command}")


def test_contextual_help_is_valid_telegram_html() -> None:
    contexts = ["new_player", "attendance", "daily", "question", "skills", "shop", "challenge", "events"]
    for context in contexts:
        assert_valid_telegram_html(get_contextual_help(context), f"context {context}")


def test_persian_placeholders_are_escaped_not_tags() -> None:
    text = get_help_text()
    assert "<دستور>" not in text
    assert "&lt;دستور&gt;" in text
    upgrade_help = get_command_help("upgrade")
    assert upgrade_help is not None
    assert "<نام_مهارت>" not in upgrade_help
    assert "&lt;نام_مهارت&gt;" in upgrade_help
