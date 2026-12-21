"""الكاشير: منتجات، بيعة، تقرير اليوم، وتصدير CSV — أوفلاين بالكامل."""
from __future__ import annotations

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
OWNER = 910000666
OTHER = 910000667

# ---------------------------------------------------------------- 1) فلوس
assert bot.pos_money("25") == 2500
assert bot.pos_money("25.5") == 2550
assert bot.pos_money("٢٥") == 2500
assert bot.pos_money("1,250.75") == 125075
assert bot.pos_money("abc") is None
assert bot.pos_money("-5") is None
assert bot.pos_money("") is None
assert bot.pos_money_text(2500) == "٢٥"
assert bot.pos_money_text(2550) == "٢٥.٥٠"

# ---------------------------------------------------------------- 2) منتجات
shai = bot.pos_add_item(OWNER, "شاي", 1500)
ahwa = bot.pos_add_item(OWNER, "قهوة تركي", 2500)
assert bot.pos_find_item(OWNER, "شاي")["id"] == shai
assert bot.pos_find_item(OWNER, "قهوة")["id"] == ahwa        # جزء من الاسم
assert bot.pos_find_item(OWNER, "حاجة مش موجودة") is None
bot.pos_add_item(OWNER, "قهوة فرنساوي", 3000)
assert bot.pos_find_item(OWNER, "قهوة") is None              # أكتر من مطابقة
assert bot.pos_find_item(OTHER, "شاي") is None               # كل واحد بيشوف منتجاته
assert len(bot.pos_items(OWNER)) == 3

# ---------------------------------------------------------------- 3) مبيعات
bot.pos_sell(OWNER, bot.pos_find_item(OWNER, "شاي"), 2)
bot.pos_sell(OWNER, bot.pos_find_item(OWNER, "قهوة تركي"), 1)
bot.pos_sell(OWNER, bot.pos_find_item(OWNER, "شاي"), 1)
today = bot.now_iso()[:10]
sales = bot.pos_day(OWNER, today)
assert len(sales) == 3, sales
assert sum(s["total_q"] for s in sales) == 2 * 1500 + 2500 + 1500
assert bot.pos_day(OTHER, today) == []
assert bot.pos_day(OWNER, "2020-01-01") == []

report = bot.pos_today_report(OWNER, today)
assert "٧٠" in report or "70" in report, report          # 70 جنيه
assert "شاي — ٣" in report, report

# ---------------------------------------------------------------- 4) من غير مبيعات
empty = bot.pos_today_report(OTHER, today)
assert "مفيش مبيعات" in empty, empty

print("PASS: الكاشير — أسعار بالقروش، منتجات لكل صاحب، مبيعات، تقرير اليوم")
