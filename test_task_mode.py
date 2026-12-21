"""وضع تنفيذ المهام: خطة من الموديل، تنفيذ محلي حقيقي.

أوفلاين: الموديل مزيّف، والتنفيذ بيلمس قاعدة بيانات مؤقتة.
"""
from __future__ import annotations

import asyncio
import dataclasses
import os
import sys
import tempfile

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")
os.environ.pop("DATABASE_URL", None)
os.environ["SANAD_PRIVATE_PILOT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402

bot.init(tempfile.mkdtemp())
settings = dataclasses.replace(bot.load(), cooldown_seconds=0, open_signup=True,
                               daily_msg_limit=1000, daily_file_limit=1000)
UID = 910000444

# ---------------------------------------------------------------- 1) قراءة الخطة
plan = '''{"steps": [{"tool": "remind", "text": "أكلم محمد", "when": "بكرة 5"},
          {"tool": "note", "text": "الاجتماع الخميس"},
          {"tool": "rm -rf /", "text": "خطر"}]}'''
steps = bot._task_steps(plan)
assert [s["tool"] for s in steps] == ["remind", "note"], steps
assert bot._task_steps("مفيش خطة") == []
many = '{"steps": [' + ",".join(['{"tool": "note", "text": "x"}'] * 9) + "]}"
assert len(bot._task_steps(many)) == 4, len(bot._task_steps(many))
print("PASS: الخطة بتتقرا، والأدوات المجهولة بتتشال، والحد ٤ خطوات")

# ---------------------------------------------------------------- 2) تنفيذ حقيقي
before_notes = len(bot.notes_list(UID)) if hasattr(bot, "notes_list") else 0
line_remind = asyncio.run(bot._run_task_step(settings, UID,
                                             {"tool": "remind", "text": "أكلم محمد", "when": "بكرة 5"}))
assert "فكرتك" in line_remind, line_remind
line_note = asyncio.run(bot._run_task_step(settings, UID, {"tool": "note", "text": "الاجتماع الخميس"}))
assert "حفظت الملاحظة" in line_note, line_note
line_conv = asyncio.run(bot._run_task_step(settings, UID, {"tool": "convert", "text": "حول 5 كلم لمتر"}))
assert "5,000" in line_conv, line_conv
line_bad = asyncio.run(bot._run_task_step(settings, UID, {"tool": "remind", "text": "x", "when": "كلام فاضي"}))
assert "مش فاهم الوقت" in line_bad, line_bad

rows = bot.due_reminders(0, limit=50) if False else None
with bot._lock:
    got = bot._db().execute("SELECT text FROM reminders WHERE user_id = ?", (UID,)).fetchall()
assert any("محمد" in r["text"] for r in got), got
with bot._lock:
    notes = bot._db().execute("SELECT text FROM notes WHERE user_id = ?", (UID,)).fetchall()
assert any("الاجتماع" in r["text"] for r in notes), notes
print("PASS: التذكير والملاحظة اتحفظوا فعلاً في القاعدة، والتحويل اشتغل، والوقت الغلط اتقال")

# ---------------------------------------------------------------- 3) الراوتر
assert bot._looks_like_task("اعمل حاجتين: فكرني بكرة ٥ أكلم محمد واكتب نوت الاجتماع")
assert not bot._looks_like_task("ازيك")
assert not bot._looks_like_task("فكرني بكرة 5 أكلم محمد")
print("PASS: الراوتر بيمسك طلب المهمة بس، مش أي كلام")

print("PASS: وضع تنفيذ المهام تمام")
