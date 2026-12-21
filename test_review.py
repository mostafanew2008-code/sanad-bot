"""كروت المراجعة: بتتطلع من الملزمة، بتفتح كل يومين، والإجابات بعد ما يجاوب."""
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
OWNER = harness.OWNER

# ---------------------------------------------------------------- 1) قراءة JSON
good = '{"cards": [{"q": "إيه تعريف الحرارة؟", "a": "شكل من أشكال الطاقة"}, ' \
       '{"q": "إيه وحدة الضغط؟", "a": "الباسكال"}]}'
cards = bot.review_parse_cards(good)
assert len(cards) == 2 and cards[0]["a"].startswith("شكل"), cards
assert bot.review_parse_cards("معلش مش قادر") == []
assert bot.review_parse_cards('كلام حوالين {"cards": [{"q": "سؤال طويل كفاية", "a": "جواب"}]} تاني') \
    == [{"q": "سؤال طويل كفاية", "a": "جواب"}]
assert bot.review_parse_cards('{"cards": [{"q": "قصير", "a": "جواب"}]}') == []   # سؤال فاضي

# ---------------------------------------------------------------- 2) الحفظ والاستحقاق
pack = bot.lesson_save(OWNER, "فيزياء", "ملخص", ["قسم"])
made = bot.review_save(OWNER, pack, cards)
assert made == 2 and bot.review_count(OWNER) == 2
due = bot.review_due(OWNER)
assert len(due) == 2, due
bot.review_mark(OWNER, [due[0]["id"]])
assert len(bot.review_due(OWNER)) == 1                       # واحد اتراجع، واحد لسه
assert bot.review_count(910000888) == 0

# ---------------------------------------------------------------- 3) الأمر
async def fake_chat(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text=good)


bot.chat = fake_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(OWNER, "/review")
    await bot.cmd_review(upd, ctx)
    out = " ".join(upd.effective_message.sent)
    assert "مراجعة النهاردة" in out, out[:200]
    assert "إيه وحدة الضغط" in out, out[:200]      # الكارت اللي لسه مستحق
    assert "الباسكال" not in out, out[:200]           # الإجابة نفسها مش بتتبعت مع السؤال
    assert bot._REVIEW_PENDING.get(OWNER), "مفيش كروت معلّقة"

    # كروت من ملزمة جديدة
    bot.chat = fake_chat
    pack2 = bot.lesson_save(OWNER, "كيمياء", "ملخص", ["قسم"])
    n = await bot.review_make_cards(upd, ctx, OWNER, pack2, "نص الملزمة عن الحرارة")
    assert n == 2, n

    ctx.args = ["answers"]
    answers = harness.Upd(OWNER, "/review answers")
    await bot.cmd_review(answers, ctx)
    a_out = " ".join(answers.effective_message.sent)
    assert "الإجابات" in a_out and "الباسكال" in a_out, a_out[:300]
    assert OWNER not in bot._REVIEW_PENDING, "البند المعلّق ماتنضفش"

    # الكروت اللي اتجاوبت مش بترجع تاني، والكروت الجديدة هي اللي بتظهر
    ctx.args = []
    again = harness.Upd(OWNER, "/review")
    await bot.cmd_review(again, ctx)
    g_out = " ".join(again.effective_message.sent)
    assert "مراجعة النهاردة" in g_out, g_out[:200]
    assert "الباسكال" not in g_out, g_out[:200]
    shown = bot._REVIEW_PENDING.get(OWNER, [])
    answered = {row["id"] for row in bot.review_due(OWNER)} - set(shown)
    assert answered == set(), answered        # اللي اتجاوب مش مستحق

    # ولما مفيش كروت خالص
    with bot._lock:
        bot._db().execute("UPDATE review_cards SET due_at = '2099-01-01T00:00:00+02:00'"
                          " WHERE owner_id = ?", (OWNER,))
        bot._db().commit()
    empty = harness.Upd(OWNER, "/review")
    await bot.cmd_review(empty, ctx)
    e_out = " ".join(empty.effective_message.sent)
    assert "مفيش كروت مستحقة" in e_out, e_out[:200]
    print("PASS: كروت المراجعة بتتطلع وبتفتح وتتراجع")


asyncio.run(main())
