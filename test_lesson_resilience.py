"""ملزمة: قسم بيرجع 503 بيتعاد، ولو فشل بيتقال للطالب ومش بيتحسب.

الحالة اللي وصلت من الهوست: قسم ٢ رجع 503، والكود كمّل، والرد قال «أقسام: 4»
من غير ما يقول إن قسم ناقص.
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())
bot.LESSON_SECTION_BACKOFF = 0.01        # الاختبار مايستناش

text = "\n\n".join([f"فقرة {i} عن الضغط والحرارة في الفيزياء. " * 14 for i in range(1, 13)])
sections = bot.lesson_split(text)
assert len(sections) >= 3, len(sections)

CALLS: list[tuple[str, int]] = []


async def chat_503_twice(settings, system, convo, prompt, **kw):
    """قسم ٢ بيرجع 503 مرتين وبعدين بينجح؛ قسم ٣ بيفشل دايماً."""
    if system == bot.LESSON_SUMMARY_SYSTEM:
        return SimpleNamespace(text="الملخص: الحرارة والضغط.")
    index = int(prompt.split("القسم ")[1].split(" ")[0])
    CALLS.append((system, index))
    tries = sum(1 for s, i in CALLS if i == index)
    if index == 2 and tries <= 2:
        raise RuntimeError("503")
    if index == 3:
        raise RuntimeError("503")
    return SimpleNamespace(text=f"أهم النقاط:\n1. نقطة القسم {index}\nأسئلة:\nس: سؤال؟\nج: جواب.")


bot.chat = chat_503_twice


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ملزمة")
    t0 = time.monotonic()
    await bot._lesson_pack(upd, ctx, text, title="فيزياء")
    elapsed = time.monotonic() - t0
    out = " ".join(upd.effective_message.sent)

    # القسم ٢ اتعاد له لحد ما نجح
    assert sum(1 for s, i in CALLS if i == 2) == 3, [i for _, i in CALLS]
    # القسم ٣ اتحاول له ٣ مرات وبعدين اتعلن إنه ناقص
    assert sum(1 for s, i in CALLS if i == 3) == bot.LESSON_SECTION_TRIES
    # الرد بيقول بالظبط إيه اللي مطلعش
    assert "مطلعش" in out and "٣" in out, out[:300]
    # ومفيش عدّ بيدّعي إن كل الأقسام طلعت
    assert "بكل أقسامها" not in out, out[-200:]
    assert "من" in out, out[-200:]

    # الأقسام بتشتغل مع بعض: الزمن أقل من مجموع النداءات
    assert elapsed < 1.5, elapsed

    # والملزمة اتخزنت رغم النقص
    saved = bot.lesson_packs(harness.OWNER)
    assert saved and saved[0]["title"] == "فيزياء", saved

    # الحالة الكاملة: كل الأقسام طلعت
    async def all_good(settings, system, convo, prompt, **kw):
        if system == bot.LESSON_SUMMARY_SYSTEM:
            return SimpleNamespace(text="ملخص.")
        return SimpleNamespace(text="أهم النقاط:\n1. نقطة")
    bot.chat = all_good
    ok = harness.Upd(harness.OWNER, "ملزمة")
    await bot._lesson_pack(ok, ctx, text, title="كيمياء")
    ok_out = " ".join(ok.effective_message.sent)
    assert "بكل أقسامها" in ok_out, ok_out[-200:]
    print("PASS: القسم اللي بيفشل بيتعاد، ولو فشل بيتقال ومش بيتحسب")


asyncio.run(main())
