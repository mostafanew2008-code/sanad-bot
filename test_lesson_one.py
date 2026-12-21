"""ملزمة قصيرة (قسم واحد): لازم تطلع ملخص + نقاط + أسئلة، ولو الأسئلة ناقصة بتتعاد.

الحالة من الهوست: «قريت ٧٤٤ حرف، هقسّمها ١ قسم…» ورجع ملخص من غير أسئلة.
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
bot.LESSON_SECTION_BACKOFF = 0.01

short = ("الحرارة شكل من أشكال الطاقة، وبتنتقل من الجسم الأسخن للأبرد. "
         "الضغط هو القوة المؤثرة على وحدة المساحة. " * 6)
assert len(short) < 900
assert len(bot.lesson_split(short)) == 1, len(bot.lesson_split(short))

CALLS: list[str] = []


async def summary_only(settings, system, convo, prompt, **kw):
    """بيرجع ملخص من غير أسئلة — زي اللي حصل على الهوست."""
    CALLS.append(system)
    if system == bot.LESSON_ONE_SYSTEM and len(CALLS) == 1:
        return SimpleNamespace(text="الملخص: الحرارة والضغط.")
    return SimpleNamespace(text="الملخص: الحرارة والضغط.\nأهم النقاط:\n1. الحرارة طاقة\n"
                                "أسئلة:\nس: إيه تعريف الحرارة؟\nج: شكل من أشكال الطاقة.")


bot.chat = summary_only


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ملزمة")
    await bot._lesson_pack(upd, ctx, short, title="فيزياء")
    out = " ".join(upd.effective_message.sent)
    # نداء واحد للقسم الواحد، وبعده محاولة تانية لأن الأولى مفيهاش أسئلة
    assert CALLS.count(bot.LESSON_ONE_SYSTEM) == 2, CALLS
    assert bot.LESSON_SUMMARY_SYSTEM not in CALLS, CALLS     # مفيش نداء ملخص منفصل
    assert "أسئلة" in out and "تعريف الحرارة" in out, out[:400]
    assert "١ قسم" in out, out[:200]

    # لو لسه مفيهاش أسئلة بعد المحاولات: بيقولها صريحة
    async def never_questions(settings, system, convo, prompt, **kw):
        CALLS.append(system)
        return SimpleNamespace(text="الملخص: الحرارة والضغط.")

    bot.chat = never_questions
    CALLS.clear()
    bad = harness.Upd(harness.OWNER, "ملزمة")
    await bot._lesson_pack(bad, ctx, short, title="تاني")
    b_out = " ".join(bad.effective_message.sent)
    assert "الأسئلة مطلعتش" in b_out, b_out[:300]
    assert CALLS.count(bot.LESSON_ONE_SYSTEM) == bot.LESSON_SECTION_TRIES, CALLS

    # النص الطويل لسه بيمشي على مسار الأقسام المتعددة
    long_text = "\n\n".join([short for _ in range(4)])
    assert len(bot.lesson_split(long_text)) > 1
    print("PASS: الملزمة القصيرة بتطلع أسئلة في نداء واحد، وإلا بتقولها")


asyncio.run(main())
