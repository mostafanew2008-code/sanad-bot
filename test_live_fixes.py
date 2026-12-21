"""إصلاحات الألبوم: صور كاملة جوّه نافذة الكولداون، وسطر حصة الدعوات الصادق.

أوفلاين بالكامل: تيليجرام مزيّف، مفيش شبكة، ومفيش مفاتيح حقيقية.
"""
from __future__ import annotations

import asyncio
import dataclasses
import io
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
from PIL import Image  # noqa: E402
from pypdf import PdfReader  # noqa: E402

bot.init(tempfile.mkdtemp())
OWNER, MEMBER = 910000001, 910000777


def _img(i: int) -> bytes:
    """صورة مميزة لكل دور: بالتبادل عريضة وطويلة عشان الترتيب يبان."""
    w, h = (600, 400) if i % 2 else (400, 600)
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20 * i % 255, 90, 150)).save(buf, "JPEG", quality=80)
    return buf.getvalue()


class Msg:
    def __init__(self, cap: str = "", group: str | None = None, idx: int = 0) -> None:
        self.caption = cap
        self.text = ""
        self.media_group_id = group
        self.photo = [SimpleNamespace(file_id=f"f{idx}", file_size=80_000, width=600, height=400)]
        self.document = None
        self.video = None
        self.voice = None
        self.audio = None
        self.chat_id = 1
        self.entities = []
        self.reply_to_message = None
        self.sent: list[str] = []
        self.docs: list[tuple[str, bytes, str]] = []

    async def reply_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=len(self.sent))

    async def reply_document(self, document=None, filename=None, caption=None, **kw):
        self.docs.append((filename or "", document.read() if hasattr(document, "read") else b"",
                          caption or ""))
        return SimpleNamespace(message_id=1)

    async def reply_photo(self, *a, **k):
        return SimpleNamespace(message_id=1)

    async def delete(self, **k):
        return True

    async def set_reaction(self, *a, **k):
        return True

    async def edit_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=1)


class FakeBot:
    id = 1
    username = "sanad1_ai_bot"
    first_name = "سند"

    def __init__(self) -> None:
        self.payload: dict[str, bytes] = {}

    async def get_file(self, file_id):
        payload = self.payload

        class F:
            async def download_as_bytearray(self):
                return bytearray(payload.get(file_id, _img(0)))
        return F()

    async def send_message(self, *a, **k):
        return SimpleNamespace(message_id=1)

    async def send_chat_action(self, *a, **k):
        return True


class App:
    def __init__(self, settings) -> None:
        self.bot_data = {"settings": settings}
        self.bot = FakeBot()
        self.handlers: dict = {}

    def add_handler(self, handler, group=0):
        self.handlers.setdefault(group, []).append(handler)


class Ctx:
    def __init__(self, app) -> None:
        self.application = app
        self.bot = app.bot
        self.args: list[str] = []
        self.user_data: dict = {}
        self.chat_data: dict = {}
        self.bot_data = app.bot_data


class Upd:
    def __init__(self, uid: int, cap: str = "", group: str | None = None, idx: int = 0) -> None:
        self.effective_message = Msg(cap, group, idx)
        self.message = self.effective_message
        self.effective_user = SimpleNamespace(id=uid, username="u", first_name="مصطفى",
                                              is_bot=False, language_code="ar")
        self.effective_chat = SimpleNamespace(id=uid, type="private")
        self.update_id = 1
        self.callback_query = None
        self.my_chat_member = None
        self.business_connection = None


def _settings(**over) -> object:
    base = dict(cooldown_seconds=2, daily_msg_limit=1000, daily_file_limit=1000,
                daily_search_limit=1000, daily_video_limit=1000, open_signup=True)
    base.update(over)
    return dataclasses.replace(bot.load(), **base)


def _album(uid: int, n: int, group: str, settings, cap_first: str = "حوّل الصور دي PDF"):
    """بيبعت ألبوم كامل من غير أي وقفة — زي ما تيليجرام بيبعته بالظبط."""
    app = App(settings)
    ctx = Ctx(app)
    bot._last_seen.clear()
    bot._last_album_start.clear()
    bot._IMAGE_PDF_CLOSED.clear()
    bot._IMAGE_PDF_ALBUMS.clear()
    ups = []
    for i in range(n):
        upd = Upd(uid, cap_first if i == 0 else "", group, i)
        app.bot.payload[f"f{i}"] = _img(i)
        ups.append(upd)
        asyncio.run(bot.on_file(upd, ctx))
    key = (uid, group)
    task = bot._IMAGE_PDF_TASKS.pop(key, None)
    if task is not None:
        task.cancel()
    asyncio.run(bot._album_flush(key, delay=0))
    return ups


# ---------------------------------------------------------------- 1) عشرة صور
settings = _settings()
ups = _album(OWNER, 10, "album-ten", settings)
docs = [d for u in ups for d in u.effective_message.docs]
assert len(docs) == 1, ("لازم ملف واحد للألبوم", [len(d) for d in [u.effective_message.docs for u in ups]])
name, data, caption = docs[0]
pages = PdfReader(io.BytesIO(data)).pages
assert len(pages) == 10, ("الصفحات ناقصة — الألبوم اتقطع", len(pages))
assert name.endswith(".pdf") and "١٠" in caption, (name, caption)
widths = [float(p.mediabox.width) > float(p.mediabox.height) for p in pages]
assert widths == [False, True] * 5, ("الترتيب أو الاتجاه اتلخبط", widths)
print("PASS: ١٠ صور في ألبوم واحد جوّه نافذة الكولداون → PDF واحد بـ١٠ صفحات بالترتيب")

