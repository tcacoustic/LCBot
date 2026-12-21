"""Keeps the Telegram bot token, and every other secret, out of everything this process prints.

Every Bot API URL carries the bot token (https://api.telegram.org/bot<id>:<secret>/<method>).
Store Visit App and Promotchi SG leaked theirs to Railway in Nov-Dec 2026 by printing a failed
request's error, whose message was that URL, through a line nobody had thought to wrap. So
instead of guarding call sites, this wraps sys.stdout and sys.stderr, which print(), every
logging handler made after it and Python's own crash traceback all write to, and masks anything
token-shaped. Matched by SHAPE: it never reads the token. The bot id stays.

Every other secret is matched by VALUE: a webhook secret, a key or a password has no shape (the
Store Visit App printed its webhook secret on 11 Dec 2026). install() reads the values of the
environment variables whose names say they are secret (TOKEN, SECRET, KEY, PASSWORD, ...) and
masks each one wherever it appears, as <redacted:NAME>. Values sit in memory only.

Call install() first, before logging is configured: a handler keeps the stream it was made with.
"""
from __future__ import annotations

import os
import re
import sys
from urllib.parse import quote

# <bot id>:<secret>, the colon also URL-encoded.
_BOT_TOKEN = re.compile(r"(\d{5,})(?::|%3A)[A-Za-z0-9_-]{20,}", re.IGNORECASE)
_WHOLE_TOKEN = re.compile(r"\d{5,}:[A-Za-z0-9_-]{20,}")
# Environment variable names whose values are treated as secret.
_SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|KEY|SEED|CREDENTIAL|HEADERS|DSN|COOKIE|SALT|PRIVATE", re.IGNORECASE)
# Names that match but hold a location, not a secret (SERVICE_TOKEN_VOLUME_PATH).
_NOT_SECRET_NAME = re.compile(r"_(PATH|FILE|DIR)$", re.IGNORECASE)
# Shorter values are too likely to appear in ordinary text to mask safely.
_MIN_SECRET_LENGTH = 8
REDACTED = "<redacted>"

# Secret values to mask, longest first, each with the label that replaces it.
_secrets: list[tuple[str, str]] = []


def add_secret(value, name: str = "secret") -> None:
    """Masks this value from now on, as <redacted:name>. Values under 8 characters are ignored."""
    v = (value or "").strip()
    if len(v) < _MIN_SECRET_LENGTH:
        return
    if _WHOLE_TOKEN.fullmatch(v):
        return  # a whole bot token is left to the shape match, which keeps the bot id
    label = f"<redacted:{name}>"
    for form in dict.fromkeys([v, quote(v, safe="")]):
        if all(s != form for s, _ in _secrets):
            _secrets.append((form, label))
    _secrets.sort(key=lambda s: len(s[0]), reverse=True)


def add_secrets_from_env(env) -> None:
    """Registers the value of every environment variable whose name says it is secret."""
    for name, value in env.items():
        if _SECRET_NAME.search(name) and not _NOT_SECRET_NAME.search(name):
            add_secret(value, name)


def clear_secrets() -> None:
    """Forgets every registered secret. For tests."""
    _secrets.clear()


def scrub(text: str) -> str:
    """Masks registered secrets by value, then bot tokens by shape (keeping the bot id)."""
    for value, label in _secrets:
        if value in text:
            text = text.replace(value, label)
    return _BOT_TOKEN.sub(lambda m: f"{m.group(1)}:{REDACTED}", text)


class _Guarded:
    """A text stream that scrubs what is written and passes everything else through."""

    def __init__(self, inner):
        self._inner = inner

    def write(self, s):
        return self._inner.write(scrub(s) if isinstance(s, str) else s)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def install() -> None:
    """Registers secrets from the environment and guards sys.stdout and sys.stderr. Safe to call twice."""
    add_secrets_from_env(os.environ)
    if not isinstance(sys.stdout, _Guarded):
        sys.stdout = _Guarded(sys.stdout)
    if not isinstance(sys.stderr, _Guarded):
        sys.stderr = _Guarded(sys.stderr)
