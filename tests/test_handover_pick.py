"""The closing handover's case picker (on_handover_pick in handover.py): each case button carries
the case's warehouse id, a uuid string, and a tap ticks or unticks it. No database needed.

Run: python -m unittest tests.test_handover_pick  (with requirements.txt installed)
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
    import handover
except ImportError:  # python-telegram-bot not installed
    handover = None

# Made-up case ids, shaped like the warehouse's.
CASE_A = "1a2b3c4d-0000-4000-8000-000000000001"
CASE_B = "1a2b3c4d-0000-4000-8000-000000000002"


class Query:
    def __init__(self, data):
        self.data = data
        self.answers, self.edits = [], []

    async def answer(self, *a, **kw):
        self.answers.append(a)

    async def edit_message_text(self, text, **kw):
        self.edits.append(text)


@unittest.skipIf(handover is None, "needs the bot's packages (requirements.txt)")
class HandoverPickTest(unittest.TestCase):
    def tap(self, user_data, case_id):
        query = Query(f"hk:{case_id}")
        update = SimpleNamespace(callback_query=query)
        context = SimpleNamespace(user_data=user_data)
        with mock.patch.object(handover, "open_cases", return_value=[]), \
                mock.patch.object(handover, "case_picker", return_value=None):
            state = asyncio.run(handover.on_handover_pick(update, context))
        return state, query

    def test_tapping_a_uuid_case_ticks_and_unticks_it(self):
        user_data = {"ho_keep": {CASE_A}}
        state, query = self.tap(user_data, CASE_B)
        self.assertEqual(state, handover.HO_PICK)
        self.assertEqual(user_data["ho_keep"], {CASE_A, CASE_B})
        self.assertEqual(len(query.edits), 1)          # the picker redraws

        self.tap(user_data, CASE_A)
        self.assertEqual(user_data["ho_keep"], {CASE_B})


if __name__ == "__main__":
    unittest.main()
