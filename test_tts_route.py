"""اختبار /tts: تحقق زي /chat، بثّ، كاش، تسلسل الطلبات المتزامنة، ومسار احتياطي."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

import bot

SECRET = "test-secret-tts"
os.environ["SANAD_CHAT_SECRET"] = SECRET
bot.init(os.path.join(os.environ.get("TMPDIR", "/tmp"), "tts-test"))

FAKE = b"ID3" + b"\x00" * 200
GFAKE = b"ID3" + b"\x11" * 300
CHUNKS = [b"ID3aaa", b"bbbb", b"cc"]
CALLS = {"stream": 0, "speak": 0}


async def fake_speak(text, voice, out_path, attempts=3):
    CALLS["speak"] += 1
    out_path.write_bytes(FAKE)


async def stream_ok(self, text, voice, connector=None):
    CALLS["stream"] += 1
    for piece in CHUNKS:
        await __import__("asyncio").sleep(0.15)
        yield piece


async def stream_dead(self, text, voice, connector=None):
    CALLS["stream"] += 1
    raise RuntimeError("edge-tts down")
    yield b""  # pragma: no cover


async def fake_google(text, lang="ar"):
    CALLS["google"] = CALLS.get("google", 0) + 1
    return GFAKE


bot.speak = fake_speak
bot._google_tts = fake_google

server = bot.ThreadingHTTPServer(("127.0.0.1", 0), bot._HealthHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"


def post(path, payload, headers=None):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


bot._HealthHandler._tts_stream = stream_ok

status, _h, body = post("/tts", {"text": "أهلاً"})
assert status == 403 and b"bad_key" in body, (status, body)
print("من غير مفتاح: 403 (PASS)")

status, _h, body = post("/tts", {"text": "  "}, {"X-Sanad-Key": SECRET})
assert status == 400 and b"empty" in body, (status, body)
print("نص فاضي: 400 (PASS)")

status, _h, body = post("/tts", {"text": "أهلاً", "voice": "evil;rm -rf"},
                        {"X-Sanad-Key": SECRET})
assert status == 400 and b"bad_voice" in body, (status, body)
print("اسم صوت غلط: 400 (PASS)")

status, headers, body = post("/tts", {"text": "صباح الخير يا مصطفى"}, {"X-Sanad-Key": SECRET})
assert status == 200 and headers.get("Content-Type") == "audio/mpeg", (status, headers)
assert body == b"".join(CHUNKS), body
assert "Content-Length" not in headers, headers
print("بثّ: 200 و audio/mpeg من غير Content-Length (PASS)")

before = CALLS["stream"]
status, headers, body = post("/tts", {"text": "صباح الخير يا مصطفى"}, {"X-Sanad-Key": SECRET})
assert status == 200 and body == b"".join(CHUNKS), body
assert headers.get("Content-Length") == str(len(b"".join(CHUNKS))), headers
assert CALLS["stream"] == before, CALLS
print("نفس النص تاني: من الكاش من غير نداء جديد (PASS)")

bot._HealthHandler._tts_stream = stream_dead
status, headers, body = post("/tts", {"text": "نص جديد خالص للاحتياطي"}, {"X-Sanad-Key": SECRET})
assert status == 200 and body == GFAKE, (status, body[:20])
assert headers.get("Content-Length") == str(len(GFAKE)), headers
assert CALLS.get("google") == 1, CALLS
print("edge فشل: المزوّد الاحتياطي بيرد صوت كامل (PASS)")

bot._HealthHandler._tts_stream = stream_ok
bot._TTS_EDGE["cool_until"] = 0.0
bot._TTS_EDGE["fails"] = 0
out: dict = {}


def fire(key):
    out[key] = post("/tts", {"text": "طلبين مع بعض في نفس اللحظة"}, {"X-Sanad-Key": SECRET})


t1 = threading.Thread(target=fire, args=("A",))
t2 = threading.Thread(target=fire, args=("B",))
start = time.monotonic()
t1.start()
time.sleep(0.3)
t2.start()
t1.join()
t2.join()
elapsed = time.monotonic() - start
assert out["A"][0] == 200 and out["B"][0] == 200, out
assert out["A"][2] == out["B"][2] == b"".join(CHUNKS), out
print(f"طلبين متزامنين: الاتنين 200 في {elapsed:.2f}s (PASS)")

req = urllib.request.Request(BASE + "/tts", method="GET")
try:
    with urllib.request.urlopen(req, timeout=10) as resp:
        status = resp.status
except urllib.error.HTTPError as exc:
    status = exc.code
assert status == 404, status
print("GET /tts: 404 زي باقي المسارات (PASS)")

server.shutdown()
print("كل اختبارات /tts عدّت")
