"""Which handler gets a callback button, as bot.py wires them. handover.py and onsite.py are both
star-imported into bot.py, so two functions with one name would leave only the later one: the
store chat's sc:h / sc:n buttons must reach handover's handler, and the FS store picker's vz:
buttons onsite's. No database needed.

Run: python -m unittest tests.test_store_chat_pick  (with requirements.txt installed)
"""
import asyncio
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Harmless config, the same values tests/botcode.py uses: core.py reads it at import.
for k, v in {"BOT_TOKEN": "1:test", "GROUP_CHAT_ID": "-100", "DB_SCHEMA": "lc_bot_dev",
             "SUPABASE_URL": "http://unused.invalid", "SUPABASE_PUBLISHABLE_KEY": "unused",
             "SERVICE_TOKEN_VOLUME_PATH": os.path.join(tempfile.mkdtemp(), "token.json"),
             "SERVICE_TOKEN_SEED": "unused", "ADMIN_IDS": "990000099"}.items():
    os.environ.setdefault(k, v)

try:
    import bot
    import handover
    import onsite
    from telegram.ext import CallbackQueryHandler
except ImportError:  # python-telegram-bot not installed
    bot = None

CASE = "1a2b3c4d-0000-4000-8000-000000000003"   # made up, shaped like a warehouse id


class FakeApp:
    """Stands in for telegram.ext.Application: records what main() registers, runs nothing."""

    def __init__(self):
        self.handlers = []

    def add_handler(self, handler, *a, **kw):
        self.handlers.append(handler)

    def run_polling(self, *a, **kw):
        pass


class FakeBuilder:
    """Application.builder(): every chained setting returns the builder; build() the FakeApp."""

    def __init__(self):
        self.app = FakeApp()

    def __getattr__(self, name):
        return (lambda *a, **kw: self.app) if name == "build" else (lambda *a, **kw: self)


class Query:
    def __init__(self, data, uid):
        self.data = data
        self.from_user = SimpleNamespace(id=uid)
        self.answers = []

    async def answer(self, text=None, **kw):
        self.answers.append(text)


@unittest.skipIf(bot is None, "needs the bot's packages (requirements.txt)")
class StoreChatPickTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builder = FakeBuilder()
        with mock.patch.object(bot, "Application", SimpleNamespace(builder=lambda: builder)):
            bot.main()
        app = builder.app
        cls.handlers = [h for h in app.handlers if isinstance(h, CallbackQueryHandler)]

    def handler_for(self, data):
        hits = [h.callback for h in self.handlers if h.pattern.match(data)]
        self.assertEqual(len(hits), 1, f"{data} should match exactly one handler")
        return hits[0]

    def test_buttons_reach_their_own_modules_handler(self):
        for action in ("h", "n"):
            cb = self.handler_for(f"sc:{action}:{CASE}")
            self.assertEqual(cb.__module__, "handover", f"sc:{action} went to {cb.__module__}")
        self.assertEqual(self.handler_for("vz:fs:990000001:SGSTORE").__module__, "onsite")

    def test_store_chat_tap_is_answered_not_crashed(self):
        cb = self.handler_for(f"sc:h:{CASE}")
        query = Query(f"sc:h:{CASE}", 990000001)
        with mock.patch.object(handover, "online_view", return_value=False):
            asyncio.run(cb(SimpleNamespace(callback_query=query), SimpleNamespace()))
        self.assertEqual(query.answers, ["This is for the platform managers."])


if __name__ == "__main__":
    unittest.main()
