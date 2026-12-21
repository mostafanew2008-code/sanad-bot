"""جودة الرد: اللي اتكسر في الشات الحقيقي، وبيتأكد إنه مش هيتكرر.

كل الحالات هنا من رسايل مصطفى نفسه أو من الرد اللي اشتكى منه.
"""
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
NAME = "مصطفى"


def clean(text, src=""):
    return bot.clean_reply(text, NAME, src)


# ------------------------------------------------ 1) الاسم اللاتيني يتحوّل عربي
# الرد اللي زعّله: «تسلم يا Mostafa» + إيموجي بيبان استهزاء
out, meta = clean("تسلم يا Mostafa 😅")
assert "Mostafa" not in out and NAME not in out, out      # النداء بيتشال خالص
assert "تسلم" in out, out
assert "😅" not in out, out          # إيموجي مش من نوعه وممكن يتقرأ استهزاء

out, _ = clean("أهلاً يا mostafa! إزيك النهاردة؟")
assert "mostafa" not in out.casefold() and NAME not in out, out
assert "إزيك النهاردة؟" in out, out          # الاسم بيتشال والسؤال بيفضل

# ------------------------------------------------ 2) مفيش قوايم في الشات
dump = "اللي فاكره عنك:\n• اسمك مصطفى\n• عندك ١٨ سنة\n• بتحب القهوة"
out, meta = clean(dump)
assert out == "", out
assert meta["reason"] == "bullets", meta
assert meta["removed"] is True

# ولو هو طلب قايمة صريحة، بتفضل
out, meta = clean("1. تذاكر\n2. تصلي", "هاتلي قايمة خطوات")
assert "تذاكر" in out and meta["reason"] != "bullets", (out, meta)

# ------------------------------------------------ 3) سؤال الاسم مش بيتبعت كقايمة
for q in ("انت مش فاكر اسمي؟", "فاكر اسمي؟", "هو انت فاكرني؟"):
    assert bot._wants_memory_dump(q) is False, q
    assert bot._intent(q) is None, q
# والطلب الصريح بس هو اللي بيطلّع المخزون
for q in ("فاكر عني ايه", "/memory"):
    assert bot._wants_memory_dump(q) is True, q

# ------------------------------------------------ 4) مكان فاضي مش بيتبعت
out, meta = clean("هات الرابط [رابط الدعوة هنا] وأنا أبعتهولك")
assert "[" not in out and meta["reason"] == "placeholder", (out, meta)

# ------------------------------------------------ 5) الإيموجي المسموح بيفضل
out, _ = clean("ربنا يخليك يا مصطفى 🤍")
assert "🤍" in out, out
out, _ = clean("ألف مبروك 🎉")
assert "🎉" in out, out

# ------------------------------------------------ 6) الدفء مش بيتشال مع التنضيف
warm = "أنا فاكرك طبعًا يا مصطفى، إنت اللي بتحب القهوة السادة وتصحى بدري."
out, meta = clean(warm)
assert out == "أنا فاكرك طبعًا، إنت اللي بتحب القهوة السادة وتصحى بدري.", out
assert meta["name_opener"] is True

# ------------------------------------------------ 7) الرد اللي اتفضّى كله بيتعامل كقايمة
out, meta = clean("• حاجة\n• حاجة تانية")
assert out == "" and meta["reason"] == "bullets", (out, meta)

# ------------------------------------------------ 8) البرومبت بيقول القواعد دي
sysmsg = bot.chat_system(user_name=NAME, mode=bot.get_persona(910000001),
                         extra=bot.persona_style(910000001))
for needle in ("ممنوع قوايم", "ممنوع 🤔", "عامية مصرية", "جملة أو جملتين"):
    assert needle in sysmsg, needle

print("PASS: جودة الرد — اسم عربي، مفيش قوايم، مفيش إيموجي استهزاء، والدفء باقي")
