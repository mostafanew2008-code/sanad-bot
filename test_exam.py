"""امتحانات: قراءة الأسئلة، اللينك المؤقت، صفحة الطالب، والتسليم.

أوفلاين بالكامل: قاعدة بيانات مؤقتة، وسيرفر محلي على 127.0.0.1.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import urllib.parse
import asyncio
import io
import urllib.parse

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ["SANAD_PUBLIC_URL"] = "https://sand.example"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402

bot.init(tempfile.mkdtemp())
OWNER = 910000555

# ------------------------------------------------------------ 1) قراءة الأسئلة
qs = bot.exam_parse_questions(
    "عاصمة مصر؟ | *القاهرة | اسكندرية\n"
    "  2 + 2 = ؟ | 3 | *4\n"
    "اشرح الفرق بين الحرارة والضغط\n"
    "\n")
assert len(qs) == 3, qs
assert qs[0]["options"] == ["القاهرة", "اسكندرية"] and qs[0]["correct"] == 0, qs[0]
assert qs[1]["correct"] == 1, qs[1]
assert qs[2]["options"] == [] and qs[2]["correct"] is None, qs[2]
assert len(bot.exam_parse_questions("سطر\n" * 200)) == bot.EXAM_MAX_QUESTIONS

# ------------------------------------------------------------ 2) اللينك المؤقت
eid = bot.exam_create(OWNER, "امتحان تجربة", qs)
token = bot.exam_open(eid, 24)
assert token and len(token) > 20
exam = bot.exam_by_token(token)
assert exam and exam["id"] == eid and len(exam["questions"]) == 3
assert bot.exam_by_token("nope") is None
assert bot.exam_is_open(exam)[0] is True
assert bot.exam_public_base() == "https://sand.example"

# التوكن بيتخزن hash بس — مش باين في الداتابيز
with bot._lock:
    stored = bot._db().execute("SELECT token_hash FROM exams WHERE id=?", (eid,)).fetchone()[0]
assert stored and token not in stored and len(stored) == 64, stored

# ------------------------------------------------------------ 3) صفحة الطالب
class FakeHandler(bot._HealthHandler):
    """بيمشي نفس كود المسارات من غير سوكيت (الفحص بيقفل الشبكة)."""

    def __init__(self, path: str, body: bytes = b"", headers: dict | None = None) -> None:
        self.path = path
        self.headers = headers or {"Content-Length": str(len(body))}
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.client_address = ("127.0.0.1", 4242)
        self.status = None
        self.sent_headers: list[tuple[str, str]] = []

    def send_response(self, code, message=None):  # noqa: D102
        self.status = code

    def send_header(self, key, value):  # noqa: D102
        self.sent_headers.append((key, value))

    def end_headers(self):  # noqa: D102
        pass

    def log_message(self, *args):  # noqa: D102
        pass


page_handler = FakeHandler(f"/e/{token}")
page_handler.do_GET()
page = page_handler.wfile.getvalue().decode()
assert page_handler.status == 200, page_handler.status
assert "<form" in page and "dir='rtl'" in page, page[:200]
assert "name='q0'" in page and "<textarea" in page and "q2" in page
assert "<script" not in page.lower()
assert ("X-Robots-Tag", "noindex, nofollow") in page_handler.sent_headers

body = urllib.parse.urlencode({"q0": "0", "q1": "1", "q2": "الحرارة درجة والضغط قوة"}).encode()
post_handler = FakeHandler(f"/e/{token}", body=body)
post_handler.do_POST()
assert post_handler.status == 200, post_handler.status

attempts = bot.exam_attempts(eid)
assert len(attempts) == 1, attempts
assert attempts[0]["answers"]["q0"] == "0" and attempts[0]["answers"]["q2"].startswith("الحرارة")

bad = FakeHandler("/e/wrong")
bad.do_GET()
assert bad.status == 404, bad.status
empty = FakeHandler(f"/e/{token}", body=b"")
empty.do_POST()
assert empty.status == 400, empty.status

# بعد القفل: الصفحة والتسليم مرفوضين
with bot._lock:
    bot._db().execute("UPDATE exams SET closed=1, token_hash=NULL WHERE id=?", (eid,))
    bot._db().commit()
closed_get = FakeHandler(f"/e/{token}")
closed_get.do_GET()
assert closed_get.status in (404, 410), closed_get.status
closed_post = FakeHandler(f"/e/{token}", body=b"q0=1")
closed_post.do_POST()
assert closed_post.status in (404, 410), closed_post.status

# ------------------------------------------------------------ 4) عنوان الموقع
# اللينك بيتبني من SANAD_PUBLIC_URL اللي البوت شايفه، مش من دومين متثبت في الكود
import live_feature_check as harness  # noqa: E402

os.environ["SANAD_PUBLIC_URL"] = "https://sand.example"
assert bot.exam_public_base() == "https://sand.example"
os.environ["SANAD_PUBLIC_URL"] = "sand.example"
assert bot.exam_public_base() == "https://sand.example"
os.environ.pop("SANAD_PUBLIC_URL", None)
os.environ["RENDER_EXTERNAL_URL"] = "https://sand.onrender.com"
assert bot.exam_public_base() == "https://sand.onrender.com"
os.environ.pop("RENDER_EXTERNAL_URL", None)
assert bot.exam_public_base() == ""


async def _open_flow() -> str:
    os.environ["SANAD_PUBLIC_URL"] = "https://real-host.example"
    # استيراد الهارنس بيعمل init لقاعدة جديدة، فالامتحان بيتعمل بعديه
    bot.exam_create(OWNER, "امتحان العنوان", bot.exam_parse_questions("سؤال؟ | *أ | ب"))
    base = bot.exam_public_base()
    app = harness.App()
    ctx = harness.Ctx(app)
    ctx.args = ["open"]
    upd = harness.Upd(OWNER, "/exam open")
    await bot.cmd_exam(upd, ctx)
    return base, " ".join(upd.effective_message.sent)


base, reply = asyncio.run(_open_flow())
assert base == "https://real-host.example", base
assert f"{base}/e/" in reply, reply
os.environ.pop("SANAD_PUBLIC_URL", None)

print("PASS: الامتحانات — أسئلة، لينك مؤقت، صفحة عربي، تسليم، وقفل")
