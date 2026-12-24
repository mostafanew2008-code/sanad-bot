"""اختبار نقطة /chat بتاعة التطبيق: المفتاح، الحدود، الهوية، والذاكرة من نفس المحرك.

مفيش شبكة هنا: الموديل متبدّل بدالة بتسجّل اللي بيوصلها، فلو الذاكرة مش موجودة
في اللي وصل للموديل يبقى الاختبار بيوقع.
"""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import threading
import types
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import bot

bot.init(tempfile.mkdtemp())
os.environ["SANAD_CHAT_SECRET"] = "test-secret-123"

# ---------------------------------------------------------------- 1) الهوية
u1 = bot._app_uid("dev-a", None)
u2 = bot._app_uid("dev-a", None)
assert u1 == u2, "نفس الجهاز أخد هويتين"
assert u1 != u1 % 1000, "الهوية لازم تكون بعيدة عن أرقام تيليجرام"
u3 = bot._app_uid("dev-a", "a@example.com")
assert u3 == u1, "الحساب ما ورثش ذاكرة الجهاز اللي سجّل منه"
u4 = bot._app_uid("dev-b", "A@Example.COM")
assert u4 == u1, "نفس الإيميل بحروف كبيرة أخد هوية تانية"
u5 = bot._app_uid("dev-b", None)
assert u5 != u1, "جهاز تاني من غير حساب اتلخبط مع الأول"
assert bot._app_uid("", "c@example.com") != u1, "إيميل جديد أخد هوية قديمة"
assert bot._app_uid("dev-a", None, "fb-uid-1") == u1, "حساب Firebase ما ورثش ذاكرة الجهاز"
print("الهوية: الجهاز ثابت، والإيميل والحساب بيورثوا ذاكرة الجهاز (PASS)")

# ---------------------------------------------------------------- 1ب) توكن Firebase
import time as _time


class _Resp:
    def __init__(self, code, data):
        self.status_code = code
        self._data = data

    def json(self):
        return self._data


def make_token(claims: dict) -> str:
    import base64 as _b64
    head = _b64.urlsafe_b64encode(b'{"alg":"RS256","typ":"JWT"}').decode().rstrip("=")
    body = _b64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return head + "." + body + ".sig"


PROJECT = bot.APP_FB_PROJECT
ISS = "https://securetoken.google.com/" + PROJECT
NOW = int(_time.time())
GOOD_TOKEN = make_token({"aud": PROJECT, "iss": ISS, "exp": NOW + 600, "sub": "fb-uid-9",
                         "email": "m@example.com", "email_verified": True})
OTHER_AUD = make_token({"aud": "someone-elses-project", "iss": ISS, "exp": NOW + 600,
                        "sub": "x"})
BAD_ISS = make_token({"aud": PROJECT, "iss": "https://securetoken.google.com/other",
                      "exp": NOW + 600, "sub": "x"})
EXPIRED = make_token({"aud": PROJECT, "iss": ISS, "exp": NOW - 10, "sub": "x"})
CALLS = []


def fake_post(url, params=None, json=None, timeout=None):
    tok = (json or {}).get("idToken", "")
    CALLS.append(tok)
    if tok == GOOD_TOKEN:
        return _Resp(200, {"users": [{"localId": "fb-uid-9", "email": "m@example.com",
                                      "emailVerified": True}]})
    return _Resp(400, {"error": {"message": "INVALID_ID_TOKEN"}})


