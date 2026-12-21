"""تسجيل الحارس: لما prompt_echo أو latin_leak يشتغل، بيتسجل النص الخام المقطوع.

مش بيسجّل الرد كامل، بيتقفل بـ SANAD_GUARD_LOG=0، ومش بيغيّر أي سلوك.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import tempfile
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"
os.environ.pop("SANAD_GUARD_LOG", None)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())


class Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[str] = []

    def emit(self, record) -> None:  # noqa: D102
        self.records.append(record.getMessage())


def capture() -> Capture:
    handler = Capture()
    bot.log.addHandler(handler)
    bot.log.setLevel(logging.DEBUG)
    return handler


def release(handler: Capture) -> None:
    bot.log.removeHandler(handler)


SYSTEM = bot.chat_system(user_name="مصطفى", mode=None, extra="")
LEAK = "إلا لو المستخدم زعلان فعلًا، وساعتها جملة واحدة بس." + ("كلام زيادة " * 60)


async def echo_chat(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text=LEAK, model="gemini-3.5-flash-lite", provider="gemini")


async def latin_chat(settings, system, convo, prompt, **kw):
    return SimpleNamespace(text="I am fine thanks for asking my friend.",
                           model="gemini-3.1-flash-lite", provider="gemini")


async def run(chat_fn, text="فخور بيك يا حبيبي") -> str:
    bot.chat = chat_fn
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, text)
    await bot.on_text(upd, ctx)
    return " ".join(upd.effective_message.sent)


async def main() -> None:
    handler = capture()
    try:
        await run(echo_chat)
        echo_lines = [r for r in handler.records if r.startswith("SANAD_GUARD guard=prompt_echo")]
        assert echo_lines, handler.records[-6:]
        line = echo_lines[0]
        assert "model=gemini-3.5-flash-lite" in line, line
        assert "provider=gemini" in line, line
        assert f"u={bot.uid_tag(harness.OWNER)}" in line, line
        assert "raw=" in line and "زعلان" in line, line
        # النص المقطوع: ٣٠٠ حرف بالكتير
        raw_part = line.split("raw=", 1)[1]
        assert len(raw_part) <= bot.GUARD_LOG_LIMIT + 10, len(raw_part)

        handler.records.clear()
        await run(latin_chat, "ازيك يا سند")
        latin_lines = [r for r in handler.records if r.startswith("SANAD_GUARD guard=")]
        # رد إنجليزي على رسالة عربية: بيتسجل بالحارس اللي اشتغل فعلًا (latin_leak أو list_leak)
        assert latin_lines and "I am fine" in latin_lines[0], handler.records[-6:]
        assert any(g in latin_lines[0] for g in ("latin_leak", "list_leak")), latin_lines[0]
    finally:
        release(handler)

    # بيتقفل بالمتغير
    os.environ["SANAD_GUARD_LOG"] = "0"
    handler = capture()
    try:
        await run(echo_chat)
        assert not [r for r in handler.records if r.startswith("SANAD_GUARD")], handler.records[-6:]
    finally:
        release(handler)
        os.environ.pop("SANAD_GUARD_LOG", None)

    # والسلوك نفسه ماتغيرش: الرد اللي فيه تعليمات لسه بيتشال
    out = await run(echo_chat)
    assert "زعلان" not in out, out[:200]
    print("PASS: الحارس بيسجل النص الخام المقطوع ويتقفل بالمتغير")


asyncio.run(main())
