"""تسريب تعليمات النظام في الرد: لازم يتشال، والرد يفضل كلام طبيعي.

الحالة اللي وصلت من الهوست: رد الدفء رجّع «إلا لو المستخدم زعلان فعلًا» من البرومبت.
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
SYSTEM = bot.chat_system(user_name="مصطفى", mode=bot.get_persona(harness.OWNER),
                         extra=bot.persona_style(harness.OWNER))

# 1) الكاشف: جملة حرفية من البرومبت = تسريب
assert bot._prompt_echo("كلام عادي. إلا لو المستخدم زعلان فعلًا، وساعتها جملة واحدة بس.", SYSTEM)
assert bot._prompt_echo("رد عادي", SYSTEM) is False
assert bot._prompt_echo("أنا فخور بيك يا مصطفى، ربنا يخليك 🤍", SYSTEM) is False
assert bot._prompt_echo("", SYSTEM) is False

# 2) التنضيف: النص الغريب بيتشال والدفء بيفضل
body, hit = bot._strip_prompt_echo(
    "أنا فخور بيك يا مصطفى 🤍\nإلا لو المستخدم زعلان فعلًا، وساعتها جملة واحدة بس.", SYSTEM)
assert hit is True
assert "زعلان" not in body, body
assert "فخور بيك" in body, body

# 3) لو الرد كله تعليمات، بيتفضّى (وبعدها _answer بيعمل محاولة تانية)
body, hit = bot._strip_prompt_echo("ممنوع قوايم ولا عناوين في الشات العادي.", SYSTEM)
assert hit is True and body == "", (hit, body)

# 4) المسار الكامل: موديل بيرجّع تسريب → المستخدم مايشوفهوش
ATTEMPTS = []


async def leaking_chat(settings, system, convo, prompt, **kw):
    ATTEMPTS.append(prompt)
    if len(ATTEMPTS) == 1:
        return SimpleNamespace(text="إلا لو المستخدم زعلان فعلًا، وساعتها جملة واحدة بس.")
    return SimpleNamespace(text="وأنا فخور بيك يا مصطفى، ربنا يخليك 🤍")


bot.chat = leaking_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "فخور بيك يا حبيبي")
    await bot.on_text(upd, ctx)
    out = " ".join(upd.effective_message.sent)
    assert "زعلان" not in out, out
    assert "قواعد" not in out and "ممنوع" not in out, out
    assert "فخور بيك" in out, out
    assert len(ATTEMPTS) >= 2, ATTEMPTS      # محاولة تانية بعد التسريب
    print("PASS: تسريب التعليمات بيتشال والمستخدم بيشوف رد طبيعي")


asyncio.run(main())
