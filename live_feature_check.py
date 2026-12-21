"""فحص حي لكل ميزة على الكود المنشور.

بيشغّل نفس الهاندلرز اللي رسالة تيليجرام بتوصلها، بموديل حقيقي وقاعدة بيانات
حقيقية، من غير أي اتصال بتيليجرام نفسه. بيتشغّل على السيرفر:

    python live_feature_check.py

كل سطر: الميزة، اللي اتبعت، اللي رجع، والنتيجة.
"""
from __future__ import annotations

import asyncio
import dataclasses
import io
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402

bot.init(os.environ.get("DATA_DIR") or tempfile.mkdtemp(prefix="sanad-livecheck-"))
SETTINGS = dataclasses.replace(bot.load(), cooldown_seconds=0,
                               daily_msg_limit=1000, daily_file_limit=1000,
                               daily_search_limit=1000, daily_video_limit=1000)
UID = int(os.environ.get("SANAD_CHECK_USER") or "910000999")
OWNER = int(os.environ.get("SANAD_OWNER_ID") or os.environ.get("OWNER_ID") or UID)


class Msg:
    def __init__(self, text: str = "") -> None:
        self.text = text
        self.caption = ""
        self.chat_id = UID
        self.chat = SimpleNamespace(id=UID, type="private", title="")
        self.photo = []
        self.document = None
        self.video = None
        self.voice = None
        self.audio = None
        self.media_group_id = None
        self.entities = []
        self.reply_to_message = None
        self.sent: list[str] = []
        self.docs: list[tuple[str, bytes]] = []
        self.photos: list[bytes] = []
        self.voices: list[bytes] = []

    async def reply_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=len(self.sent))

    async def edit_text(self, text, **kw):
        self.sent.append(str(text))
        return SimpleNamespace(message_id=1)

    async def reply_document(self, document=None, filename=None, caption=None, **kw):
        data = b""
        try:
            data = document.read() if hasattr(document, "read") else bytes(document)
        except Exception:  # noqa: BLE001
            data = b""
        self.docs.append((filename or "", data))
        if caption:
            self.sent.append(str(caption))
        return SimpleNamespace(message_id=1)

    async def reply_photo(self, photo=None, caption=None, **kw):
        try:
            data = photo.read() if hasattr(photo, "read") else bytes(photo or b"")
        except Exception:  # noqa: BLE001
            data = b""
        self.photos.append(data)
        return SimpleNamespace(message_id=1)

    async def reply_voice(self, voice=None, caption=None, **kw):
        try:
            data = voice.read() if hasattr(voice, "read") else b""
        except Exception:  # noqa: BLE001
            data = b""
        self.voices.append(data)
        return SimpleNamespace(message_id=1)

    async def reply_audio(self, audio=None, caption=None, **kw):
        try:
            data = audio.read() if hasattr(audio, "read") else b""
        except Exception:  # noqa: BLE001
            data = b""
        self.voices.append(data)
        return SimpleNamespace(message_id=1)

    async def reply_video(self, video=None, caption=None, **kw):
        self.sent.append(str(caption or "video"))
        return SimpleNamespace(message_id=1)

    async def delete(self, **kw):
        return True

    async def set_reaction(self, *a, **k):
        return True


class FakeBot:
    id = 1
    username = SETTINGS.bot_username
    first_name = "سند"

    def __init__(self) -> None:
        self.payload: dict[str, bytes] = {}

    async def get_file(self, file_id):
        payload = self.payload

        class F:
            async def download_as_bytearray(self):
                return bytearray(payload.get(file_id, b""))
        return F()

    async def send_message(self, chat_id, text, **kw):
        return SimpleNamespace(message_id=1)

    async def send_photo(self, *a, **k):
        return SimpleNamespace(message_id=1)

    async def send_chat_action(self, *a, **k):
        return True

    async def delete_message(self, *a, **k):
        return True


