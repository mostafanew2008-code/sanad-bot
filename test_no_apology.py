"""مفيش اعتذار جاهز بدل رد: لو التنضيف فضّى الرد، بنبعت اللي الموديل قاله فعلًا.

الحالة الحقيقية: مستخدم بعت رسالة عادية الساعة ٧:٢٦ وردّه «حقك عليا، مش قادر أرد على ده بالعربي».
"""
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
APOLOGY = "حقك عليا"

# ---------------------------------------------------------------- 1) الإنقاذ نفسه
out, ok = bot._salvage_reply("Good morning, Mostafa. How are you?", "مصطفى", "صباح الخير")
assert ok and "Good morning" in out, (out, ok)
out, ok = bot._salvage_reply("• نقطة أولى\n• نقطة تانية", "مصطفى", "قولي حاجة")
assert ok and "•" not in out and "نقطة أولى" in out, (out, ok)
out, ok = bot._salvage_reply("", "مصطفى", "ازيك")
assert ok is False and out == ""
out, ok = bot._salvage_reply("هات [رابط الدعوة هنا]", "مصطفى", "هات اللينك")
assert ok is False or "[" not in out, (out, ok)


# ---------------------------------------------------------------- 2) المسار الكامل
async def english_only(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text="Sure, here is the answer you asked for.")


async def empty_after_clean(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text="• حاجة\n• حاجة تانية")


async def truly_empty(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text="")


async def run(chat_fn, text: str = "صباح الخير يا سند") -> str:
    bot.chat = chat_fn
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, text)
    await bot.on_text(upd, ctx)
    return " ".join(upd.effective_message.sent)


async def main() -> None:
    # إنجليزي على رسالة عربية: بنبعت الرد بدل الاعتذار
    out = await run(english_only)
    assert APOLOGY not in out, out[:200]
    assert "here is the answer" in out, out[:200]

    # قايمة اتفضّت: المحتوى يوصل من غير علامات
    out = await run(empty_after_clean)
    assert APOLOGY not in out, out[:200]
    assert "حاجة" in out, out[:200]

    # رد فاضي فعلًا: مفيش اعتذار جاهز برضه
    out = await run(truly_empty)
    assert APOLOGY not in out, out[:200]
    print("PASS: مفيش اعتذار جاهز — الرد الحقيقي بيوصل أو بنقول اللي حصل")


asyncio.run(main())
