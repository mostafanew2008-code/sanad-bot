"""سكريبت غريب في الرد + وضع المهام اللي بيعلن ومش بينفّذ.

الحالتين من الهوست: «باعت者的» (صيني جوه جملة عربية)، و«بجهّز الخطوات… مفيش تنفيذ».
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

# ---------------------------------------------------------------- 1) سكريبت غريب
out, meta = bot.clean_reply("باعت者的 البضاعة وصلت يا مصطفى", "مصطفى", "وصلت؟")
assert "者" not in out and "的" not in out, out
assert "باعت" in out and "البضاعة وصلت" in out, out
assert meta["reason"] == "foreign" or meta["removed"] is True, meta

for bad, script in (("Привет يا صاحبي", "русский"), ("नमस्ते يا صاحبي", "hindi"),
                    ("สวัสดีครับ يا صاحبي", "thai")):
    cleaned, _ = bot.clean_reply(bad, "مصطفى", "ازيك")
    for ch in bad:
        if ch.isalpha() and not bot._allowed_letter(ch):
            assert ch not in cleaned, (script, cleaned)

# العربي واللاتيني والرموز بتفضل زي ما هي
keep = "الضغط = القوة ÷ المساحة، و F = ma"
cleaned, _ = bot.clean_reply(keep, "مصطفى", "اشرح")
assert cleaned == keep, cleaned
assert bot._strip_foreign_letters("عادي ١٢٣ ✅") == ("عادي ١٢٣ ✅", 0)

# ---------------------------------------------------------------- 2) أدوات المهام
assert bot.task_tool_name("تذكير") == "remind"
assert bot.task_tool_name("Remind") == "remind"
assert bot.task_tool_name("نوت") == "note"
assert bot.task_tool_name("حاجة غريبة") == ""

settings = harness.SETTINGS
line = asyncio.run(bot._run_task_step(settings, harness.OWNER, {"tool": "حاجة غريبة"}))
assert "مش عارف أنفّذ" in line, line

line = asyncio.run(bot._run_task_step(settings, harness.OWNER,
                                      {"tool": "تذكير", "text": "أكلم محمد", "when": "بكرة 5"}))
assert "فكرتك" in line, line


# ---------------------------------------------------------------- 3) المسار الكامل
def planner(plan_json: str):
    """أول نداء (التخطيط) بيرجع JSON، وأي نداء تاني بيرجع كلام عربي عادي."""
    state = {"n": 0}

    async def _chat(settings, system, convo, prompt, **kw):
        state["n"] += 1
        if state["n"] == 1:
            return SimpleNamespace(text=plan_json)
        return SimpleNamespace(text="تمام يا مصطفى، أنا معاك.")

    return _chat


plan_only = planner('{"steps": [{"tool": "حاجة غريبة", "text": "حاجة"}]}')
plan_arabic = planner('{"steps": [{"tool": "تذكير", "text": "أكلم محمد", "when": "بكرة 5"}]}')


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)

    bot.chat = plan_only
    vague = "اعمل حاجتين: أظبط الحاجة دي وشوف الموضوع"
    upd = harness.Upd(harness.OWNER, vague)
    await bot._handle_task(upd, ctx, vague)
    out = " ".join(upd.effective_message.sent)
    assert "نفّذت اللي طلبته" not in out, out[:200]
    # مفيش ادعاء تنفيذ، ومفيش أثر لفعل حصل
    assert "نفّذت اللي طلبته" not in out, out[:200]
    assert "فكرتك" not in out and "حفظت الملاحظة" not in out, out[:200]

    bot.chat = plan_arabic
    ok = harness.Upd(harness.OWNER, "اعمل حاجتين: فكرني بكرة أكلم محمد")
    await bot._handle_task(ok, ctx, "اعمل حاجتين: فكرني بكرة أكلم محمد")
    ok_out = " ".join(ok.effective_message.sent)
    assert "نفّذت اللي طلبته" in ok_out and "فكرتك" in ok_out, ok_out[:300]
    with bot._lock:
        rows = bot._db().execute("SELECT text FROM reminders WHERE user_id = ?",
                                 (harness.OWNER,)).fetchall()
    assert rows, "مفيش تذكير اتسجل فعلًا"
    print("PASS: السكريبت الغريب بيتشال، والمهام ما بتدّعيش تنفيذ من غير تنفيذ")


asyncio.run(main())
