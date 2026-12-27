"""اختبار إرسال التذكيرات: الفشل بيتسجل بالتفاصيل، وبيتعاد مرة، وما بيتعلمش «اتبعت» بالغلط."""
from __future__ import annotations

import asyncio
import logging
import tempfile
import time

import telegram.error

import bot

bot.init(tempfile.mkdtemp())
bot.REMIND_RETRY_DELAY = 0


class FakeBot:
    def __init__(self, fails: int):
        self.fails = fails
        self.calls = 0

    async def send_message(self, chat_id, body):
        self.calls += 1
        if self.calls <= self.fails:
            raise telegram.error.NetworkError("Bad Gateway")
        return True


class FakeApp:
    def __init__(self, fails: int):
        self.bot = FakeBot(fails)


def rows():
    return [{"id": 7, "user_id": 910000001, "text": "اشرب مية",
             "due_epoch": int(time.time()) - 30}]


def run(app):
    sent = []
    bot.due_reminders = lambda *a, **k: rows()
    bot.mark_reminder_sent = lambda rid: sent.append(rid)
    n = asyncio.run(bot._deliver_due_reminders(app))
    return n, sent


records = []


class Grab(logging.Handler):
    def emit(self, record):
        records.append(record.getMessage())


logging.getLogger().addHandler(Grab())
logging.getLogger().setLevel(logging.DEBUG)

# 1) فشل مرة وبعدين نجح
n, sent = run(FakeApp(fails=1))
assert n == 1 and sent == [7], (n, sent)
joined = " | ".join(records)
assert "reminder 7 retry_after_error" in joined, joined
assert "reminder 7 retry_ok" in joined, joined
assert "reminder 7 sent" in joined, joined
print("الفشل اللحظي: بيعيد مرة، بينجح، والتذكير بيتبعت (PASS)")

# 2) فشل دايمًا: ما بيتعلمش «اتبعت»، والسطر فيه الـ id والهدف وتفاصيل الخطأ
records.clear()
bot._remind_send_fails.clear()
n, sent = run(FakeApp(fails=99))
assert n == 0 and sent == [], (n, sent)
joined = " | ".join(records)
assert "send failed (1/5)" in joined, joined
assert "user=910000001" in joined, joined
assert "detail=Bad Gateway" in joined, joined
print("الفشل المتكرر: ما بيتعلمش اتبعت، والسطر فيه التذكير والهدف وتفاصيل الخطأ (PASS)")

# 3) بعد 5 محاولات بيتسجل إنه اتسقط والسبب
records.clear()
bot._remind_send_fails.clear()
for _ in range(5):
    run(FakeApp(fails=99))
joined = " | ".join(records)
assert "send failed (5/5)" in joined, joined
assert "dropped after 5 failed sends" in joined, joined
print("بعد 5 محاولات: بيتسجل إنه اتسقط والسبب (PASS)")

print("كل اختبارات إرسال التذكير عدّت")
