"""اختبار منع ادعاء الحفظ: ممنوع «حفظتها» و«هفتكرها» من غير حفظ حقيقي.

الباج اللي بيمنعه: سند بيقول «تمام، حفظتها في ذاكرتي: صاحبي التاني اسمه سامح.
هفتكرها بعد كده»، وبعدها لما تسأله يقول معرفش.
"""
from __future__ import annotations

import bot

STRIP = bot._strip_save_claims
HONEST = bot.HONEST_MEMORY_LINE

# 1) الرد اللي فيه ادعاء حفظ بيتشال، والباقي بيفضل
body = "تمام، حفظتها في ذاكرتي: صاحبي التاني اسمه سامح. هفتكرها بعد كده."
out, changed = STRIP(body, False)
assert changed, "ادعاء الحفظ عدّى"
assert out == HONEST, out
assert "حفظت" not in out and "هفتكرها" not in out, out
print("ادعاء الحفظ لوحده: بيتشال والرد بيقول الحقيقة (PASS)")

# 2) لو فيه كلام مفيد جنبه، الكلام المفيد بيفضل
body = "سامح صاحبك، تمام. حفظتها في ذاكرتي وهفتكرها بعد كده."
out, changed = STRIP(body, False)
assert changed and out == HONEST, out
print("كلام + ادعاء: الرد كله بيتبدل بالرد الأمين (PASS)")

# 3) لو الحاجة اتحفظت فعلًا، الرد ما بيتلمسش
body = "تمام، حفظتها في ذاكرتي: اسمك مصطفى."
out, changed = STRIP(body, True)
assert not changed and out == body, out
print("حفظ حقيقي: الرد ما بيتلمسش (PASS)")

# 4) رد عادي من غير ادعاء ما بيتلمسش
body = "الذاكرة هي المخزن، والتركيز هو الكشاف."
out, changed = STRIP(body, False)
assert not changed and out == body, out
print("رد عادي: ما بيتلمسش (PASS)")

# 5) صيغ تانية للادعاء
for claim in ("هحفظها ليك.", "خزنتها عندي خلاص.", "هفضل فاكرها.",
              "سجلتها في ذاكرتي يا صاحبي."):
    out, changed = STRIP(claim, False)
    assert changed and out == HONEST, (claim, out)
print("كل صيغ الادعاء بتتشال (PASS)")

# 5ب) الأشكال اللي وصلت من المعاينة فعلًا
for claim in ("تمام، حفظتها في ذاكرتي: «معاد الدكتور يوم التلات الساعة ٣». هفتكرها بعد كده.",
              "الحاجة دي محفوظة عندي أصلاً.",
              "تمام، حفظتها في ذاكرتي: «صاحبي اسمه سامح». هفتكرها بعد كده."):
    out, changed = STRIP(claim, False)
    assert changed and out == HONEST, (claim, out)
print("أشكال المعاينة (ادعاء + حقيقة مقتبسة) بتتحول للرد الأمين كله (PASS)")

# 5ج) النفي مش ادعاء
for ok in ("مش باحفظ الحاجات دي لسه، وتقدر تسجله كملاحظة.",
           "الحاجة دي مش محفوظة عندي.",
           "معاد الدكتور يوم التلات الساعة ٣، فاكره."):
    out, changed = STRIP(ok, False)
    assert not changed and out == ok, (ok, out)
print("النفي والكلام العادي ما بيتلمسوش (PASS)")

# 6) الرسالة اللي بيتحفظ منها فعلًا معروفة للمحرك
assert bot.extract_facts("اسمي مصطفى") , "الاسم مش بيتحفظ"
assert bot.extract_facts("أنا من كفر الشيخ"), "المدينة مش بتتحفظ"
assert not bot.extract_facts("صاحبي اسمه سامح"), "حقيقة مش مدعومة اتقريت كأنها بتتحفظ"
print("اللي بيتحفظ فعلًا: الاسم والمدينة — وصاحبك مش منهم (PASS)")

# 7) البرومبت فيه القاعدة
CHAT = bot.chat_system()
assert "ممنوع تقول «حفظت»" in CHAT, "قاعدة البرومبت ناقصة"
assert "مش باحفظ" not in CHAT, "البرومبت لسه بيقول إنه مش بيحفظ"
assert "الحاجة بتتحفظ فعلًا" in CHAT, "قاعدة الحفظ الحقيقي ناقصة"
print("البرومبت: القاعدة والبديل موجودين (PASS)")

print("كل اختبارات ادعاء الحفظ عدّت")