acks = [t for u in ups for t in u.effective_message.sent if "استلمت الصور" in t]
assert len(acks) == 1, ("لازم تطمين واحد بس", acks)
print("PASS: تطمين واحد فوري إن الصور وصلت")

# ---------------------------------------------------------------- 2) ألبوم عادي
ups = _album(OWNER, 3, "album-three", settings)
docs = [d for u in ups for d in u.effective_message.docs]
assert len(docs) == 1, docs
assert len(PdfReader(io.BytesIO(docs[0][1])).pages) == 3
print("PASS: ألبوم ٣ صور زي الأول — ملف واحد، ٣ صفحات")

# ألبوم من غير طلب PDF: كل صورة بتتعالج لوحدها (زي السلوك الأصلي)
ups = _album(OWNER, 3, "album-plain", settings, cap_first="")
docs = [d for u in ups for d in u.effective_message.docs]
assert not docs, ("مفيش PDF من غير طلب", docs)
print("PASS: ألبوم من غير طلب PDF ما بيعملش ملف")

# ---------------------------------------------------------------- 3) /links و /invite متفقين
app = App(settings)
ctx = Ctx(app)
upd = Upd(OWNER)
asyncio.run(bot.cmd_links(upd, ctx))
owner_links = " ".join(upd.effective_message.sent)
assert "مفيش حد على عدد دعواتك" in owner_links, owner_links
assert "من 10" not in owner_links and "من ١٠" not in owner_links, owner_links

upd = Upd(OWNER)
ctx = Ctx(App(settings))
asyncio.run(bot.cmd_invite(upd, ctx))
owner_invite = " ".join(upd.effective_message.sent)
assert "مفيش حد على عدد دعواتك" in owner_invite, owner_invite
assert "https://t.me/sanad1_ai_bot?start=" in owner_invite
print("PASS: /links و /invite بيقولوا نفس الكلام للمالك، واللينك بيتعمل فعلاً")

# ---------------------------------------------------------------- 4) صورة متأخرة
app = App(_settings())
ctx = Ctx(app)
bot._IMAGE_PDF_ALBUMS.clear(); bot._IMAGE_PDF_CLOSED.clear()
bot._last_seen.clear(); bot._last_album_start.clear()
ups = []
for i in range(3):
    upd = Upd(OWNER, "حوّل الصور دي PDF" if i == 0 else "", "album-late", i)
    app.bot.payload[f"f{i}"] = _img(i)
    ups.append(upd)
    asyncio.run(bot.on_file(upd, ctx))
key = (OWNER, "album-late")
task = bot._IMAGE_PDF_TASKS.pop(key, None)
if task is not None:
    task.cancel()
asyncio.run(bot._album_flush(key, delay=0))
assert len([d for u in ups for d in u.effective_message.docs]) == 1

bot._last_album_start.clear()   # زي لو ثانيتين عدّوا فعلاً
late = Upd(OWNER, "", "album-late", 3)
app.bot.payload["f3"] = _img(3)
asyncio.run(bot.on_file(late, ctx))
assert not late.effective_message.docs, ("مفيش ملف تاني بصمت", late.effective_message.sent)
assert any("اتعمل ملفه خلاص" in t for t in late.effective_message.sent), late.effective_message.sent
print("PASS: صورة بتوصل بعد قفل الألبوم بتاخد رد واضح، ومفيش PDF تاني")

# ---------------------------------------------------------------- 5) الخنق محفوظ
app = App(_settings())
ctx = Ctx(app)
bot._IMAGE_PDF_ALBUMS.clear(); bot._IMAGE_PDF_CLOSED.clear()
bot._last_seen.clear(); bot._last_album_start.clear()
first = Upd(OWNER, "حوّل الصور دي PDF", "thr-1", 0)
app.bot.payload["f0"] = _img(0)
asyncio.run(bot.on_file(first, ctx))
second = Upd(OWNER, "حوّل الصور دي PDF", "thr-2", 1)
app.bot.payload["f1"] = _img(1)
asyncio.run(bot.on_file(second, ctx))
assert not second.effective_message.sent, ("ألبوم جديد لازم يتخنق", second.effective_message.sent)
assert (OWNER, "thr-2") not in bot._IMAGE_PDF_ALBUMS
third = Upd(OWNER, "", "thr-1", 2)
app.bot.payload["f2"] = _img(2)
asyncio.run(bot.on_file(third, ctx))
assert len(bot._IMAGE_PDF_ALBUMS[(OWNER, "thr-1")]["images"]) == 2, "تكملة الألبوم لازم تعدي"
print("PASS: الخنق لسه شغال على بداية ألبوم جديد، والألبوم الشغال بيكمّل")

print("PASS: كل إصلاحات الألبوم والدعوات تمام")
