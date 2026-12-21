"""منيو التنزيل: الأزرار ما تبقاش ميتة، والانتهاء بيتبان، والموقع المقفول بيتقال قبل أي حاجة.

أوفلاين بالكامل: مفيش شبكة ومفيش تنزيل حقيقي.
"""
from __future__ import annotations

import asyncio
import dataclasses
import os
import sys
import tempfile
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ["OWNER_ID"] = "910000001"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402

bot.init(tempfile.mkdtemp())
USER = 910000333


class Msg:
    def __init__(self, text: str = "") -> None:
        self.text = text
        self.caption = ""
        self.chat_id = USER
        self.photo = []
        self.document = None
        self.video = None
        self.voice = None
        self.audio = None
        self.media_group_id = None
        self.entities = []
        self.reply_to_message = None
        self.sent: list[str] = []
        self.markups: list[object] = []

    async def reply_text(self, text, **kw):
        self.sent.append(str(text))
        self.markups.append(kw.get("reply_markup"))
        return SimpleNamespace(message_id=len(self.sent))

    async def edit_message_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=1)

    async def edit_message_reply_markup(self, reply_markup=None, **kw):
        self.markups.append(reply_markup)
        return True

    async def delete(self, **kw):
        return True

    async def set_reaction(self, *a, **k):
        return True


class FakeBot:
    id = 1
    username = "sanad1_ai_bot"
    first_name = "سند"

    async def send_message(self, *a, **k):
        return SimpleNamespace(message_id=1)

    async def send_chat_action(self, *a, **k):
        return True


class App:
    def __init__(self, settings) -> None:
        self.bot_data = {"settings": settings}
        self.bot = FakeBot()
        self.handlers: dict = {}

    def add_handler(self, h, group=0):
        self.handlers.setdefault(group, []).append(h)


class Ctx:
    def __init__(self, app) -> None:
        self.application = app
        self.bot = app.bot
        self.args = []
        self.user_data: dict = {}
        self.chat_data: dict = {}
        self.bot_data = app.bot_data


class Query:
    def __init__(self, data: str, message: Msg) -> None:
        self.data = data
        self.message = message
        self.answers: list[tuple[str, bool]] = []

    async def answer(self, text="", show_alert=False, **kw):
        self.answers.append((text, bool(show_alert)))
        return True

    async def edit_message_text(self, text, **kw):
        self.message.sent.append(str(text))
        return SimpleNamespace(message_id=1)

    async def edit_message_reply_markup(self, reply_markup=None, **kw):
        self.message.markups.append(reply_markup)
        return True


class Upd:
    def __init__(self, uid: int, data: str, msg: Msg) -> None:
        self.effective_message = msg
        self.message = msg
        self.effective_user = SimpleNamespace(id=uid, username="u", first_name="مصطفى",
                                              is_bot=False, language_code="ar")
        self.effective_chat = SimpleNamespace(id=uid, type="private")
        self.callback_query = Query(data, msg)
        self.update_id = 1
        self.my_chat_member = None
        self.business_connection = None


settings = dataclasses.replace(bot.load(), cooldown_seconds=0, open_signup=True,
                               daily_msg_limit=1000, daily_file_limit=1000,
                               daily_video_limit=1000)
app = App(settings)
ctx = Ctx(app)

# ---------------------------------------------------------------- 1) فيسبوك: المنيو بتشتغل للآخر
bot._dl_tickets.clear()
msg = Msg()
asyncio.run(bot._dl_menu(msg, "https://www.facebook.com/reel/1234567890"))
assert msg.sent and "facebook.com" in msg.sent[0], msg.sent
assert "١٠ دقايق" in msg.sent[0], ("المدة لازم تتقال", msg.sent[0])
markup = msg.markups[0]
token = markup.inline_keyboard[0][0].callback_data.split("|", 1)[1]
assert token in bot._dl_tickets

# اختيار «فيديو» بيعرض أزرار الجودة — والتذكرة لازم تفضل صالحة
video_msg = Msg()
video_upd = Upd(USER, "dlv|" + token, video_msg)
asyncio.run(bot.on_dl_choice(video_upd, ctx))
assert video_msg.markups, "أزرار الجودة ما ظهرتش"
quality_token = video_msg.markups[-1].inline_keyboard[0][0].callback_data.split("|")[1]
assert quality_token == token

# والجودة بتشتغل فعلًا (من غير تنزيل حقيقي)
called = {}


async def _fake_send_video(message, url, want_q):
    called["url"], called["q"] = url, want_q


real_send = bot._dl_send_video
bot._dl_send_video = _fake_send_video
quality_upd = Upd(USER, "dlq|%s|720" % quality_token, Msg())
asyncio.run(bot.on_dl_choice(quality_upd, ctx))
assert called.get("q") == 720 and "facebook.com" in (called.get("url") or ""), called
bot._dl_send_video = real_send
print("PASS: منيو فيسبوك بتشتغل للآخر — أزرار الجودة مش ميتة")

# ---------------------------------------------------------------- 2) تذكرة منتهية
old_token = "deadbeef00"
bot._dl_tickets[old_token] = {"url": "https://www.facebook.com/reel/1", "ts": 0, "used": False}
late = Upd(USER, "dlq|%s|720" % old_token, Msg())
asyncio.run(bot.on_dl_choice(late, ctx))
answers = late.callback_query.answers
assert answers and "١٠ دقايق" in answers[-1][0] and answers[-1][1] is True, answers
print("PASS: الضغط على زرار قديم بيطلع تنبيه واضح بالمدة، مش فشل صامت")

# ---------------------------------------------------------------- 3) إنستجرام مقفول
ig = Msg()
asyncio.run(bot._dl_menu(ig, "https://www.instagram.com/reel/abcdef/"))
assert ig.sent and "إنستجرام" in ig.sent[0] and "مش هقدر" in ig.sent[0], ig.sent
assert not ig.markups or all(m is None for m in ig.markups), ("مفيش أزرار لإنستجرام", ig.markups)
print("PASS: إنستجرام بياخد سطر واحد واضح، من غير منيو ميتة")

print("PASS: منيو التنزيل اتصلحت")