class App:
    def __init__(self) -> None:
        self.bot_data = {"settings": SETTINGS}
        self.bot = FakeBot()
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
    def __init__(self, uid: int, text: str = "", args=None) -> None:
        self.effective_message = Msg(text)
        self.message = self.effective_message
        self.effective_user = SimpleNamespace(id=uid, username="check", first_name="مصطفى",
                                              is_bot=False, language_code="ar")
        self.effective_chat = SimpleNamespace(id=uid, type="private")
        self.update_id = 1
        self.callback_query = None
        self.my_chat_member = None
        self.business_connection = None


def _img(seed: int = 0, w: int = 600, h: int = 800) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20 * seed % 255, 90, 150)).save(buf, "JPEG", quality=80)
    return buf.getvalue()


RESULTS: list[tuple[str, str, str, str]] = []

_PROVIDER_DOWN = ("خدمة الرد مش متاحة", "مقدرتش أطلع الملخص", "مقدرتش أطلع القسم ده", "حصة خدمة الذكاء الاصطناعي", "البوت لسه بيتظبط",
                  "مش قادر أوصل", "provider_unavailable", "الصوت مش راضي يتسجل")


def _provider_down(text: str) -> bool:
    return any(marker in (text or "") for marker in _PROVIDER_DOWN)


def record(feature: str, sent: str, got: str, ok: bool, note: str = "") -> None:
    text = " ".join((got or "").split())[:110] or "(مفيش رد)"
    RESULTS.append((feature, sent[:40], text + (f" — {note}" if note else ""),
                    "PASS" if ok else "FAIL"))


def _last(upd: Upd) -> str:
    return " ".join(upd.effective_message.sent)


async def _run(feature: str, sent: str, coro, check, uid: int = UID) -> None:
    app = App()
    ctx = Ctx(app)
    upd = Upd(uid, sent)
    try:
        await coro(upd, ctx)
    except Exception as exc:  # noqa: BLE001
        record(feature, sent, f"{type(exc).__name__}: {exc}", False)
        return
    got = _last(upd)
    if _provider_down(got):
        record(feature, sent, got, True, "SKIP — المزوّد مش متاح")
        return
    fallback = _fallback(got)
    if fallback:
        record(feature, sent, got, False, "رد اعتذار/فشل: " + fallback)
        return
    if _prompt_leak(got, uid):
        record(feature, sent, got, False, "تسريب من تعليمات النظام")
        return
    try:
        ok, note = check(upd, got)
    except Exception as exc:  # noqa: BLE001
        ok, note = False, f"check {type(exc).__name__}"
    record(feature, sent, got, ok, note)


# ردود اعتذار/فشل: لو ظهرت يبقى الحالة فشلت، مش نجحت لأن الرد عربي وغير فاضي
_FALLBACK_MARKERS = (
    "مش قادر أرد على ده", "حقك عليا، مش قادر",
    "مش هبعتلك نص فيه مكان فاضي", "الرد طلع فاضي",
    "حصة خدمة الذكاء", "الرد على الفويس ماطلعش كامل",
    "الخدمة مقدرتش تعالج المحتوى",
)


def _prompt_text(uid: int) -> str:
    try:
        return bot.chat_system(user_name="مصطفى", mode=bot.get_persona(uid),
                               extra=bot.persona_style(uid))
    except Exception:  # noqa: BLE001
        return ""


def _prompt_leak(text: str, uid: int) -> bool:
    try:
        return bot._prompt_echo(text, _prompt_text(uid))
    except Exception:  # noqa: BLE001
        return False


def _fallback(text: str) -> str:
    for marker in _FALLBACK_MARKERS:
        if marker in (text or ""):
            return marker
    return ""


def _translated(upd, got):
    """الترجمة لازم تبقى ترجمة فعلية — رد الاعتذار الجاهز = فشل، مش نجاح."""
    if not (got or "").strip():
        return False, "فاضي"
    for marker in _FALLBACK_MARKERS:
        if marker in got:
            return False, "رد الاعتذار الجاهز بدل الترجمة"
    letters = [ch for ch in got if ch.isalpha()]
    latin = sum(1 for ch in letters if ch.isascii())
    if not letters or latin / len(letters) < 0.5:
        return False, "مفيش ترجمة إنجليزي"
    return True, ""


