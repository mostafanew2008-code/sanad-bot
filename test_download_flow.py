"""مسار التنزيل زي ما المستخدم بيمشيه: لينك ← منيو ← ضغطة ← ملف.

الاختبار ده بيشغّل الهاندلرز الحقيقيين (on_text و on_dl_choice) بمخرجات
تيليجرام مزيّفة، وبيسدّ yt-dlp بملف جاهز — يعني بيقيس الكود مش الشبكة.

الباج اللي بيمنعه: التذكرة كانت بتتاخد وتخلص عند ضغطة «فيديو»، فالضغطة اللي
بعدها (الجودة) تلاقيها مستعملة وتقول «الأزرار دي انتهت» — يعني تنزيل الفيديو
كان مقفول كله ومحدش عارف.
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ["OWNER_ID"] = "910000001"
os.environ["SANAD_OWNER_ID"] = "910000001"

sys.path.insert(0, str(Path(__file__).parent))
import bot  # noqa: E402

bot.init(tempfile.mkdtemp())
OWNER = 910000001


class Msg:
    def __init__(self, text: str = "") -> None:
        self.text = text
        self.caption = ""
        self.chat_id = 1
        self.photo = []
        self.document = None
        self.video = None
        self.voice = None
        self.audio = None
        self.entities = []
        self.reply_to_message = None
        self.sent: list[str] = []
        self.videos: list[str] = []
        self.audios: list[str] = []
        self.markups: list = []
        self.buttons: list[str] = []

    async def reply_text(self, text, reply_markup=None, **kwargs):
        self.sent.append(str(text))
        self.markups.append(reply_markup)
        if reply_markup is not None:
            for row in getattr(reply_markup, "inline_keyboard", []) or []:
                for btn in row:
                    self.buttons.append(btn.callback_data)
        return SimpleNamespace(message_id=len(self.sent))

    async def reply_video(self, video=None, caption=None, **kwargs):
        self.videos.append(caption or "video")
        return SimpleNamespace(message_id=1)

    async def reply_audio(self, audio=None, caption=None, **kwargs):
        self.audios.append(caption or "audio")
        return SimpleNamespace(message_id=1)

    async def reply_photo(self, photo=None, caption=None, **kwargs):
        self.sent.append(caption or "")
        return SimpleNamespace(message_id=1)

    async def reply_document(self, document=None, filename=None, caption=None, **kwargs):
        self.sent.append(caption or filename or "")
        return SimpleNamespace(message_id=1)

    async def edit_message_text(self, text, **kwargs):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=1)

    async def edit_message_reply_markup(self, reply_markup=None, **kwargs):
        self.markups.append(reply_markup)
        for row in getattr(reply_markup, "inline_keyboard", []) or []:
            for btn in row:
                self.buttons.append(btn.callback_data)
        return SimpleNamespace(message_id=1)

    async def delete(self, **kwargs):
        return True

    async def set_reaction(self, *a, **k):
        return True


class Bot:
    id = 1
    username = "sanad1_ai_bot"
    first_name = "سند"

    async def send_message(self, chat_id=None, text=None, **kwargs):
        return SimpleNamespace(message_id=1)

    async def send_chat_action(self, **kwargs):
        return True

    async def get_me(self):
        return SimpleNamespace(username="sanad1_ai_bot", id=1, first_name="سند")


class App:
    def __init__(self, settings) -> None:
        self.bot_data = {"settings": settings}
        self.bot = Bot()
        self.handlers: dict = {}

    def add_handler(self, handler, group=0):
        self.handlers.setdefault(group, []).append(handler)


class Ctx:
    def __init__(self, app, args=None) -> None:
        self.application = app
        self.bot = app.bot
        self.args = list(args or [])
        self.user_data: dict = {}
        self.chat_data: dict = {}
        self.bot_data = app.bot_data


class Upd:
    def __init__(self, text: str = "") -> None:
        self.effective_message = Msg(text)
        self.message = self.effective_message
        self.effective_user = SimpleNamespace(id=OWNER, username="fixture", first_name="مصطفى",
                                              is_bot=False, language_code="ar")
        self.effective_chat = SimpleNamespace(id=OWNER, type="private")
        self.update_id = 1
        self.callback_query = None


class Query:
    def __init__(self, data: str, message: Msg) -> None:
        self.data = data
        self.message = message
        self.alerts: list[str] = []

    async def answer(self, text=None, show_alert=False, **kwargs):
        if text:
            self.alerts.append(str(text))
        return True

    async def edit_message_text(self, text, **kwargs):
        return await self.message.edit_message_text(text, **kwargs)

    async def edit_message_reply_markup(self, reply_markup=None, **kwargs):
        return await self.message.edit_message_reply_markup(reply_markup=reply_markup, **kwargs)


import dataclasses  # noqa: E402

settings = dataclasses.replace(bot.load(), cooldown_seconds=0, daily_msg_limit=1000,
                               daily_file_limit=1000, daily_search_limit=1000,
                               daily_video_limit=1000)
app = App(settings)
ctx = Ctx(app)

# ---------------------------------------------------------------- سدّ الشبكة
_fake_file = Path(tempfile.mkdtemp()) / "clip.mp4"
_fake_file.write_bytes(b"\x00" * 4096)
fetched: list[tuple] = []


async def fake_fetch(url, *, audio=False, max_height=None, client_hint=""):
    fetched.append((url, audio, max_height, client_hint))
    _fake_file.write_bytes(b"\x00" * 4096)   # الكود بيمسح الملف بعد الإرسال
    return str(_fake_file), "تجربة"


bot._fetch_media = fake_fetch

song_calls: list[str] = []


async def fake_video_song(update, context, url):
    song_calls.append(url)


bot._handle_video_song = fake_video_song


def token_from(markup, prefix: str) -> str:
    for row in markup.inline_keyboard:
        for btn in row:
            if btn.callback_data.startswith(prefix):
                return btn.callback_data.split("|", 1)[1]
    raise AssertionError("مفيش زرار %s في المنيو" % prefix)


async def send_text(text: str) -> Msg:
    update = Upd(text)
    await bot.on_text(update, ctx)
    return update.effective_message


async def press(data: str, message: Msg) -> Query:
    update = Upd()
    query = Query(data, message)
    update.callback_query = query
    update.effective_message = message
    await bot.on_dl_choice(update, ctx)
    return query


async def main() -> None:
    # ١) لينك فيديو لوحده → منيو بأزرار (مش تنزيل فوري، ومش رسالة رفض)
    msg = await send_text("https://youtu.be/aqz-KE-bpKQ")
    assert msg.buttons, "مفيش أزرار في منيو التنزيل: %s" % msg.sent
    assert not bot.DOWNLOAD_REFUSAL in " ".join(msg.sent), "البوت رفض التنزيل في منيو اللينك"
    token = token_from(msg.markups[-1], "dlv|")
    print("PASS منيو اللينك ظهر بأزرار:", msg.sent[-1][:50])

    # ٢) ضغطة «فيديو» → أزرار جودة، والتذكرة لسه صالحة
    await press("dlv|" + token, msg)
    assert any(d and d.startswith("dlq|") for d in msg.buttons), "أزرار الجودة مظهرتش"
    assert bot._dl_take(token, keep=True), "التذكرة اتاكلت عند ضغطة «فيديو» — الجودة مش هتشتغل"

    # ٣) نفس التدفق كامل: الضغطة اللي بعد «فيديو» لازم تشتغل
    msg = await send_text("https://youtu.be/aqz-KE-bpKQ")
    token = token_from(msg.markups[-1], "dlv|")
    await press("dlv|" + token, msg)
    q = await press("dlq|%s|720" % token, msg)
    assert not q.alerts, "الجودة اتلغت: %s" % q.alerts
    assert msg.videos, "مفيش فيديو اتبعت بعد اختيار الجودة (الباج رجع)"
    print("PASS فيديو اتبعت بعد اختيار الجودة:", msg.videos[-1][:40])

    # ٤) ضغطة تانية على نفس التذكرة → مرفوضة (مرة واحدة بس)
    q = await press("dlq|%s|480" % token, msg)
    assert q.alerts, "التذكرة اشتغلت مرتين"
    print("PASS التذكرة بتشتغل مرة واحدة:", q.alerts[-1])

    # ٥) صوت: «نزّل الصوت» + لينك يروح للتنزيل مش لكارت الأغنية
    song_calls.clear()
    msg = await send_text("https://youtu.be/aqz-KE-bpKQ نزّل الصوت")
    assert not song_calls, "«نزّل الصوت» راح لكارت الأغنية بدل التنزيل"
    assert msg.buttons, "«نزّل الصوت» مطلعش منيو تنزيل: %s" % msg.sent
    token = token_from(msg.markups[-1], "dla|")
    await press("dla|" + token, msg)
    assert msg.audios, "مفيش صوت اتبعت"
    print("PASS «نزّل الصوت» راح للتنزيل وطلع ملف صوت")

    # ٦) سؤال عن الأغنية (من غير كلمة تنزيل) يفضل كارت أغنية
    song_calls.clear()
    await send_text("https://youtu.be/aqz-KE-bpKQ إيه اسم الأغنية دي")
    assert song_calls, "سؤال الأغنية مروحش لمسار الأغنية"
    print("PASS سؤال «إيه اسم الأغنية دي» فضل كارت أغنية")

    # ٧) فشل يوتيوب: رسالة مفهومة، ومحاولة الأغنية من مصدر تاني
    async def failing_fetch(url, *, audio=False, max_height=None, client_hint=""):
        return None, "botcheck"

    bot._fetch_media = failing_fetch
    fallback: list[str] = []

    async def fake_fallback(message, url):
        fallback.append(url)
        return True

    bot._dl_song_fallback = fake_fallback
    msg = await send_text("https://youtu.be/aqz-KE-bpKQ")
    token = token_from(msg.markups[-1], "dla|")
    await press("dla|" + token, msg)
    assert fallback, "فشل يوتيوب ما جربش الأغنية من مصدر تاني"
    print("PASS فشل يوتيوب جرب مصدر تاني للأغنية")

    bot._fetch_media = fake_fetch
    bot._dl_song_fallback = bot.__dict__.get("_real_fallback", bot._dl_song_fallback)

    # ٨) لينك مش مدعوم خالص: البوت ما بيسكتش
    msg = await send_text("https://youtu.be/aqz-KE-bpKQ")
    token = token_from(msg.markups[-1], "dla|")

    async def login_fetch(url, *, audio=False, max_height=None, client_hint=""):
        return None, "login"

    bot._fetch_media = login_fetch
    await press("dla|" + token, msg)
    assert msg.sent and len(msg.sent) > 1, "البوت سكت على لينك مش مدعوم"
    print("PASS الفشل ليه سطر مفهوم:", msg.sent[-1][:60])

    print("PASS: مسار التنزيل كامل — منيو، فيديو، صوت، وفشل مفهوم")


asyncio.run(main())
