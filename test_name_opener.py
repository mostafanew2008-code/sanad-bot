"""مفيش نداء بالاسم ولا اسم لاتيني في الرد — «سامعك يا Mostafa» كانت جملة من البرومبت."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

# 1) البرومبت: مفيش أمر بالمناداة بالاسم، وفيه منع صريح
prompt = bot.chat_system(user_name="مصطفى", mode=None, extra="")
assert "نادي اللي بتكلمه باسمه بس، والدلع" not in prompt
assert "ممنوع تنادي اللي بتكلمه باسمه" in prompt
assert "قول يا مصطفى" not in prompt

# 2) الاسم اللاتيني مش بيوصل للمستخدم لا لاتيني ولا في نداء
out, _ = bot.clean_reply("سامعك يا Mostafa", "مصطفى", "ازيك")
assert "Mostafa" not in out and "مصطفى" not in out, out
assert "سامعك" in out, out

# 3) لو الرد كله لاتيني واتحوّل، الاسم مش بيرجع لاتيني في أي مسار
for raw in ("Mostafa, how are you?", "قول يا Mostafa", "أهلاً Mostafa!"):
    cleaned, _ = bot.clean_reply(raw, "مصطفى", "ازيك")
    assert "Mostafa" not in cleaned, (raw, cleaned)

print("PASS: مفيش أمر بالمناداة بالاسم، والاسم اللاتيني بيتحوّل عربي")

# 4) الحزام الميكانيكي: نداء الاسم في أول الرد بيتشال والباقي بيفضل
cases = [
    ("سامعك يا مصطفى، قول لي إيه اللي محتاجه", "قول لي إيه اللي محتاجه"),
    ("أهلاً يا مصطفى! الدرس جاهز", "الدرس جاهز"),
    ("يا مصطفى، خد بالك من الوقت", "خد بالك من الوقت"),
    ("مصطفى، الملف اتحفظ", "الملف اتحفظ"),
    ("تمام يا مصطفى", "تمام"),                     # النداء بيتشال والكلام بيفضل
    ("مصطفى", "مصطفى"),                            # الرد كله اسم → مايتفضّاش
    ("وأنا فخور بيك يا مصطفى، ربنا يخليك", "وأنا فخور بيك، ربنا يخليك"),
]
for raw, want in cases:
    got, hit = bot._strip_name_opener(raw, "مصطفى")
    assert got == want, (raw, got, want, hit)
    assert hit == (raw != want), (raw, hit)

# 5) من أول الرد الكامل (clean_reply): الاسم مش بيوصل للمستخدم
out, info = bot.clean_reply("سامعك يا مصطفى، قول لي إيه اللي محتاجه", "مصطفى", "ازيك")
assert "مصطفى" not in out, out
assert "قول لي إيه اللي محتاجه" in out, out
assert info["name_opener"] is True, info

print("PASS: نداء الاسم في أول الرد بيتشال ميكانيكيًا والباقي بيفضل")


# 6) من الآخر: موديل بيرد باسمه → اللي بيتبعت للمستخدم من غير اسم
import asyncio  # noqa: E402
from types import SimpleNamespace  # noqa: E402


async def named_chat(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text="سامعك يا مصطفى، قول لي إيه اللي محتاجه")


async def e2e() -> None:
    bot.chat = named_chat
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ازيك يا سند")
    await bot.on_text(upd, ctx)
    out = " ".join(upd.effective_message.sent)
    assert out.strip(), "مفيش رد خالص"
    assert "مصطفى" not in out and "Mostafa" not in out, out
    assert "محتاجه" in out or "قول" in out, out


asyncio.run(e2e())
print("PASS: الرد اللي بيبدأ باسمه بيوصل من غير الاسم")
