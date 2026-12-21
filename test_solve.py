"""حل مسألة من صورة: التوجيه، والخطوات المرقّمة بتفضل زي ما هي."""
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

# ---------------------------------------------------------------- 1) التوجيه
for text in ("حل المسألة", "احل دي", "حلها", "مسألة رياضة", "solve this", "وحل المسألة دي"):
    assert bot.wants_solve(text), text
for text in ("حلو أوي", "الحلوين", "ازيك", "لخصلي الملف", ""):
    assert not bot.wants_solve(text), text

# ---------------------------------------------------------------- 2) الخطوات بتفضل
steps = ("١. نجمع الحدود المتشابهة: ٢س = ١٥ - ٥\n"
         "٢. نطرح: ٢س = ١٠\n"
         "٣. نقسم على ٢: س = ٥\n"
         "الإجابة: س = ٥")
kept, meta = bot.clean_reply(steps, "مصطفى", "حل المسألة", keep_lists=True)
assert "١. نجمع" in kept and "الإجابة" in kept, kept
assert meta["reason"] != "bullets", meta

# من غير keep_lists نفس الرد بيتحوّل لقايمة بتتشال (زي الشات العادي)
dropped, meta2 = bot.clean_reply(steps, "مصطفى", "حل المسألة")
assert "١. نجمع" not in dropped, dropped          # الخطوات المرقّمة بتتشال
assert "الإجابة" in dropped, dropped              # وسطر الإجابة بيفضل

# ---------------------------------------------------------------- 3) المسار الكامل
CALLS: list[str] = []


async def fake_chat(settings, system, convo, prompt, **kw):
    CALLS.append(system)
    return SimpleNamespace(text=steps)


bot.chat = fake_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "حل المسألة")
    upd.effective_message.photo = [SimpleNamespace(file_id="p1")]
    upd.effective_message.caption = "حل المسألة"
    upd.effective_message.document = None
    data = harness._img(1)
    await bot._handle_file_payload(upd, ctx, data, "image/jpeg", "x.jpg", harness.SETTINGS)
    out = " ".join(upd.effective_message.sent)
    assert bot.SOLVE_PHOTO_SYSTEM in CALLS, CALLS
    assert "الإجابة" in out, out[:200]
    assert "١. نجمع" in out, out[:200]
    print("PASS: حل المسألة من صورة — خطوات مرقّمة والجواب واضح")


asyncio.run(main())
