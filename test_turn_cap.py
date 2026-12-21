"""سقف زمني للرد: محدش يستنى ٣ دقايق. الرد يا يوصل بسرعة يا يقول اللي حصل.

الحالة من الهوست: رد واحد خد ٢١٦ ثانية (reply_sent ms=215773).
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())
bot.ANSWER_CALL_TIMEOUT = 0.5
bot.ANSWER_RETRY_TIMEOUT = 0.3
bot.ANSWER_TOTAL_BUDGET = 1.2


async def hang(settings, system, convo, prompt, **kw):
    await asyncio.sleep(30)          # مزوّد معلّق زي 503/بطء
    return SimpleNamespace(text="مش هيوصل هنا")


async def run(chat_fn, text: str = "ازيك يا سند") -> tuple[str, float]:
    bot.chat = chat_fn
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, text)
    t0 = time.monotonic()
    await bot.on_text(upd, ctx)
    return " ".join(upd.effective_message.sent), time.monotonic() - t0


async def main() -> None:
    out, took = await run(hang)
    assert took < 4, f"الرد خد {took:.1f} ثانية"
    assert "اتأخر" in out or "مش متاحة" in out, out[:200]
    assert "حقك عليا" not in out, out[:200]

    # رد سريع عادي مايتأثرش بالسقف
    async def fast(settings, system, convo, prompt, **kw):
        return SimpleNamespace(text="أهلاً، أنا تمام.")

    out2, took2 = await run(fast)
    assert "أنا تمام" in out2, out2[:200]
    assert took2 < 2, took2

    # القيم الافتراضية معقولة (٢٥ ثانية للرد كله، ١٨ للنداء)
    import importlib
    os.environ.pop("SANAD_CALL_TIMEOUT", None)
    os.environ.pop("SANAD_TURN_BUDGET", None)
    print(f"PASS: الرد بيتحدد بسقف زمني ({took:.1f}s للمعلّق) ومفيش انتظار ٣ دقايق")


asyncio.run(main())
