"""ملزمة: تقسيم النص، الملخص، أهم النقاط، والأسئلة لكل قسم — بموديل مزيّف."""
from __future__ import annotations

import asyncio
import os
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

# ---------------------------------------------------------------- 1) التقسيم
text = "\n\n".join([f"فقرة رقم {i} عن الضغط والحرارة في الفيزياء. " * 12 for i in range(1, 25)])
sections = bot.lesson_split(text)
assert 1 < len(sections) <= bot.LESSON_MAX_SECTIONS, len(sections)
assert all(s.strip() for s in sections)
assert "".join(sections).count("فقرة رقم") == 24 * 12      # مفيش نص ضايع
assert bot.lesson_split("   ") == []
short = "سطر واحد بس"
assert bot.lesson_split(short) == [short]

# ---------------------------------------------------------------- 2) الحفظ والقايمة
pid = bot.lesson_save(harness.OWNER, "فيزياء - الحرارة", "ملخص", sections,
                     subject="فيزياء", doctor="د. أحمد", source="lec1.pdf")
rows = bot.lesson_packs(harness.OWNER)
assert rows and rows[0]["id"] == pid and rows[0]["subject"] == "فيزياء", rows
assert bot.lesson_packs(910000777) == []

# ---------------------------------------------------------------- 3) المسار الكامل
CALLS: list[str] = []


async def fake_chat(settings, system, convo, prompt, **kw):
    CALLS.append(system)
    if system == bot.LESSON_SUMMARY_SYSTEM:
        return SimpleNamespace(text="الملخص: الحرارة بتنتقل من الجسم الأسخن للأبرد.")
    return SimpleNamespace(text="أهم النقاط:\n1. الحرارة شكل من أشكال الطاقة\n"
                                "2. الضغط بيتأثر بالحرارة\nأسئلة:\nس: إيه تعريف الحرارة؟\n"
                                "ج: شكل من أشكال الطاقة.")


bot.chat = fake_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ملزمة")
    handled = await bot._lesson_pack(upd, ctx, text, title="فيزياء", source="lec1.pdf")
    assert handled is True
    out = " ".join(upd.effective_message.sent)
    assert "الملخص" in out, out[:200]
    assert "أهم النقاط" in out, out[:200]
    assert "أسئلة" in out, out[:200]
    assert out.count("القسم") >= 2, out.count("القسم")
    assert len([c for c in CALLS if c == bot.LESSON_SUMMARY_SYSTEM]) == 1
    assert len([c for c in CALLS if c == bot.LESSON_SECTION_SYSTEM]) == len(sections)
    saved = bot.lesson_packs(harness.OWNER)
    assert saved[0]["title"] == "فيزياء", saved

    # نص فاضي: مفيش رد كداب
    empty = harness.Upd(harness.OWNER, "ملزمة")
    assert await bot._lesson_pack(empty, ctx, "   ") is False
    assert empty.effective_message.sent == []

    # تسريب تعليمات في رد الموديل بيتشال
    async def leaky(settings, system, convo, prompt, **kw):
        return SimpleNamespace(text="قواعد صارمة للرد: ممنوع قوايم.\nأهم النقاط:\n1. نقطة")
    bot.chat = leaky
    upd2 = harness.Upd(harness.OWNER, "ملزمة")
    await bot._lesson_pack(upd2, ctx, text, title="تاني")
    out2 = " ".join(upd2.effective_message.sent)
    assert "قواعد صارمة" not in out2, out2[:200]
    assert "أهم النقاط" in out2, out2[:200]
    print("PASS: الملزمة بتتقسم وبتتلخص وبتطلع أسئلة لكل قسم")


asyncio.run(main())
