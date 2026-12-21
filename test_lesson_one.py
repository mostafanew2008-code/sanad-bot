"""ملزمة قصيرة (قسم واحد): الملخص والأسئلة نداءين مستقلين، والأسئلة مستحيل تضيع.

الحالة من الهوست: الرد رجع ملخص مقطوع من غير أسئلة، والفحص المحلي كان بيعدّي.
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
assert len(bot.lesson_split(short)) == 1

CALLS: list[str] = []


def chat_factory(summary: str, questions: str):
    async def _chat(settings, system, convo, prompt, **kw):
        CALLS.append(system)
        if system == bot.LESSON_QUESTIONS_SYSTEM:
            return SimpleNamespace(text=questions)
        if system == bot.LESSON_SUMMARY_SYSTEM:
            return SimpleNamespace(text=summary)
        return SimpleNamespace(text="")
    return _chat


async def run(text: str = short, title: str = "فيزياء") -> str:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ملزمة")
    await bot._lesson_pack(upd, ctx, text, title=title)
    return " ".join(upd.effective_message.sent)


async def main() -> None:
    # 1) الحالة العادية: ملخص وأسئلة في رسالتين
    CALLS.clear()
    bot.chat = chat_factory("القطعة بتوضح الحرارة والضغط.", "س: إيه الحرارة؟\nج: طاقة.\n"
                                                             "س: إيه الضغط؟\nج: قوة على مساحة.")
    out = await run()
    assert CALLS.count(bot.LESSON_SUMMARY_SYSTEM) == 1, CALLS
    assert CALLS.count(bot.LESSON_QUESTIONS_SYSTEM) == 1, CALLS
    assert "الملخص" in out and "أسئلة" in out, out[:300]
    assert "إيه الحرارة" in out, out[:300]

    # 2) ملخص طويل مقطوع من غير أسئلة — الأسئلة لازم تيجي برضه (ده اللي وقع على الهوست)
    CALLS.clear()
    bot.chat = chat_factory("الملخص: القطعة بتوضح مفهومين أساسيين في الفيزياء هما الحرارة",
                            "س: إيه الحرارة؟\nج: شكل من أشكال الطاقة.")
    out2 = await run(title="تاني")
    assert "إيه الحرارة" in out2, out2[:400]
    assert "الأسئلة مطلعتش" not in out2, out2[:400]

    # 3) الأسئلة نفسها فشلت بعد المحاولات: بيقولها صريحة
    CALLS.clear()
    bot.chat = chat_factory("الملخص: الحرارة والضغط.", "")
    out3 = await run(title="تالت")
    assert "الأسئلة مطلعتش" in out3, out3[:400]
    assert CALLS.count(bot.LESSON_QUESTIONS_SYSTEM) == bot.LESSON_SECTION_TRIES, CALLS

    # 4) النص الطويل لسه على مسار الأقسام المتعددة (ومش بيستخدم نداء الأسئلة المستقل)
    long_text = "\n\n".join([short for _ in range(4)])
    assert len(bot.lesson_split(long_text)) > 1
    print("PASS: الملزمة القصيرة بتطلع ملخص وأسئلة، والأسئلة مش بتضيع مع ملخص مقطوع")


asyncio.run(main())
