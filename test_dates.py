"""مواعيد الامتحانات: قراءة التاريخ، والتذكيرات قبلها بأسبوع/٣ أيام/يوم."""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402
import live_feature_check as harness  # noqa: E402

bot.init(tempfile.mkdtemp())
OWNER = harness.OWNER
TODAY = datetime.now(bot.CAIRO).date()
FUTURE = (TODAY + timedelta(days=20)).isoformat()
YEAR, MONTH, DAY = FUTURE.split("-")

# ---------------------------------------------------------------- 1) قراءة التاريخ
assert bot.exam_date_parse(f"فيزياء {FUTURE}") == ("فيزياء", FUTURE)
assert bot.exam_date_parse("كيمياء " + f"{int(DAY)}/{int(MONTH)}")[1] == f"{YEAR}-{int(MONTH):02d}-{int(DAY):02d}"
assert bot.exam_date_parse("رياضيات " + f"{int(DAY)} يناير")[1].endswith(f"-01-{int(DAY):02d}")
assert bot.exam_date_parse("مفيش تاريخ") == ("", "")
assert bot.exam_date_parse("فيزياء 2026-13-45") == ("", "")     # تاريخ مستحيل

# ---------------------------------------------------------------- 2) التذكيرات
stamps = bot.exam_reminder_stamps(FUTURE)
assert [d for d, _ in stamps] == [7, 3, 1], stamps
for days, stamp in stamps:
    when = datetime.fromtimestamp(stamp, tz=bot.CAIRO)
    assert when.hour == bot.EXAM_REMIND_HOUR, when
    assert (datetime.fromisoformat(FUTURE).date() - when.date()).days == days
# امتحان قريب جدًا: التذكيرات اللي عدّت مش بتتحسب
soon = (TODAY + timedelta(days=2)).isoformat()
assert [d for d, _ in bot.exam_reminder_stamps(soon)] == [1], bot.exam_reminder_stamps(soon)
# امتحان عدّى: مفيش تذكيرات
past = (TODAY - timedelta(days=3)).isoformat()
assert bot.exam_reminder_stamps(past) == []

# ---------------------------------------------------------------- 3) الحفظ والقايمة
date_id = bot.exam_date_save(OWNER, "فيزياء", FUTURE)
assert [r["id"] for r in bot.exam_dates(OWNER)] == [date_id]
assert bot.exam_date_days_left(FUTURE) == 20
assert bot.exam_dates(910000777) == []
assert bot.exam_date_delete(OWNER, date_id) is True
assert bot.exam_dates(OWNER) == []

# ---------------------------------------------------------------- 4) الأمر
async def main() -> None:
    app = harness.App()
    ctx = harness.Ctx(app)

    ctx.args = ["add", "فيزياء", FUTURE]
    add = harness.Upd(OWNER, "/dates add")
    await bot.cmd_dates(add, ctx)
    out = " ".join(add.effective_message.sent)
    assert "سجلت امتحان فيزياء" in out, out[:200]
    assert "٢٠" in out or "20" in out, out[:200]

    with bot._lock:
        rows = bot._db().execute("SELECT text FROM reminders WHERE user_id = ? ORDER BY due_epoch",
                                 (OWNER,)).fetchall()
    assert len(rows) == 3, len(rows)
    assert any("بعد ٧ أيام" in r["text"] for r in rows), [r["text"] for r in rows]

    ctx.args = []
    listing = harness.Upd(OWNER, "/dates")
    await bot.cmd_dates(listing, ctx)
    l_out = " ".join(listing.effective_message.sent)
    assert "مواعيد امتحاناتك" in l_out and "فيزياء" in l_out, l_out[:200]

    ctx.args = ["del", "1"]
    delete = harness.Upd(OWNER, "/dates del 1")
    await bot.cmd_dates(delete, ctx)
    d_out = " ".join(delete.effective_message.sent)
    assert "اتمسح" in d_out or "مفيش موعد" in d_out, d_out[:200]

    ctx.args = ["add", "كيمياء", "مش تاريخ"]
    bad = harness.Upd(OWNER, "/dates add")
    await bot.cmd_dates(bad, ctx)
    b_out = " ".join(bad.effective_message.sent)
    assert "مفهمتش التاريخ" in b_out, b_out[:200]
    print("PASS: مواعيد الامتحانات بتتسجل وتفكّر قبلها ب٣ مرات")


asyncio.run(main())
