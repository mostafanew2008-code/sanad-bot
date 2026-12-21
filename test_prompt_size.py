"""حجم البرومبت: قصير ومكرر لأقل حد — عشان الموديل ما يبقاش بيردّد تعليماته.

السبب: على الهوست ظهر SANAD_REPLY prompt_echo مرتين في شات عادي. البرومبت كان
١٢ ألف حرف و٦٤ «ممنوع» مكررين؛ ده بيخلّي الموديل الرخيص يكمّل النص بدل ما يرد.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("BOT_TOKEN", "123456:fixture-not-a-real-token")
os.environ.setdefault("GEMINI_API_KEY", "fixture-not-a-real-key")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bot  # noqa: E402

CHAT = bot.chat_system(user_name="مصطفى", mode=None, extra="")

# 1) الحجم: البرومبت الأساسي مش هيعدّي ٦٠٠٠ حرف (كان ١١٢٦٦)
assert len(bot.CHAT_SYSTEM) <= 6000, len(bot.CHAT_SYSTEM)
assert len(CHAT) <= 7500, len(CHAT)

# 2) مفيش تكرار مفرط للقواعد
assert CHAT.count("ممنوع") <= 25, CHAT.count("ممنوع")
lines = [l.strip() for l in CHAT.splitlines() if len(l.strip()) > 25]
assert len(lines) == len(set(lines)), "فيه سطر مكرر حرفيًا"
starts = [l[:30] for l in lines]
assert len(starts) == len(set(starts)), "فيه قاعدة بنفس البداية مكررة"

# 3) مفيش أمثلة طويلة مقتبسة (دي اللي بتتسرّب) ولا سطور تعليمات متسلسلة
assert CHAT.count("ممنوع: «") <= 3, CHAT.count("ممنوع: «")

# 4) القواعد الأساسية لسه موجودة — الحجم مش على حساب السلوك
for needle in ("عامية مصرية", "ادّي رأي", "نفّذ، ما توصفش", "ممنوع قوايم",
               "موضوع واحد", "ابحث في مصادر", "معرفش", "صاحب البوت عملي",
               "فاكرك طبعًا", "روح لدكتور", "ممنوع 🤔", "بيهزر أو بيداعبك",
               "لو كتب إنجليزي رد إنجليزي", "الطلب الغامض", "خطوة عملية واحدة"):
    assert needle in CHAT, needle

# 5) الأسلوب الشخصي بيتحط مرة واحدة، مش مكرر
assert bot.chat_system(user_name="مصطفى", mode=None, extra="").count("صاحبك مصري") == 1

# 6) قايمة القدرات بيانات بس — القواعد بتتقال مرة واحدة في البرومبت الأساسي
features = bot.features_block()
assert "قواعد صارمة" not in features, "قواعد رجعت لقايمة القدرات"
assert features.count("ممنوع") == 0, features.count("ممنوع")

# 7) سطر يمنع الموديل يكمّل التعليمات بدل ما يرد (ده اللي كان بيطلع في اللوج)
assert "مش تكملة للتعليمات" in CHAT, "سطر منع الاستكمال اتشال"
assert CHAT.strip().splitlines()[-1].startswith("كل اللي فوق تعليمات ليك"), CHAT.strip().splitlines()[-1]

# 8) مفيش تعليم ينادي المستخدم باسمه أو يبدأ الرد باسمه (سبب «سامعك يا Mostafa»)
assert "نادي اللي بتكلمه باسمه بس، والدلع" not in CHAT, "أمر المناداة بالاسم رجع للبرومبت"
assert "ممنوع تنادي اللي بتكلمه باسمه" in CHAT, "قاعدة منع المناداة بالاسم ناقصة"
assert "قول يا مصطفى" not in CHAT and "يا {name}" not in CHAT

print("PASS: البرومبت قصير ومن غير تكرار والقواعد الأساسية موجودة")
