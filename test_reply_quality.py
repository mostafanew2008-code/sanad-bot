"""السكوت وجودة الرد: كل سقوط بيتكلم، ومفيش بلاسهولدر ولا اسم غلط في الرد.

أوفلاين بالكامل: الموديل والتيليجرام مزيّفين.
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
USER = 910000222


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

    async def reply_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=len(self.sent))

    async def edit_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=1)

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

    async def get_file(self, fid):
        class F:
            async def download_as_bytearray(self):
                return bytearray(b"x")
        return F()


class App:
    def __init__(self, settings) -> None:
        self.bot_data = {"settings": settings}
        self.bot = FakeBot()
        self.handlers: dict = {}

    def add_handler(self, h, group=0):
        self.handlers.setdefault(group, []).append(h)


class Ctx:
    def __init__(self, app, args=None) -> None:
        self.application = app
        self.bot = app.bot
        self.args = list(args or [])
        self.user_data: dict = {}
        self.chat_data: dict = {}
        self.bot_data = app.bot_data


class Upd:
    def __init__(self, uid: int, text: str = "") -> None:
        self.effective_message = Msg(text)
        self.message = self.effective_message
        self.effective_user = SimpleNamespace(id=uid, username="u", first_name="مصطفى",
                                              is_bot=False, language_code="ar")
        self.effective_chat = SimpleNamespace(id=uid, type="private")
        self.update_id = 1
        self.callback_query = None
        self.my_chat_member = None
        self.business_connection = None


settings = dataclasses.replace(bot.load(), cooldown_seconds=2, open_signup=True,
                               daily_msg_limit=1000, daily_file_limit=1000,
                               daily_search_limit=1000)

# ---------------------------------------------------------------- 1) السكوت بيتكلم
app = App(settings)
ctx = Ctx(app)
bot._last_seen.clear()
bot._COOLDOWN_NOTICE_AT.clear()
first = Upd(USER, "ازيك")
asyncio.run(bot._gate(first, ctx))
assert bot._last_seen, "أول رسالة لازم تعدي"
second = Upd(USER, "سؤال تاني")
ok = asyncio.run(bot._gate(second, ctx))
assert ok is False
assert any("ثانية واحدة" in t for t in second.effective_message.sent), second.effective_message.sent
third = Upd(USER, "وتالت")
asyncio.run(bot._gate(third, ctx))
assert not third.effective_message.sent, "الإشعار مرة واحدة في الدقيقة، مش كل رسالة"
print("PASS: الخنق بقى بيتكلم مرة واحدة، مش بيسكت")

# ---------------------------------------------------------------- 2) منظّف الرد
body, removed = bot.clean_reply("تمام يا صاصا:\n[رابط الدعوة هنا]\nابعتلي اللي محتاجه", "مصطفى")
assert removed and "[رابط الدعوة هنا]" not in body, body
assert "يا مصطفى" in body and "صاصا" not in body, body
assert "ابعتلي اللي محتاجه" in body
body2, removed2 = bot.clean_reply("خد اللينك: <link>", "مصطفى")
assert removed2 and "<link>" not in body2
body3, removed3 = bot.clean_reply("اهلاً يا مصطفى، تحت أمرك", "مصطفى")
assert not removed3 and "يا مصطفى" in body3
empty, removed4 = bot.clean_reply("[رابط الدعوة هنا]", "مصطفى")
assert removed4 and empty == ""
print("PASS: البلاسهولدر بيتشال والاسم الغلط بيتصلّح")

# ---------------------------------------------------------------- 3) الرد الفاضي ما يتبعتش فاضي
async def _fake_chat_placeholder(settings, system, history, user_text, **kw):
    return SimpleNamespace(text="تمام:\n[رابط الدعوة هنا]")

real_chat = bot.chat
bot.chat = _fake_chat_placeholder
upd = Upd(USER, "ابعتلي بوست")
asyncio.run(bot._answer(upd, ctx, "system", "ابعتلي بوست"))
sent = upd.effective_message.sent
assert sent and "مش هبعتلك نص فيه مكان فاضي" in sent[-1], sent
print("PASS: رد فيه بلاسهولدر بس ما بيتبعتش زي ما هو")

# ---------------------------------------------------------------- 4) سقف التوكنز
seen = {}


async def _fake_chat_capture(settings, system, history, user_text, **kw):
    seen["max_tokens"] = kw.get("max_tokens")
    seen["system"] = system
    return SimpleNamespace(text="أهلاً بيك")


bot.chat = _fake_chat_capture
upd = Upd(USER, "ازيك")
asyncio.run(bot._answer(upd, ctx, bot.chat_system(user_name="مصطفى"), "ازيك"))
assert (seen["max_tokens"] or 0) >= 400, seen.get("max_tokens")
print("PASS: الشات القصير مش بيتقطع عند ١٤٠ توكن")

# ---------------------------------------------------------------- 5) قواعد الرد موجودة
rules = bot.chat_system(user_name="مصطفى")
for needle in ("ممنوع تقترح خطة نشر", "بلاسهولدر", "باسمه اللي فوق بس", "متعرّفش نفسك"):
    assert needle in rules, needle
assert "اسم اللي بتكلمه: مصطفى." in rules
print("PASS: قواعد منع الطلب الزيادة والبلاسهولدر والاسم الغلط في البرومبت")

# ---------------------------------------------------------------- 6) وضع الطيار
os.environ.pop("SANAD_OWNER_ID", None)
os.environ.pop("OWNER_ID", None)
os.environ["SANAD_PRIVATE_PILOT"] = "true"
assert bot.pilot_preflight_ok() is False, "طيار من غير مالك = سكوت للكل، لازم يرفض"
os.environ["SANAD_OWNER_ID"] = "910000001"
assert bot.pilot_preflight_ok() is True
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ.pop("SANAD_OWNER_ID", None)
assert bot.pilot_preflight_ok() is True
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ["SANAD_OWNER_ID"] = "910000001"
print("PASS: وضع الطيار من غير مالك بيرفض البدء بدل ما يسكت")

# ---------------------------------------------------------------- 7) رد من غير بحث
bot.chat = real_chat
captured = {}


async def _fake_answer(update, context, system, prompt, **kw):
    captured.update(kw)
    return None


real_answer = bot._answer
bot._answer = _fake_answer
no_search = dataclasses.replace(settings, enable_search=False)
asyncio.run(bot._handle_search_chat(Upd(USER, "سعر الدولار النهاردة"), Ctx(App(no_search)), "سعر الدولار النهاردة"))
assert "من غير بحث" in (captured.get("suffix") or ""), captured
bot._answer = real_answer
print("PASS: لما البحث مش متاح، الرد بيقول إنه من غير مصادر")

# ---------------------------------------------------------------- 8) تقرير بث فاضي
class _App2(App):
    def __init__(self, settings):
        super().__init__(settings)
        self.bot_data["broadcast_pending"] = {}

app2 = _App2(settings)
ctx2 = Ctx(app2)
owner = Upd(910000001, "تم")
owner.effective_user.id = 910000001
real_audience = bot.broadcast_audience
bot.broadcast_audience = lambda: []
app2.bot_data["broadcast_pending"][910000001] = {"stage": "confirm", "text": "تجربة"}
bot.BROADCAST_CONFIRM = getattr(bot, "BROADCAST_CONFIRM", "ابعت")
asyncio.run(bot._broadcast_step(owner, ctx2, bot.BROADCAST_CONFIRM))
assert not any("تم البث" in t for t in owner.effective_message.sent), owner.effective_message.sent
bot.broadcast_audience = real_audience
print("PASS: بث من غير مستخدمين ما بيبعتش تقرير لشات المالك")

# ---------------------------------------------------------------- 9) رسالة حرف واحد
for junk in (".", "؟", "x", "…"):
    upd = Upd(USER, junk)
    asyncio.run(bot.on_text(upd, ctx))
    assert any("وضّحلي" in t for t in upd.effective_message.sent), (junk, upd.effective_message.sent)
print("PASS: النقطة والحرف الواحد بياخدوا رد واضح بدل السكوت")

# ---------------------------------------------------------------- 10) الهزار
assert bot.chat_profile("روح نام يا سند") == "smart", "الهزار لازم يروح لموديل أقوى"
assert bot.chat_profile("بتهزر يا سند؟") == "smart"
assert bot.chat_profile("ازيك") == "fast", "التحية العادية تفضل على السريع"
assert bot.chat_profile("ابعتلي ملف PDF") == "fast", "المهمة القصيرة تفضل على السريع"
assert bot.chat_profile("فكرني بكرة ٥") == "fast"
assert bot._casual_chat("روح نام يا سند") and not bot._casual_chat("حوّل الصورة PDF")
rules = bot.chat_system(user_name="مصطفى")
assert "بيهزر أو بيداعبك" in rules and "ممنوع جملة جاهزة" in rules, "قاعدة الهزار ناقصة"
print("PASS: الهزار بيروح لموديل أقوى وله قاعدة صريحة، والمهام القصيرة زي ما هي")

print("PASS: السكوت وجودة الرد اتصلحوا")