bot.httpx.post = fake_post
assert bot._app_verify_token(GOOD_TOKEN)["uid"] == "fb-uid-9", "التوكن الصح ما اتحلش"
assert len(CALLS) == 1
assert bot._app_verify_token(GOOD_TOKEN) is not None
assert len(CALLS) == 1, "التوكن الصح اتحقق منه مرتين بدل ما يتخزن"
assert bot._app_verify_token(OTHER_AUD) is None, "توكن مشروع تاني اتقبل"
assert bot._app_verify_token(BAD_ISS) is None, "توكن من مُصدر تاني اتقبل"
assert bot._app_verify_token(EXPIRED) is None, "توكن منتهي اتقبل"
assert bot._app_verify_token("junk") is None, "توكن فاضي/غلط اتقبل"
assert bot._app_verify_token(make_token({"aud": PROJECT, "iss": ISS, "exp": NOW + 600,
                                         "sub": "bad"})) is None, "جوجل رفضته وإحنا قبلناه"
print("التوكن: المشروع والصلاحية بيتشافوا، والكاش شغال (PASS)")

# ---------------------------------------------------------------- 2) الحدود
bot._APP_RL.clear()
for _ in range(bot.APP_DEV_PER_MIN):
    assert bot._app_rl_ok("x:m", bot.APP_DEV_PER_MIN, 60.0)
assert not bot._app_rl_ok("x:m", bot.APP_DEV_PER_MIN, 60.0), "حد الدقيقة مش شغال"
bot._APP_RL.clear()
for _ in range(bot.APP_DEV_PER_DAY):
    assert bot._app_rl_ok("x:d", bot.APP_DEV_PER_DAY, 86400.0)
assert not bot._app_rl_ok("x:d", bot.APP_DEV_PER_DAY, 86400.0), "حد اليوم مش شغال"
bot._APP_RL.clear()
print(f"الحدود: {bot.APP_DEV_PER_MIN}/دقيقة و{bot.APP_DEV_PER_DAY}/يوم للجهاز، "
      f"{bot.APP_IP_PER_MIN}/دقيقة للـIP (PASS)")

# ---------------------------------------------------------------- 3) المحرك والذاكرة
SEEN: list[tuple[list, str]] = []
SYS: list[str] = []
MAXTOK: list[int] = []


class _Reply:
    def __init__(self, text: str):
        self.text = text


async def fake_chat(settings, system, convo, prompt, **kwargs):
    SEEN.append((list(convo or []), prompt))
    SYS.append(str(system or ""))
    MAXTOK.append(int(kwargs.get("max_tokens") or 0))
    if len(SEEN) == 1:
        return _Reply("تمام يا مصطفى، سجلت إن عندك امتحان فيزياء بكرة.")
    return _Reply("فاكر طبعًا: امتحان الفيزياء بكرة.")


bot.chat = fake_chat

SETTINGS = types.SimpleNamespace(
    memory_turns=6, daily_search_limit=3, enable_search=False,
    daily_limit=200, model_chain=["x"], owner_id=0,
    gemini_api_key="", groq_api_key="", openrouter_api_key="", tavily_api_key="",
    bot_token="", port=0, data_dir="", open_signup=False,
)
FAKE_APP = types.SimpleNamespace(bot_data={"settings": SETTINGS}, bot=None)


