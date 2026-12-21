"""ملزمة ممسوحة: تحويل صفحات الـPDF لصور، قراءتها، وبعدها نفس الملخص والأسئلة."""
from __future__ import annotations

import asyncio
import io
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
import sanad_pdf as pdf  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

bot.init(tempfile.mkdtemp())


def scanned_pdf(pages: int = 3) -> bytes:
    """PDF صفحاته صور بس — زي ورقة مصوّرة بالمobile."""
    images = []
    for i in range(pages):
        img = Image.new("RGB", (900, 1200), "white")
        draw = ImageDraw.Draw(img)
        draw.rectangle([60, 60, 840, 240], outline="black", width=4)
        draw.text((90, 140), f"page {i + 1}", fill="black")
        images.append(img)
    buf = io.BytesIO()
    images[0].save(buf, "PDF", save_all=True, append_images=images[1:], resolution=150)
    return buf.getvalue()


# ---------------------------------------------------------------- 1) التحويل
data = scanned_pdf(3)
path = os.path.join(tempfile.mkdtemp(), "scan.pdf")
open(path, "wb").write(data)
text_layer, pages = pdf.extract_text(path)
assert text_layer == "" and pages == 3, (text_layer, pages)
assert pdf.can_render() is True
shots = pdf.render_pages(path, max_pages=5)
assert len(shots) == 3, len(shots)
assert all(shot[:4] == b"\x89PNG" for shot in shots), "مش PNG"
size = Image.open(io.BytesIO(shots[0])).size
assert size[0] > 500 and size[1] > 500, size          # مقروءة مش مصغّرة
assert len(pdf.render_pages(path, max_pages=1)) == 1  # الحد شغال

# ---------------------------------------------------------------- 2) القراءة والملزمة
CALLS: list[str] = []


async def fake_chat(settings, system, convo, prompt, **kw):
    CALLS.append(system)
    if system == bot.OCR_SYSTEM:
        return SimpleNamespace(text="الحرارة بتنتقل من الأسخن للأبرد. " * 12)
    if system == bot.LESSON_ONE_SYSTEM:
        return SimpleNamespace(text="الملخص: الحرارة والضغط.\n"
                                "أهم النقاط:\n1. الحرارة طاقة\n"
                                "أسئلة:\nس: إيه الحرارة؟\nج: طاقة.")
    if system == bot.LESSON_SUMMARY_SYSTEM:
        return SimpleNamespace(text="الملخص: الحرارة والضغط.")
    return SimpleNamespace(text="أهم النقاط:\n1. الحرارة طاقة\nأسئلة:\nس: إيه الحرارة؟\nج: طاقة.")


bot.chat = fake_chat


async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)
    upd = harness.Upd(harness.OWNER, "ملزمة")
    images = pdf.render_pages(path, max_pages=8)
    text = await bot._lesson_ocr(upd, ctx, images)
    assert "الحرارة" in text, text[:100]
    assert text.count("(صفحة") == 3, text.count("(صفحة")     # كل صفحة متسجلة
    assert len([c for c in CALLS if c == bot.OCR_SYSTEM]) == 3

    CALLS.clear()
    handled = await bot._lesson_pack(upd, ctx, text, title="ممسوحة")
    assert handled is True
    out = " ".join(upd.effective_message.sent)
    assert "الملخص" in out and "أهم النقاط" in out, out[:200]
    assert len([c for c in CALLS if c in (bot.LESSON_SUMMARY_SYSTEM,
                                          bot.LESSON_ONE_SYSTEM)]) == 1, CALLS

    # ------------------------------------------------------------ 3) لما التحويل مش متاح
    original = pdf.render_pages
    pdf.render_pages = lambda *a, **k: []
    try:
        empty = harness.Upd(harness.OWNER, "ملزمة")
        result = await bot._lesson_ocr(empty, ctx, [])
        assert result == "", result
    finally:
        pdf.render_pages = original
    print("PASS: الصفحات الممسوحة بتتحول صور وتتقري وتبقى ملزمة")


asyncio.run(main())
