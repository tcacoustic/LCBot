"""Keeps the Telegram bot token out of everything this process prints.

Every Bot API URL carries the bot token (https://api.telegram.org/bot<id>:<secret>/<method>).
Store Visit App and Promotchi SG leaked theirs to Railway in Nov-Dec 2026 by printing a failed
request's error, whose message was that URL, through a line nobody had thought to wrap. So
instead of guarding call sites, this wraps sys.stdout and sys.stderr, which print(), every
logging handler made after it and Python's own crash traceback all write to, and masks anything
token-shaped. Matched by SHAPE: it never reads the token. The bot id stays.

Call install() first, before logging is configured: a handler keeps the stream it was made with.
"""
from __future__ import annotations

import re
import sys

# <bot id>:<secret>, the colon also URL-encoded.
_BOT_TOKEN = re.compile(r"(\d{5,})(?::|%3A)[A-Za-z0-9_-]{20,}", re.IGNORECASE)
REDACTED = "<redacted>"


def scrub(text: str) -> str:
    """Replaces every token-shaped string, keeping the bot id."""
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
    """Guards sys.stdout and sys.stderr. Safe to call twice."""
    if not isinstance(sys.stdout, _Guarded):
        sys.stdout = _Guarded(sys.stdout)
    if not isinstance(sys.stderr, _Guarded):
        sys.stderr = _Guarded(sys.stderr)