async def run_engine() -> None:
    bot._APP_STATE["app"] = FAKE_APP
    bot._APP_STATE["loop"] = asyncio.get_running_loop()
    first = await bot._app_chat("dev-a", "اسمي مصطفى وعندي امتحان فيزياء بكرة", None)
    assert first["reply"], "مفيش رد أول"
    assert first["engine"] == "sand"
    second = await bot._app_chat("dev-a", "اسمي إيه وعندي امتحان إيه بكرة؟", None)
    assert second["reply"], "مفيش رد تاني"
    convo, _prompt = SEEN[-1]
    flat = " ".join(str(c) for role, c in convo for c in (c,) if isinstance(c, str))
    joined = json.dumps(convo, ensure_ascii=False)
    assert "فيزياء" in joined or "فيزياء" in flat, f"الذاكرة مش في سياق الرد التاني: {joined[:300]}"
    third = await bot._app_chat("dev-b", "اسمي إيه؟", None)
    convo3 = json.dumps(SEEN[-1][0], ensure_ascii=False)
    assert "مصطفى" not in convo3, "جهاز تاني شاف ذاكرة الأول"
    assert third["reply"]
    print("المحرك: رسالة تانية شافت كلام الأولى، وجهاز تاني ما شفهوش (PASS)")

    await bot._app_chat("dev-en", "hello there", None, "en")
    assert "Answer in English only" in SYS[-1], "مسار إنجليزي من غير تعليمات إنجليزي"
    def msg_count(uid: int) -> int:
        with bot._lock:
            row = bot._db().execute("SELECT count(*) AS n FROM messages WHERE user_id = ?",
                                    (uid,)).fetchone()
        return int(row["n"])

    uid_brief = bot._app_uid("dev-brief", None)
    n0 = msg_count(uid_brief)
    await bot._app_chat("dev-brief", "لخصلي الحرب العالمية التانية في كلمتين", None, "ar",
                        None, True)
    assert "سطر واحد قصير" in SYS[-1], "المرحلة السريعة من غير تعليمات سطر واحد"
    assert MAXTOK[-1] <= 90, f"سقف التوكنز في السريع كبير: {MAXTOK[-1]}"
    assert msg_count(uid_brief) == n0, "السطر السريع اتسجل في الذاكرة"
    await bot._app_chat("dev-brief", "لخصلي الحرب العالمية التانية في كلمتين", None, "ar")
    assert "سطر واحد قصير" not in SYS[-1], "الرد الكامل أخد تعليمات السريع"
    assert msg_count(uid_brief) > n0, "الرد الكامل ما اتسجلش في الذاكرة"
    print("السريع: سطر واحد وسقف 90 توكن ومن غير تسجيل، والكامل بيتسجل (PASS)")

    before = len(SYS)
    await bot._app_chat("dev-ar", "اشرحلي يعني إيه صبر في سطرين", None, "ar")
    assert len(SYS) == before + 1, "الرسالة العربي ما وصلتش للموديل"
    assert "Answer in English only" not in SYS[-1], "عربي أخد تعليمات إنجليزي"
    print("اللغة: إنجليزي بيطلب رد إنجليزي، وعربي ما بياخدهاش (PASS)")


asyncio.run(run_engine())

