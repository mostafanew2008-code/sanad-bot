"""مكتبة المواد: تسمية المادة والدكتور، الفلترة، والبحث."""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())
OWNER = harness.OWNER

# ---------------------------------------------------------------- 1) قراءة المادة والدكتور
assert bot.library_meta_from_caption("ملزمة فيزياء د. أحمد") == ("فيزياء", "د. أحمد")
assert bot.library_meta_from_caption("محاضرة كيمياء مع دكتور سامي") == ("كيمياء", "دكتور سامي")
assert bot.library_meta_from_caption("ملزمة من غير حاجة") == ("", "")
subject, doctor = bot.library_meta_from_caption("ملزمة رياضيات د. محمد ملزمة")
assert subject == "رياضيات" and "ملزمة" not in doctor, (subject, doctor)

# ---------------------------------------------------------------- 2) الترتيب والفلترة
physics = bot.lesson_save(OWNER, "حرارة", "ملخص الحرارة", ["قسم"], subject="فيزياء",
                          doctor="د. أحمد")
chem = bot.lesson_save(OWNER, "ضوء", "ملخص الضوء", ["قسم"], subject="كيمياء")
plain = bot.lesson_save(OWNER, "من غير مادة", "ملخص", ["قسم"])
assert bot.lesson_latest(OWNER)["id"] == plain
subjects = dict(bot.library_subjects(OWNER))
assert subjects["فيزياء"] == 1 and subjects["كيمياء"] == 1 and subjects["من غير مادة"] == 1, subjects
assert [r["id"] for r in bot.library_rows(OWNER, subject="فيزياء")] == [physics]
assert [r["id"] for r in bot.library_rows(OWNER, doctor="أحمد")] == [physics]
assert len(bot.library_rows(OWNER)) == 3
assert bot.library_rows(OWNER + 1) == []

# ---------------------------------------------------------------- 3) البحث
assert [r["id"] for r in bot.library_search(OWNER, "الحرارة")] == [physics]
assert [r["id"] for r in bot.library_search(OWNER, "الضوء")] == [chem]
assert bot.library_search(OWNER, "حاجة مش موجودة") == []

# ---------------------------------------------------------------- 4) الأوامر
async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)

    upd = harness.Upd(OWNER, "/library")
    await bot.cmd_library(upd, ctx)
    out = " ".join(upd.effective_message.sent)
    assert "مكتبتك" in out and "فيزياء" in out and "كيمياء" in out, out[:300]

    ctx.args = ["فيزياء"]
    filt = harness.Upd(OWNER, "/library فيزياء")
    await bot.cmd_library(filt, ctx)
    f_out = " ".join(filt.effective_message.sent)
    assert "حرارة" in f_out and "ضوء" not in f_out, f_out[:300]

    ctx.args = ["دوّر", "الحرارة"]
    search = harness.Upd(OWNER, "/library دوّر الحرارة")
    await bot.cmd_library(search, ctx)
    s_out = " ".join(search.effective_message.sent)
    assert "حرارة" in s_out, s_out[:300]

    ctx.args = ["فيزياء", "د.", "أحمد"]
    tag = harness.Upd(OWNER, "/tag فيزياء د. أحمد")
    await bot.cmd_tag(tag, ctx)
    t_out = " ".join(tag.effective_message.sent)
    assert "ظبطت" in t_out and "فيزياء" in t_out, t_out[:200]
    assert bot.lesson_latest(OWNER)["subject"] == "فيزياء"
    print("PASS: المكتبة بترتّب وبتفلتر وبتدوّر")


asyncio.run(main())
