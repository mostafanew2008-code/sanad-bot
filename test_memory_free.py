"""اختبار الذاكرة الحرة: أي حاجة المستخدم يقول «افتكرها» بتتحفظ، وبتترجع لما تخص السؤال،
وبتتمسح لما يقول «انسى».

الباج اللي بيمنعه: الذاكرة كانت بتحفظ الاسم والمدينة وبس، وأي حاجة تانية سند بيقول
«حفظتها» وهي مش محفوظة.
"""
from __future__ import annotations

import tempfile
import types

import bot

bot.init(tempfile.mkdtemp())


class FakeStore:
    """بديل قاعدة البيانات: نفس شكل DurableMemory اللي بيتستخدم."""

    def __init__(self):
        self.data: dict[int, dict] = {}

    def _u(self, uid):
        return self.data.setdefault(uid, {"facts": [], "profile": "", "turns": []})

    def facts(self, uid, limit=24):
        return list(self._u(uid)["facts"])[:limit]

    def save_fact(self, uid, kind, value):
        f = self._u(uid)["facts"]
        if (kind, value) not in f:
            f.insert(0, (kind, value))

    def delete_fact(self, uid, kind, value=""):
        f = self._u(uid)["facts"]
        before = len(f)
        self._u(uid)["facts"] = [x for x in f if not (x[0] == kind and (not value or x[1] == value))]
        return before - len(self._u(uid)["facts"])

    def load(self, uid):
        u = self._u(uid)
        return {"turns": u["turns"], "profile": u["profile"]}

    def save(self, uid, profile, turns):
        self._u(uid).update({"profile": profile, "turns": turns})


STORE = FakeStore()
bot._mem = lambda: STORE  # noqa: E731

UID = 4242

# ---------------------------------------------------------------- 1) الحفظ
assert bot._wants_remember("افتكر إن صاحبي التاني اسمه سامح")
assert bot._remember_statement("افتكر إن صاحبي التاني اسمه سامح") == "صاحبي التاني اسمه سامح"
assert bot._remember_statement("خد بالك إن امتحان الكيميا يوم الحد") == "امتحان الكيميا يوم الحد"
assert bot._remember_statement("متنساش إن الدكتور بيبدأ ٩") == "الدكتور بيبدأ ٩"
assert bot._remember_statement("احفظ") is None, "طلب فاضي اتحفظ"
assert bot._remember_statement("ازيك") is None
print("الاستخراج: أي جملة بعد «افتكر/خد بالك/متنساش» بتطلع صح، والفاضي بيترفض (PASS)")

bot.mem_remember(UID, "افتكر إن صاحبي التاني اسمه سامح", "تمام")
bot.mem_remember(UID, "افتكر إن معاد الدكتور يوم التلات الساعة ٣", "تمام")
bot.mem_remember(UID, "اسمي كريم وأنا من طنطا", "أهلاً يا كريم")
facts = STORE.facts(UID)
values = [v for _k, v in facts]
assert "صاحبي التاني اسمه سامح" in values, values
assert "معاد الدكتور يوم التلات الساعة ٣" in values, values
assert "كريم" in values and "طنطا" in values, values
print(f"الحفظ: {len(facts)} حقائق في المخزن، منها حرة ومنها الاسم والمدينة (PASS)")

# ---------------------------------------------------------------- 2) الاسترجاع
block_hit = bot.mem_facts_block(facts, "صاحبي اسمه إيه؟")
assert "سامح" in block_hit, block_hit
assert "كريم" in block_hit, "الاسم لازم يفضل دايمًا"
block_other = bot.mem_facts_block(facts, "الجو عامل إيه النهاردة؟")
assert "سامح" not in block_other, "حقيقة مش لها صلة رجعت في البرومبت"
assert "كريم" in block_other, "الاسم اتشال مع إنه مش له علاقة بالسؤال"
block_cue = bot.mem_facts_block(facts, "فاكر حاجة عني؟")
assert "سامح" in block_cue, "سؤال عن الذاكرة ما جابش الحقائق الحرة"
print("الاسترجاع: الحقيقة الحرة بترجع لو لها صلة، والاسم دايمًا (PASS)")

# ---------------------------------------------------------------- 3) البرومبت ما بيتخنش
many = [("فاكت", f"حاجة رقم {i} عن موضوع {i}") for i in range(40)]
block_many = bot.mem_facts_block(many, "مفيش صلة")
assert len([ln for ln in block_many.splitlines() if ln.startswith("- ")]) <= 16, block_many
print("الحجم: البرومبت ما بياخدش أكتر من 16 حقيقة (PASS)")

# ---------------------------------------------------------------- 4) النسيان
assert bot._forget_request("انسى إن صاحبي اسمه سامح") == "صاحبي اسمه سامح"
assert bot._forget_request("امسح معاد الدكتور من ذاكرتك") == "معاد الدكتور"
assert bot._forget_request("امسح كل حاجة من ذاكرتك") == "*"
assert bot._forget_request("ازيك") is None
removed = bot.mem_forget(UID, "سامح")
assert removed == 1, removed
left = [v for _k, v in STORE.facts(UID)]
assert "صاحبي التاني اسمه سامح" not in left
assert "كريم" in left, "النسيان مسح حاجة تانية"
print("النسيان: «انسى» بتمسح اللي طلبه بالظبط وبس (PASS)")

# كلام المحادثة نفسه لازم يتمسح كمان، وإلا الموديل يفضل شايف الحاجة في السياق
STORE.save(UID, "", [("user", "افتكر إن صاحبي التاني اسمه سامح"), ("model", "تمام"),
                     ("user", "ازيك"), ("model", "أهلاً")])
bot.mem_remember(UID, "افتكر إن صاحبي التاني اسمه سامح", "تمام")
bot.mem_forget(UID, "سامح")
turns_left = STORE.load(UID)["turns"]
assert all("سامح" not in str(t) for t in turns_left), turns_left
assert len(turns_left) == 2, turns_left
print("النسيان بيمسح كلام المحادثة اللي فيه الحاجة وبيسيب الباقي (PASS)")

# سطر البروفايل كمان: «صاحبي التاني» بيتقرا تصحيح، فالسطر بيتسجل في البروفايل
STORE.save(UID, "تصحيح من المستخدم: صاحبي التاني اسمه سامح\nسطر تاني مالهوش لازمة", [])
bot.mem_remember(UID, "افتكر إن صاحبي التاني اسمه سامح", "تمام")
bot.mem_forget(UID, "سامح")
prof = STORE.load(UID)["profile"]
assert "سامح" not in prof, prof
assert "سطر تاني" in prof, prof
print("النسيان بيمسح سطر البروفايل اللي فيه الحاجة وبيسيب الباقي (PASS)")

removed_all = bot.mem_forget(UID, "*")
assert removed_all == len(left), (removed_all, left)
assert STORE.facts(UID) == []
print("النسيان الكلي: «امسح كل حاجة» بتمسح الكل (PASS)")

# ---------------------------------------------------------------- 5) مش ادعاء حفظ
assert bot.extract_facts("افتكر إن صاحبي اسمه سامح") == [], "حقيقة حرة اتقريت كحقيقة بروفايل"
print("الفصل: الحقائق الحرة مالهاش علاقة بمستخرج البروفايل (PASS)")

print("كل اختبارات الذاكرة الحرة عدّت")
