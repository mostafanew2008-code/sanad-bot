"""قياس حل المسألة من صورة حقيقية: بيرسم مسألة مكتوبة على صورة ويمشي على نفس كود البوت."""
from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
import time

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402


def make_problem_image() -> bytes:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(img)
    lines = ["حل المعادلة:", "3x + 5 = 20", "", "ثم اوجد قيمة 2x + 1"]
    y = 40
    for ln in lines:
        d.text((40, y), ln, fill="black")
        y += 80
    d.text((40, 360), "المسألة: 3x + 5 = 20", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


async def main() -> int:
    bot.init(tempfile.mkdtemp())
    data = make_problem_image()
    print(f"صورة المسألة: {len(data)} بايت")
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "حل مسألة")
    upd.effective_message.caption = "حل المسألة"
    started = time.monotonic()
    await bot._handle_file_payload(upd, ctx, data, "image/png", "problem.png", harness.SETTINGS)
    elapsed = time.monotonic() - started
    messages = list(upd.effective_message.sent)
    print(f"\n=== حل مسألة من صورة ({elapsed:.1f}s) ===")
    for i, text in enumerate(messages, 1):
        print(f"--- رد {i} ({len(text)} حرف) ---")
        print(text)
    print("=== نهاية الرد ===")
    joined = "\n".join(messages)
    print(f"فيه ترقيم خطوات: {'1' in joined}")
    print(f"فيه سطر الإجابة: {'الإجابة' in joined}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