# ---------------------------------------------------------------- 4) الحاجات اللي على HTTP
# في الإنتاج الـloop بتاع البوت شغال طول الوقت؛ هنا بنعمل واحد شغال للاختبار
LOOP = asyncio.new_event_loop()
threading.Thread(target=LOOP.run_forever, daemon=True).start()
bot._APP_STATE["loop"] = LOOP
server = ThreadingHTTPServer(("127.0.0.1", 0), bot._HealthHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"


LAST_HEADERS: dict = {}


def post(body: dict | bytes, key: str | None = "test-secret-123",
         origin: str | None = "https://sanad-ai.web.app") -> tuple[int, dict]:
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(BASE + "/chat", data=raw, method="POST")
    req.add_header("Content-Type", "application/json")
    if key is not None:
        req.add_header("X-Sanad-Key", key)
    if origin:
        req.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            LAST_HEADERS.clear()
            LAST_HEADERS.update(dict(resp.headers))
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


bot._APP_RL.clear()
code, payload = post({"device": "dev-a", "text": "إزيك"})
assert code == 200, (code, payload)
assert payload["reply"], payload
assert LAST_HEADERS.get("Access-Control-Allow-Origin") == "https://sanad-ai.web.app", LAST_HEADERS

code, payload = post({"device": "dev-a", "text": "إزيك"}, key="wrong")
assert code == 403 and payload["error"] == "bad_key", (code, payload)

code, payload = post({"device": "dev-a", "text": ""})
assert code == 400 and payload["error"] == "empty", (code, payload)

code, payload = post({"text": "مين معايا"})
assert code == 400 and payload["error"] == "no_identity", (code, payload)

code, payload = post(b"{not json")
assert code == 400 and payload["error"] == "bad_json", (code, payload)

def post_token(token: str, body: dict) -> tuple[int, dict]:
    req = urllib.request.Request(BASE + "/chat", data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


code, payload = post_token(GOOD_TOKEN, {"device": "dev-a", "text": "إزيك"})
assert code == 200, (code, payload)
code, payload = post_token("junk", {"device": "dev-a", "text": "إزيك"})
assert code == 401 and payload["error"] == "bad_token", (code, payload)
code, payload = post_token(GOOD_TOKEN, {"text": "من غير جهاز"})
assert code == 200, (code, payload)
print("HTTP: التوكن بيمشي من غير مفتاح، والتوكن الغلط 401 (PASS)")

bot._APP_RL.clear()
bot._APP_RL["ip:127.0.0.1"] = [bot.time.time()] * bot.APP_IP_PER_MIN
code, payload = post({"device": "dev-a", "text": "إزيك"})
assert code == 429 and payload["error"] == "slow_down", (code, payload)
bot._APP_RL.clear()

# الراوت الإداري للذاكرة: مفتاح مطلوب، ومن غير قاعدة بيانات بيرجع no_store
def admin(body: dict, key: str | None = "test-secret-123") -> tuple[int, dict]:
    req = urllib.request.Request(BASE + "/admin/mem", data=json.dumps(body).encode(),
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("X-Sanad-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


code, payload = admin({"uid": 123}, key="wrong")
assert code == 403 and payload["error"] == "bad_key", (code, payload)
code, payload = admin({"uid": 123})
assert code == 200 and payload.get("error") == "no_store", (code, payload)
code, payload = admin({"uid": "x"})
assert code == 400 and payload["error"] == "bad_uid", (code, payload)
code, payload = admin({"uids": 1})
assert code == 200 and payload.get("uids") == [], (code, payload)
print("الراوت الإداري: مفتاح مطلوب، وشكل الرد صح (PASS)")

saved = os.environ.pop("SANAD_CHAT_SECRET")
code, payload = post({"device": "dev-a", "text": "إزيك"})
assert code == 503 and payload["error"] == "chat_off", (code, payload)
os.environ["SANAD_CHAT_SECRET"] = saved

def preflight(origin: str) -> dict:
    req = urllib.request.Request(BASE + "/chat", method="OPTIONS")
    req.add_header("Origin", origin)
    req.add_header("Access-Control-Request-Headers", "authorization,content-type")
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 204, resp.status
        return dict(resp.headers)


h = preflight("https://sanad-ai.web.app")
assert h.get("Access-Control-Allow-Origin") == "https://sanad-ai.web.app", h
assert "authorization" in (h.get("Access-Control-Allow-Headers") or "").lower(), h
assert "x-sanad-key" in (h.get("Access-Control-Allow-Headers") or "").lower(), h
assert "origin" in (h.get("Vary") or "").lower(), h
hp = preflight("https://mostaf3m--preview-abc123.web.app")
assert hp.get("Access-Control-Allow-Origin") == "https://mostaf3m--preview-abc123.web.app", hp
he = preflight("https://evil.example")
assert not he.get("Access-Control-Allow-Origin"), he
print("CORS: الأصل بيترجع زي ما هو، المعاينة مسموحة، والغريب مرفوض (PASS)")

bot._APP_RL.clear()
code, payload = post({"device": "dev-a", "text": "إزيك"}, origin="https://evil.example")
assert code == 403 and payload["error"] == "bad_origin", (code, payload)
bot._APP_RL.clear()
print("HTTP: 200 للمفتاح الصح، 403 للغلط، 400 للناقص، 429 للحد، 503 من غير مفتاح، CORS تمام (PASS)")

# مسار التطبيق ما بيسيبش أثر في مسار الفحص القديم
code, _ = post({"device": "dev-a", "text": "إزيك"})
assert code == 200
server.shutdown()
print("كل اختبارات /chat عدّت")
