"""اختبار /tts: تحقق زي /chat، صوت mp3 حقيقي الشكل، ورفض النص الفاضي والصوت الغلط."""
from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request

import bot

SECRET = "test-secret-tts"
os.environ["SANAD_CHAT_SECRET"] = SECRET
bot.init(tempfile_dir := os.path.join(os.environ.get("TMPDIR", "/tmp"), "tts-test"))

FAKE = b"ID3" + b"\x00" * 200


async def fake_speak(text, voice, out_path, attempts=3):
    assert text and voice
    out_path.write_bytes(FAKE)


bot.speak = fake_speak

server = bot.ThreadingHTTPServer(("127.0.0.1", 0), bot._HealthHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"


def post(path, payload, headers=None):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.headers.get("Content-Type"), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type"), exc.read()


status, _ct, body = post("/tts", {"text": "أهلاً"})
assert status == 403 and b"bad_key" in body, (status, body)
print("من غير مفتاح: 403 (PASS)")

status, _ct, body = post("/tts", {"text": "  "}, {"X-Sanad-Key": SECRET})
assert status == 400 and b"empty" in body, (status, body)
print("نص فاضي: 400 (PASS)")

status, _ct, body = post("/tts", {"text": "أهلاً", "voice": "evil;rm -rf"},
                         {"X-Sanad-Key": SECRET})
assert status == 400 and b"bad_voice" in body, (status, body)
print("اسم صوت غلط: 400 (PASS)")

status, ctype, body = post("/tts", {"text": "صباح الخير يا مصطفى"}, {"X-Sanad-Key": SECRET})
assert status == 200 and ctype == "audio/mpeg", (status, ctype)
assert body == FAKE, body[:20]
print("طلب سليم: 200 و audio/mpeg (PASS)")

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
