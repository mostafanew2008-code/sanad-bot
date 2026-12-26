"""اختبار حدود التطبيق بعد التدقيق الأمني: عنوان العميل الحقيقي، وحد يومي للـIP،
وسقف عام بيحتفظ بجزء للمالك.

الباج اللي بيمنعه: حد الدقيقة كان على أول سطر في X-Forwarded-For (اللي العميل بيكتبه)،
ومفيش حد يومي للـIP ولا سقف عام، فحسابات مجهولة تقدر تفتح وتستهلك بلا نهاية.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import bot

bot.init(tempfile.mkdtemp())
os.environ["SANAD_CHAT_SECRET"] = "test-secret-123"


class _H:
    def __init__(self, data: dict):
        self._d = {k.lower(): v for k, v in data.items()}

    def get(self, key, default=None):
        return self._d.get(key.lower(), default)


# ---------------------------------------------------------------- 1) عنوان العميل
assert bot._app_client_ip(_H({"CF-Connecting-IP": "9.9.9.9",
                              "X-Forwarded-For": "1.1.1.1, 2.2.2.2"})) == "9.9.9.9"
assert bot._app_client_ip(_H({"X-Forwarded-For": "6.6.6.6, 7.7.7.7, 8.8.8.8"})) == "8.8.8.8", \
    "خد أول قفزة (اللي العميل بيكتبها) بدل آخر قفزة"
assert bot._app_client_ip(_H({"X-Forwarded-For": "5.5.5.5"})) == "5.5.5.5"
assert bot._app_client_ip(_H({})) == ""
print("عنوان العميل: CF الأول وآخر قفزة في XFF، وأول قفزة مزيفة بتتجاهل (PASS)")

# ---------------------------------------------------------------- 2) حد يومي للـIP
bot._APP_RL.clear()
for _ in range(bot.APP_IP_PER_DAY):
    assert bot._app_rl_ok("ipd:1.2.3.4", bot.APP_IP_PER_DAY, 86400.0)
assert not bot._app_rl_ok("ipd:1.2.3.4", bot.APP_IP_PER_DAY, 86400.0), "حد اليوم للـIP مش شغال"
assert bot._app_rl_ok("ipd:5.6.7.8", bot.APP_IP_PER_DAY, 86400.0), "حد IP تاني اتقفل مع الأول"
bot._APP_RL.clear()
print(f"حد يومي للـIP: {bot.APP_IP_PER_DAY} في اليوم، ومستقل لكل عنوان (PASS)")

# ---------------------------------------------------------------- 3) السقف العام والحجز
saved = (bot.APP_GLOBAL_PER_DAY, bot.APP_GLOBAL_RESERVE)
bot.APP_GLOBAL_PER_DAY, bot.APP_GLOBAL_RESERVE = 5, 2
try:
    bot._APP_RL.clear()
    bot._APP_RL["global:day"] = [time.time() for _ in range(2)]
    assert bot._app_global_ok(False) is True, "السقف قفل بدري"
    bot._APP_RL["global:day"] = [time.time() for _ in range(3)]
    assert bot._app_global_ok(False) is False, "الحجز اتصرف لغريب"
    assert bot._app_global_ok(True) is True, "المالك اتقفل برضه"
    bot._APP_RL["global:day"] = [time.time() for _ in range(6)]
    assert bot._app_global_ok(False) is False
    assert bot._app_global_ok(True) is True, "المالك لازم يعدي مهما كان"
finally:
    bot.APP_GLOBAL_PER_DAY, bot.APP_GLOBAL_RESERVE = saved
    bot._APP_RL.clear()
print("السقف العام: الغريب بيقف عند السقف ناقص الحجز، والمالك بيعدي (PASS)")

# ---------------------------------------------------------------- 4) على الـHTTP
SETTINGS = type("S", (), {"memory_turns": 6, "daily_search_limit": 3, "enable_search": False,
                          "daily_limit": 200, "model_chain": ["x"], "owner_id": 0,
                          "gemini_api_key": "", "groq_api_key": "", "openrouter_api_key": "",
                          "tavily_api_key": "", "bot_token": "", "port": 0, "data_dir": "",
                          "open_signup": False})()
FAKE_APP = type("A", (), {"bot_data": {"settings": SETTINGS}, "bot": None})()


class _Reply:
    def __init__(self, text):
        self.text = text


async def fake_chat(settings, system, convo, prompt, **kwargs):
    return _Reply("تمام.")


bot.chat = fake_chat

import asyncio

LOOP = asyncio.new_event_loop()
threading.Thread(target=LOOP.run_forever, daemon=True).start()
bot._APP_STATE["app"] = FAKE_APP
bot._APP_STATE["loop"] = LOOP

server = ThreadingHTTPServer(("127.0.0.1", 0), bot._HealthHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"


def call(body: dict, headers: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(BASE + "/chat", data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


# حد الـIP اليومي على المسار الحقيقي
bot._APP_RL.clear()
bot.APP_IP_PER_DAY = 2
try:
    assert call({"device": "ip-a", "text": "أهلاً"}, {"X-Sanad-Key": "test-secret-123"})[0] == 200
    assert call({"device": "ip-b", "text": "أهلاً"}, {"X-Sanad-Key": "test-secret-123"})[0] == 200
    code, payload = call({"device": "ip-c", "text": "أهلاً"}, {"X-Sanad-Key": "test-secret-123"})
    assert code == 429 and payload["error"] == "daily", (code, payload)
finally:
    bot.APP_IP_PER_DAY = saved and 200
    bot._APP_RL.clear()

# تدوير الهيدر ما بيفكش الحد: العميل بيغيّر أول قفزة، وآخر قفزة هي الحقيقية
bot.APP_IP_PER_DAY = 2
try:
    for i in range(2):
        code, _ = call({"device": f"rot-{i}", "text": "أهلاً"},
                       {"X-Sanad-Key": "test-secret-123",
                        "X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"})
        assert code == 200, code
    code, payload = call({"device": "rot-x", "text": "أهلاً"},
                         {"X-Sanad-Key": "test-secret-123",
                          "X-Forwarded-For": "10.9.9.9, 203.0.113.7"})
    assert code == 429 and payload["error"] == "daily", (code, payload)
finally:
    bot.APP_IP_PER_DAY = 200
    bot._APP_RL.clear()
print("على الـHTTP: الحد اليومي للـIP بيشتغل، وتدوير أول قفزة ما بيفكوش (PASS)")

# ---------------------------------------------------------------- 5) GET: /health بس
def get(path: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(BASE + path, timeout=15) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


for p_ in ("/chat", "/admin/mem", "/stats", "/docs", "/memtest"):
    code, body = get(p_)
    assert code == 404 and body == "", (p_, code, body)
code, body = get("/health")
assert code in (200, 503) and "sanad" in body, (code, body)
code, body = get("/")
assert code == 200 and body == "ok", (code, body)
print("GET: /health بس، وأي مسار تاني 404 فاضي (PASS)")

server.shutdown()
print("كل اختبارات الحدود عدّت")
