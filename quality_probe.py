"""قياس جودة ووقت الملزمة والمحاضرة بموديل حقيقي — يتشغّل على الهوست.

بيستخدم نفس الكود اللي البوت بيستخدمه (مش نسخة مقلدة)، ومحتاج مفتاح الموديل
الموجود أصلًا في بيئة الخدمة (GEMINI_API_KEY أو GROQ_API_KEY).

    python quality_probe.py                 # ملزمة العيّنة العربية
    python quality_probe.py --text ملف.txt  # ملزمة من ملف
    python quality_probe.py --audio محاضرة.mp3   # قياس المحاضرة كمان

بيطبع: الوقت لكل مرحلة، عدد نداءات الموديل، والنص اللي المستخدم هيشوفه.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

CALLS: list[float] = []


async def timed_chat(*args, **kwargs):
    start = time.monotonic()
    try:
        return await REAL_CHAT(*args, **kwargs)
    finally:
        CALLS.append(time.monotonic() - start)


REAL_CHAT = bot.chat


def show(title: str, messages: list[str]) -> None:
    print(f"\n=== {title} ===")
    for index, text in enumerate(messages, 1):
        print(f"--- رسالة {index} ({len(text)} حرف) ---")
        print(text)
    print(f"=== نهاية {title} ===\n")


async def run_lesson(text: str, label: str) -> None:
    bot.chat = timed_chat
    CALLS.clear()
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, label)
    start = time.monotonic()
    await bot._lesson_pack(upd, ctx, text, title=label)
    elapsed = time.monotonic() - start
    messages = list(upd.effective_message.sent)
    show(f"ملزمة: {label} ({len(text)} حرف)", messages)
    print(f"نداءات الموديل: {len(CALLS)} — زمن كل نداء: "
          + ", ".join(f"{c:.1f}s" for c in CALLS))
    print(f"إجمالي زمن الملزمة: {elapsed:.1f}s — أقسام: {len(bot.lesson_split(text))}")


async def run_lecture(path: str) -> None:
    bot.chat = timed_chat
    CALLS.clear()
    data = open(path, "rb").read()
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "محاضرة")
    voice = type("V", (), {"file_id": "probe", "duration": 0, "file_size": len(data),
                           "mime_type": "audio/mpeg"})()
    start = time.monotonic()
    await bot._lecture_flow(upd, ctx, voice, data, "audio/mpeg")
    elapsed = time.monotonic() - start
    messages = list(upd.effective_message.sent)
    docs = getattr(upd.effective_message, "docs", [])
    print(f"\n=== محاضرة: {path} ({len(data) // 1024} كيلوبايت) ===")
    print(f"ملفات اتبعتت: {[name for name, _ in docs]}")
    print(f"نداءات الموديل: {len(CALLS)} — زمن كل نداء: "
          + ", ".join(f"{c:.1f}s" for c in CALLS))
    print(f"إجمالي زمن المحاضرة: {elapsed:.1f}s")
    for index, text in enumerate(messages[:4], 1):
        print(f"--- رسالة {index} ({len(text)} حرف) ---")
        print(text[:1200])
    print("=== نهاية المحاضرة ===\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                       "samples", "lesson_sample_ar.txt"))
    parser.add_argument("--audio", default="")
    args = parser.parse_args()

    key = bot.load().gemini_api_key or bot.load().groq_api_key or bot.load().openrouter_api_key
    if not key:
        print("مفيش مفتاح موديل في البيئة — الفحص ده لازم يتشغّل على الهوست بمفتاحه.")
        return 2
    bot.init(tempfile.mkdtemp())
    text = open(args.text, encoding="utf-8").read()
    asyncio.run(run_lesson(text, os.path.basename(args.text)))
    if args.audio:
        asyncio.run(run_lecture(args.audio))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
