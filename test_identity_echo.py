"""اختبار: رد الهوية مش «تكرار تعليمات».

الباج اللي بيمنعه: «أنا سند، مساعدك: بظبط مذاكرتك…» مكتوب حرفيًا في البرومبت،
فحارس prompt_echo كان بيمسكه ويعيد الرد كل مرة، وده ظهر في اللوج 12:10.
"""
from __future__ import annotations

import bot

SYSTEM = bot.chat_system(user_name=None, mode=None, extra="")
IDENTITY = "أنا سند، مساعدك: بظبط مذاكرتك ويومك وترجمتك وملفاتك."
OWNER = "صاحب البوت عملي."

# 1) رد الهوية ما بيتحسبش تكرار تعليمات
assert bot._prompt_echo(IDENTITY, SYSTEM) is False, "رد الهوية اتمسك كتكرار تعليمات"
out, hit = bot._strip_prompt_echo(IDENTITY, SYSTEM)
assert hit is False and out == IDENTITY, (hit, out)
print("رد الهوية: ما بيتلمسش (PASS)")

# 2) ورد «مين عملك» كمان
assert bot._prompt_echo(OWNER, SYSTEM) is False
print("رد «مين عملك»: ما بيتلمسش (PASS)")

assert bot._prompt_echo("فاكرك طبعًا يا مصطفى.", SYSTEM) is False, "المثال الدافي اتمسك"
print("المثال الدافي «فاكرك طبعًا»: ما بيتلمسش (PASS)")

# 3) التكرار الحقيقي لسه بيتمسك
real = "ممنوع تنادي اللي بتكلمه باسمه أو تبدأ الرد باسمه أو بتحية باسمه."
assert bot._prompt_echo(real, SYSTEM) is True, "التكرار الحقيقي عدّى"
out, hit = bot._strip_prompt_echo("تمام. " + real, SYSTEM)
assert hit is True and real not in out, (hit, out)
print("تكرار التعليمات الحقيقي: لسه بيتمسك (PASS)")

# 4) رد عادي فيه كلام من بره البرومبت ما بيتلمسش
normal = "الذاكرة هي المخزن، والتركيز هو الكشاف."
assert bot._prompt_echo(normal, SYSTEM) is False
print("رد عادي: ما بيتلمسش (PASS)")

print("كل اختبارات رد الهوية عدّت")
