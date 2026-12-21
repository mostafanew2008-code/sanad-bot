"""محاضرة صوتية: تقطيع ffmpeg، تفريغ كل جزء، وبعدها الملخص والأسئلة."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())


def tone(seconds: int = 20) -> bytes:
    exe = bot.lecture_ffmpeg()
    path = os.path.join(tempfile.mkdtemp(), "tone.mp3")
    subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "libmp3lame",
                    "-ar", "16000", "-ac", "1", path], check=False, capture_output=True)
    return open(path, "rb").read()


# ---------------------------------------------------------------- 1) التقطيع
assert bot.lecture_ffmpeg(), "ffmpeg مش موجود"
data = tone(20)
workdir = tempfile.mkdtemp()
src = os.path.join(workdir, "lecture.mp3")
open(src, "wb").write(data)
parts = bot.lecture_chunk(src, workdir, seconds=6, max_chunks=4)
assert len(parts) == 4, len(parts)
assert all(os.path.getsize(p) > 0 for p in parts), "جزء فاضي"
assert [os.path.basename(p) for p in parts] == sorted(os.path.basename(p) for p in parts)
assert len(bot.lecture_chunk(src, workdir, seconds=6, max_chunks=2)) == 2   # الحد شغال
assert bot.lecture_chunk("/tmp/does-not-exist.mp3", workdir) == []

# ---------------------------------------------------------------- 2) التفريغ والمسار
CALLS: list[str] = []


async def fake_chat(settings, system, convo, prompt, **kw):
    CALLS.append(system)
    if system == bot.LECTURE_ASR_SYSTEM:
        return SimpleNamespace(text="الدكتور بيشرح قانون نيوتن التاني. " * 6)
    if system == bot.LESSON_ONE_SYSTEM:
        return SimpleNamespace(text="الملخص: الحرارة والضغط.\n"
                                "أهم النقاط:\n1. الحرارة طاقة\n"
                                "أسئلة:\nس: إيه الحرارة؟\nج: طاقة.")
    if system == bot.LESSON_SUMMARY_SYSTEM:
        return SimpleNamespace(text="الملخص: قانون نيوتن التاني.")
    return SimpleNamespace(text="أهم النقاط:\n1. القوة = الكتلة × العجلة\nأسئلة:\nس: إيه القانون؟\nج: F=ma")


bot.chat = fake_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "محاضرة")
    text = await bot._lecture_transcribe(upd, ctx, parts)
    assert text.count("(الجزء") == 4, text.count("(الجزء")
    assert "نيوتن" in text
    assert len([c for c in CALLS if c == bot.LECTURE_ASR_SYSTEM]) == 4

    CALLS.clear()
    voice = SimpleNamespace(file_id="f1", duration=20, file_size=len(data), mime_type="audio/mpeg")
    upd2 = harness.Upd(harness.OWNER, "محاضرة")
    await bot._lecture_flow(upd2, ctx, voice, data, "audio/mpeg")
    out = " ".join(upd2.effective_message.sent)
    assert "بسمع المحاضرة" in out, out[:200]
    assert "الملخص" in out and "أهم النقاط" in out, out[:300]
    docs = getattr(upd2.effective_message, "docs", [])
    assert docs and docs[0][0].endswith(".txt"), docs[:1]
    assert "نيوتن".encode() in docs[0][1], "التفريغ مش في الملف"

    # تسجيل مش مفهوم: رد صريح من غير كلام كداب
    async def silent(settings, system, convo, prompt, **kw):
        return SimpleNamespace(text="(مفيش كلام)")
    bot.chat = silent
    upd3 = harness.Upd(harness.OWNER, "محاضرة")
    await bot._lecture_flow(upd3, ctx, voice, data, "audio/mpeg")
    out3 = " ".join(upd3.effective_message.sent)
    assert "مطلعش كلام مفهوم" in out3, out3[:200]
    # باقي محاضرة: بيتكمّل على اللي قبلها في نفس الملزمة
    import time as _time
    bot._LECTURE_PENDING[harness.OWNER] = ("(الجزء 1)\nالدكتور شرح الحرارة.", _time.time())
    bot.chat = fake_chat
    upd4 = harness.Upd(harness.OWNER, "محاضرة")
    await bot._lecture_flow(upd4, ctx, voice, data, "audio/mpeg")
    docs4 = getattr(upd4.effective_message, "docs", [])
    assert docs4 and "الدكتور شرح الحرارة" in docs4[0][1].decode("utf-8"), "الباقي مااتكمّلش"
    assert harness.OWNER not in bot._LECTURE_PENDING, "البند المعلّق ماتنضفش"
    print("PASS: المحاضرة بتتقسم وتتفّرغ وتطلع ملخص وأسئلة")


asyncio.run(main())
