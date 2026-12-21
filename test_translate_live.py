"""مسار الترجمة الكامل عبر on_text و _answer بموديل مزيّف.

ده اللي كان بيقع على الهوست: الترجمة الإنجليزية كانت بتتعامل كأنها «تسريب لغة»،
فالرد كان بيتبدّل برسالة اعتذار عربي. الحالة هنا لازم تفشل لو رجع أي اعتذار.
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
PROMPTS: list[str] = []


async def fake_chat(settings, system, convo, prompt, **kw):
    PROMPTS.append(prompt)
    if "اللغة الهدف: الإنجليزية" in prompt:
        return SimpleNamespace(text="Good morning, Mostafa. How are you?")
    return SimpleNamespace(text="صباح الخير يا مصطفى.")


bot.chat = fake_chat

BAD = ("حقك عليا", "مش قادر", "مش هبعتلك", "الرد طلع فاضي", "حصة خدمة الذكاء")


async def translate(text: str) -> str:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, text)
    await bot.on_text(upd, ctx)
    return " ".join(upd.effective_message.sent)


async def main() -> None:
    out = await translate("ترجم للانجليزي صباح الخير يا مصطفى")
    assert "Good morning" in out, out
    assert "Mostafa" in out, out                      # الاسم مش بيتحوّل عربي في الترجمة
    for bad in BAD:
        assert bad not in out, (bad, out)

    # الأمر المباشر /tr بيمشي على نفس المسار
    app = harness.App()
    ctx = harness.Ctx(app, args=["en", "أنا جعان"])
    upd = harness.Upd(harness.OWNER, "/tr en أنا جعان")
    await bot.cmd_tr(upd, ctx)
    direct = " ".join(upd.effective_message.sent)
    assert "Good morning" in direct, direct
    for bad in BAD:
        assert bad not in direct, (bad, direct)

    # وفي العكس: سؤال عربي عادي لسه بيرفض الرد الإنجليزي
    async def english_chat(settings, system, convo, prompt, **kw):
        return SimpleNamespace(text="I am fine, thanks for asking my friend.")
    bot.chat = english_chat
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ازيك يا سند")
    await bot.on_text(upd, ctx)
    plain = " ".join(upd.effective_message.sent)
    # الرد الإنجليزي مش هيتحول لاعتذار جاهز: بنحاول عربي، وبعدها بنبعت الرد الحقيقي
    assert "حقك عليا" not in plain, plain
    assert plain.strip(), "رد فاضي"
    print("PASS: الترجمة بتوصل إنجليزي، والرد العربي لسه بيرفض الإنجليزي")


asyncio.run(main())
