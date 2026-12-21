"""Railway prints whatever the bot writes, so the guard must hold for print(), logging and a
crash, not only the call sites someone remembered to wrap."""
import io
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import log_guard  # noqa: E402

# Fake, shaped like a real one: <bot id>:<35 characters>.
SECRET = "AAFakeTokenForLogGuardTestsOnly_x1y"
FAKE_TOKEN = f"1234567890:{SECRET}"
# Fake, and with no shape to match: only its value can find it.
WEBHOOK = "fake-webhook-secret-for-log-guard-tests"

# Prints a webhook secret the way the Store Visit App did on 11 Dec, then a Bot API URL every way
# the bot prints things, then crashes with it.
FIXTURE = """
import sys
sys.path.insert(0, {root!r})
if sys.argv[2] == "guard":
    import log_guard
    log_guard.install()
import logging
logging.basicConfig(level=logging.INFO)
import os
print("Webhook set to https://example.test/webhook/" + os.environ["TELEGRAM_WEBHOOK_SECRET"])
logging.getLogger("telegram").error("setWebhook failed: %s", {{"secret_token": os.environ["TELEGRAM_WEBHOOK_SECRET"]}})
url = "https://api.telegram.org/bot" + sys.argv[1] + "/sendMessage"
print("[send]", url)
logging.getLogger("telegram").error("request failed: %s", url)
try:
    raise ConnectionError("request to " + url + " failed")
except ConnectionError:
    logging.getLogger("telegram").exception("with traceback")
raise ConnectionError("request to " + url + " failed")  # uncaught, as a crash
"""


def run(mode: str):
    env = {**os.environ, "TELEGRAM_WEBHOOK_SECRET": WEBHOOK, "BOT_TOKEN": FAKE_TOKEN}
    r = subprocess.run([sys.executable, "-c", FIXTURE.format(root=ROOT), FAKE_TOKEN, mode],
                       capture_output=True, text=True, timeout=30, env=env)
    return r.returncode, r.stdout + r.stderr


class LogGuardTest(unittest.TestCase):
    def test_without_the_guard_the_token_is_printed(self):
        _, out = run("none")
        self.assertIn(SECRET, out, "the fixture reproduces the leak")
        self.assertIn(WEBHOOK, out, "and the webhook secret leak")

    def test_with_the_guard_nothing_printed_carries_the_token(self):
        code, out = run("guard")
        self.assertNotIn(SECRET, out, out.replace(SECRET, "<SECRET>"))
        self.assertNotIn(WEBHOOK, out, out.replace(WEBHOOK, "<WEBHOOK>"))
        self.assertIn("1234567890:<redacted>", out, "the bot id stays")
        self.assertIn("/webhook/<redacted:TELEGRAM_WEBHOOK_SECRET>", out, "the mask says which secret")
        self.assertIn("Traceback", out, "the crash is still printed")
        self.assertEqual(code, 1, "and still exits 1")

    def test_scrub(self):
        self.assertEqual(log_guard.scrub(f"bot{FAKE_TOKEN}/x"), "bot1234567890:<redacted>/x")
        self.assertEqual(log_guard.scrub(f"bot1234567890%3A{SECRET}"), "bot1234567890:<redacted>")
        self.assertEqual(log_guard.scrub("12:30 nothing here"), "12:30 nothing here")

    def test_secrets_by_env_name_and_value(self):
        self.addCleanup(log_guard.clear_secrets)
        log_guard.add_secrets_from_env({"GOOGLE_PRIVATE_KEY": "fake/key+value", "DB_PASSWORD": "short",
                                        "PORT": "30000000", "TOKEN_FILE": "/data/token.json"})
        log_guard.add_secret("made-in-code-secret", "derived")
        self.assertEqual(log_guard.scrub("k=fake/key+value"), "k=<redacted:GOOGLE_PRIVATE_KEY>")
        self.assertEqual(log_guard.scrub("q=fake%2Fkey%2Bvalue"), "q=<redacted:GOOGLE_PRIVATE_KEY>")
        self.assertEqual(log_guard.scrub("pw short, port 30000000, /data/token.json"),
                         "pw short, port 30000000, /data/token.json")
        self.assertEqual(log_guard.scrub("x made-in-code-secret"), "x <redacted:derived>")

    def test_guarded_stream_passes_other_calls_through(self):
        inner = io.StringIO()
        g = log_guard._Guarded(inner)
        g.write(f"x {FAKE_TOKEN}\n")
        g.writelines(["a\n", f"{FAKE_TOKEN}\n"])
        g.flush()
        self.assertEqual(inner.getvalue(), "x 1234567890:<redacted>\na\n1234567890:<redacted>\n")
        self.assertEqual(g.getvalue(), inner.getvalue())


if __name__ == "__main__":
    unittest.main()