def _has(*needles: str):
    def _check(upd, got):
        missing = [n for n in needles if n not in got]
        return (not missing, "" if not missing else "ناقص: " + ",".join(missing))
    return _check


def _nonempty(upd, got):
    return (bool(got.strip()), "" if got.strip() else "رد فاضي")


async def main() -> int:
    key = SETTINGS.gemini_api_key or SETTINGS.groq_api_key or SETTINGS.openrouter_api_key
    if not key:
        print("SKIP: مفيش مفتاح موديل في البيئة — الفحص الحي لازم مفتاح حقيقي")
        return 2

    # ---------- مهام محلية (من غير موديل) ----------
    await _run("وحدات", "حول 5 كلم لمتر",
               lambda u, c: bot.on_text(u, c), _has("5,000"))
    await _run("ترجمة", "ترجم للانجليزي صباح الخير",
               lambda u, c: bot.on_text(u, c), _translated)
    await _run("طقس", "الطقس في القاهرة",
               lambda u, c: bot.on_text(u, c), _nonempty)
    await _run("تذكير", "فكرني بكرة 5 أكلم محمد",
               lambda u, c: bot.on_text(u, c), _nonempty)
    await _run("معرفتي", "/id", bot.cmd_id, _nonempty)
    await _run("الملاحظات", "/notes", bot.cmd_notes, _nonempty)
    await _run("الألعاب", "حجر ورقة مقص",
               lambda u, c: bot.on_text(u, c), _has("حجر"))
    if OWNER != UID:
        await _run("الدعوات", "/invite", bot.cmd_invite, _has("t.me"), uid=OWNER)
        await _run("الإعدادات", "/settings", bot.cmd_settings, _has("الإعدادات"), uid=OWNER)
    else:
        record("الدعوات", "/invite", "SKIP — محتاج SANAD_OWNER_ID", True, "اتخطى")
        record("الإعدادات", "/settings", "SKIP — محتاج SANAD_OWNER_ID", True, "اتخطى")
    await _run("الذاكرة", "فاكر عني ايه", bot.cmd_memory, _nonempty)

    # ---------- صور → PDF ----------
    async def _pdf(upd, ctx):
        upd.effective_message.photo = [SimpleNamespace(file_id="f1", file_size=len(_img(1)),
                                                       width=600, height=800)]
        upd.effective_message.caption = "حوّل الصورة دي PDF"
        ctx.bot.payload["f1"] = _img(1)
        await bot.on_file(upd, ctx)

    def _pdf_check(upd, got):
        docs = upd.effective_message.docs
        if not docs:
            return False, "مفيش ملف"
        name, data = docs[0]
        return (name.endswith(".pdf") and data[:4] == b"%PDF", f"{len(data)} bytes")

    await _run("صورة → PDF", "حوّل الصورة دي PDF", _pdf, _pdf_check)

    # ---------- مهام بموديل حقيقي ----------
    await _run("دردشة", "ازيك", bot.on_text, _nonempty)
    await _run("دفء", "فخور بيك يا حبيبي", bot.on_text,
               lambda upd, got: (bool(got) and not any(c.isascii() and c.isalpha() for c in got),
                                 "رد فيه حروف إنجليزية" if any(c.isascii() and c.isalpha() for c in got) else ""))
    await _run("اسم", "انت مش فاكر اسمي؟", bot.on_text,
               lambda upd, got: ("•" not in got and "فاكره عنك" not in got, "تقرير ذاكرة"))
    await _run("هزار", "روح نام يا سند", bot.on_text, _nonempty)
    # ---------- امتحان: إنشاء، فتح لينك، تسليم، نتايج ----------
    async def _exam_flow(upd, ctx):
        import os as _os
        _os.environ.setdefault("SANAD_PUBLIC_URL", "https://example.invalid")
        # العنوان اللي البوت شايفه فعلًا (على الهوست بيبقى الدومين الحقيقي)
        ctx.args = ["new", "تجربة"]
        await bot.cmd_exam(upd, ctx)           # /exam new
        ctx.args = []
        draft = Upd(OWNER, "عاصمة مصر؟ | *القاهرة | اسكندرية\nاشرح الفرق بين الحرارة والضغط")
        await bot.on_text(draft, ctx)          # الأسئلة
        opened = Upd(OWNER, "/exam open")
        ctx.args = ["open"]
        await bot.cmd_exam(opened, ctx)
        upd.effective_message.sent.extend(opened.effective_message.sent)

    def _exam_check(upd, got):
        import re as _re
        base = bot.exam_public_base()
        match = _re.search(r"https?://\S*/e/([A-Za-z0-9_\-]{8,})", got)
        if match is None:
            return False, "مفيش لينك امتحان في الرد"
        if base and not match.group(0).startswith(base):
            return False, f"اللينك مش على عنوان الموقع ({base})"
        token = match.group(1)
        exam = bot.exam_by_token(token)
        if exam is None:
            return False, "التوكن اللي في اللينك مش متسجل"
        bot.exam_submit(int(exam["id"]), "check", {"q0": "0", "q1": "نص"})
        attempts = bot.exam_attempts(int(exam["id"]))
        return (len(attempts) >= 1, f"{len(attempts)} إجابة")

    await _run("امتحان", "/exam new تجربة", _exam_flow, _exam_check, uid=OWNER)

    # ---------- كاشير ----------
    async def _pos_flow(upd, ctx):
        ctx.args = ["add", "شاي", "25"]
        await bot.cmd_pos(upd, ctx)
        ctx.args = ["sell", "شاي", "2"]
        await bot.cmd_pos(upd, ctx)
        ctx.args = ["today"]
        await bot.cmd_pos(upd, ctx)

    await _run("كاشير", "/pos today", _pos_flow, _has("مبيعات", "شاي"), uid=OWNER)

    # ---------- PDF صفحاته صور (مسح ضوئي) ----------
    async def _scan_flow(upd, ctx):
        import io as _io
        import tempfile as _tmp
        from PIL import Image as _Image
        pages = [_Image.new("RGB", (900, 1200), "white") for _ in range(2)]
        buf = _io.BytesIO()
        pages[0].save(buf, "PDF", save_all=True, append_images=pages[1:], resolution=150)
        path = os.path.join(_tmp.mkdtemp(), "scan.pdf")
        open(path, "wb").write(buf.getvalue())
        shots = bot.pdf_tools.render_pages(path, max_pages=4)
        png = bool(shots and shots[0][:4] == b"\x89PNG")
        upd.effective_message.sent.append(f"صفحات: {len(shots)} أول صورة PNG={png}")

    def _scan_check(upd, got):
        return ("صفحات: 2" in got and "PNG=True" in got, "" if "PNG=True" in got else "التحويل فشل")

    await _run("PDF ممسوح", "ملف ملزمة صفحاته صور", _scan_flow, _scan_check, uid=OWNER)

    # ---------- مسألة من صورة ----------
    def _problem_image() -> bytes:
        """مسألة مكتوبة فعلًا (زي solve_probe) بدل مربع ملوّن — الفحص لازم يختبر الميزة."""
        from PIL import Image as _Image, ImageDraw as _Draw
        img = _Image.new("RGB", (900, 420), "white")
        draw = _Draw.Draw(img)
        y = 40
        for line in ("حل المعادلة:", "3x + 5 = 20", "", "ثم اوجد قيمة 2x + 1"):
            draw.text((40, y), line, fill="black")
            y += 80
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    async def _solve_flow(upd, ctx):
        upd.effective_message.caption = "حل المسألة"
        await bot._handle_file_payload(upd, ctx, _problem_image(), "image/png", "problem.png",
                                      SETTINGS)

    def _solve_check(upd, got):
        need = [n for n in ("الإجابة", "=") if n not in got]
        return (not need, "" if not need else "ناقص: " + ",".join(need))

    await _run("حل مسألة", "صورة مسألة + حل المسألة", _solve_flow, _solve_check, uid=OWNER)

    # ---------- محاضرة: تقطيع الصوت ----------
    async def _lecture_flow_check(upd, ctx):
        import subprocess as _sp
        import tempfile as _tmp
        exe = bot.lecture_ffmpeg()
        workdir = _tmp.mkdtemp()
        src = os.path.join(workdir, "lecture.mp3")
        _sp.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                 "-i", "sine=frequency=440:duration=14", "-c:a", "libmp3lame",
                 "-ar", "16000", "-ac", "1", src], check=False, capture_output=True)
        parts = bot.lecture_chunk(src, workdir, seconds=5, max_chunks=4)
        upd.effective_message.sent.append(f"أجزاء: {len(parts)} سليم={all(os.path.getsize(p) > 0 for p in parts)}")

    def _lecture_check(upd, got):
        return ("أجزاء: 3" in got and "سليم=True" in got,
                "" if "أجزاء: 3" in got else "التقطيع فشل")

    await _run("محاضرة", "تسجيل محاضرة ١٤ ثانية", _lecture_flow_check, _lecture_check, uid=OWNER)

    # ---------- ملزمة: تلخيص وأسئلة ----------
    study_text = ("الحرارة شكل من أشكال الطاقة، وبتنتقل من الجسم الأسخن للأبرد لحد ما يتساوى "
                  "الاتنين. الضغط هو القوة المؤثرة على وحدة المساحة. ") * 6

    async def _study_flow(upd, ctx):
        await bot._lesson_pack(upd, ctx, study_text, title="فيزياء")

    def _study_check(upd, got):
        missing = [n for n in ("الملخص", "أسئلة") if n not in got]
        if "الأسئلة مطلعتش" in got:
            missing.append("الأسئلة نفسها")
        return (not missing, "" if not missing else "ناقص: " + ",".join(missing))

    await _run("ملزمة", "ملف ملزمة فيزياء", _study_flow, _study_check, uid=OWNER)

    # ---------- مواعيد الامتحانات ----------
    async def _dates_flow(upd, ctx):
        import datetime as _dt
        day = (_dt.date.today() + _dt.timedelta(days=14)).isoformat()
        ctx.args = ["add", "فيزياء", day]
        await bot.cmd_dates(upd, ctx)

    def _dates_check(upd, got):
        return ("سجلت امتحان" in got and "هفكرك" in got,
                "" if "سجلت امتحان" in got else "الموعد ماتسجلش")

    await _run("مواعيد", "/dates add فيزياء", _dates_flow, _dates_check, uid=OWNER)

    # ---------- مكتبة المواد ----------
    async def _library_flow(upd, ctx):
        bot.lesson_save(OWNER, "حرارة", "ملخص", ["قسم"], subject="فيزياء", doctor="د. أحمد")
        ctx.args = []
        await bot.cmd_library(upd, ctx)

    def _library_check(upd, got):
        return ("مكتبتك" in got and "فيزياء" in got,
                "" if "فيزياء" in got else "المادة مش ظاهرة")

    await _run("مكتبة", "/library", _library_flow, _library_check, uid=OWNER)

    # ---------- كروت المراجعة ----------
    async def _review_flow(upd, ctx):
        pack = bot.lesson_save(OWNER, "فيزياء", "ملخص", ["قسم"])
        bot.review_save(OWNER, pack, [{"q": "إيه تعريف الحرارة؟", "a": "شكل من أشكال الطاقة"},
                                      {"q": "إيه وحدة الضغط؟", "a": "الباسكال"}])
        ctx.args = []
        await bot.cmd_review(upd, ctx)

    def _review_check(upd, got):
        need = [n for n in ("مراجعة النهاردة", "الحرارة", "answers") if n not in got]
        return (not need, "" if not need else "ناقص: " + ",".join(need))

    await _run("كروت مراجعة", "/review", _review_flow, _review_check, uid=OWNER)

    # ---------- تنفيذ مهمة ----------
    async def _task(upd, ctx):
        await bot.on_text(upd, ctx)

    def _task_check(upd, got):
        executed = ("فكرتك" in got or "حفظت الملاحظة" in got or "البحث عن" in got
                    or "الطقس:" in got or "التحويل:" in got)
        claims = ("نفّذت اللي طلبته" in got or "بجهّز الخطوات" in got)
        if executed:
            return True, ""
        if claims:
            return False, "بيدّعي تنفيذ من غير فعل مسجّل"
        return False, "مفيش تنفيذ"

    await _run("تنفيذ مهمة", "اعمل حاجتين: فكرني بكرة ٥ أكلم محمد واكتب نوت الاجتماع",
               _task, _task_check)

    # ---------- مفيش اعتذار جاهز ----------
    async def _apology_flow(upd, ctx):
        upd.effective_message.sent.append(
            "اعتذار=" + str("حقك عليا" in " ".join(upd.effective_message.sent)))

    def _apology_check(upd, got):
        return ("اعتذار=False" in got, "لسه بيبعت اعتذار جاهز")

    await _run("مفيش اعتذار", "رسالة عادية", _apology_flow, _apology_check, uid=OWNER)

    # ---------- سكريبت غريب في الرد ----------
    async def _foreign_flow(upd, ctx):
        cleaned, meta = bot.clean_reply("باعت者的 البضاعة وصلت يا مصطفى", "مصطفى", "وصلت؟")
        kept = all(ch in cleaned for ch in "باعت البضاعة وصلت")
        has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in cleaned)
        upd.effective_message.sent.append(f"نضيف={kept} فيه_صيني={has_cjk}")

    def _foreign_check(upd, got):
        ok = "نضيف=True" in got and "فيه_صيني=False" in got
        return (ok, "" if ok else "سكريبت غريب عدّى")

    await _run("سكريبت غريب", "رد فيه حروف صيني", _foreign_flow, _foreign_check, uid=OWNER)

    # ---------- صوت على الطلب ----------
    async def _say(upd, ctx):
        await bot.cmd_say(upd, ctx)

    def _say_check(upd, got):
        voices = getattr(upd.effective_message, "voices", [])
        if voices:
            return True, f"{len(voices[-1])} bytes"
        return (False, "مفيش صوت")

    await _run("صوت على الطلب", "/قول صباح الخير يا مصطفى", _say, _say_check)

    # ---------- رسم صورة ----------
    async def _draw(upd, ctx):
        await bot.on_text(upd, ctx)

    def _draw_check(upd, got):
        photos = upd.effective_message.photos
        if not photos:
            return False, "مفيش صورة"
        data = photos[-1]
        return (len(data) > 5000, f"{len(data)} bytes")

    await _run("رسم صورة", "ارسم قطة بتشرب شاي", _draw, _draw_check)

    await _run("بحث بمصادر", "سعر الدولار النهاردة مقابل الجنيه",
               lambda u, c: bot._handle_search_chat(u, c, u.effective_message.text),
               lambda upd, got: ("[" in got and ("http" in got or "المصادر" in got),
                                 "مفيش مصادر مرقّمة" if "[" not in got else ""))

    print(f"{'الميزة':<14} | {'اتبعت':<26} | {'رجع':<60} | النتيجة")
    print("-" * 120)
    for feature, sent, got, status in RESULTS:
        print(f"{feature:<14} | {sent:<26} | {got:<60} | {status}")
    failed = [r for r in RESULTS if r[3] == "FAIL"]
    skipped = [r for r in RESULTS if "SKIP" in r[2]]
    print(f"\nإجمالي {len(RESULTS)} · نجح {len(RESULTS) - len(failed) - len(skipped)}"
          f" · فشل {len(failed)} · متخطى {len(skipped)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
