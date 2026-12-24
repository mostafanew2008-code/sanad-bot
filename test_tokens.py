"""اختبار تسجيل أرقام الموديل: سبب الوقوف وتوكنز التفكير في كل نداء.

الباج اللي بيمنعه: رد بيتقطع في نص الجملة ومفيش في اللوج أي رقم يقول ليه
(MAX_TOKENS؟ ولا الموديل خلص لوحده؟ ولا التفكير أكل الميزانية؟).
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import types

import bot

SETTINGS = types.SimpleNamespace(gemini_api_key="test-key", thinking_budget=0)


def _capture():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setLevel(logging.INFO)
    log = logging.getLogger(bot.log.name)
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return stream, handler, log


class _Resp:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


class _Client:
    """عميل وهمي: بيرد بالبيانات اللي بنحددها، وبيسجل الطلب اللي اتبعت."""

    def __init__(self, data, lines=None):
        self.data = data
        self.lines = lines or []
        self.requests: list[dict] = []

    async def post(self, url, json=None, headers=None):
        self.requests.append(json or {})
        return _Resp(self.data)

    def stream(self, method, url, json=None, headers=None):
        self.requests.append(json or {})
        return _Stream(self.lines)


class _Stream:
    status_code = 200

    def __init__(self, lines):
        self._lines = lines

    async def aread(self):
        return b""

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


CONTENTS = [{"role": "user", "parts": [{"text": "إنت مين؟"}]}]

# ------------------------------------------------------------------ 1) نداء عادي
CUT = {
    "candidates": [{"content": {"parts": [{"text": "صاحب البوت عملي."}]},
                    "finishReason": "MAX_TOKENS"}],
    "usageMetadata": {"promptTokenCount": 900, "candidatesTokenCount": 42,
                      "thoughtsTokenCount": 298, "totalTokenCount": 1240},
}
stream, handler, log = _capture()
try:
    client = _Client(CUT)
    text, tokens = asyncio.run(
        bot._gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340))
finally:
    log.removeHandler(handler)
out = stream.getvalue()
assert text == "صاحب البوت عملي.", text
assert tokens == 1240, tokens
assert "SANAD_TOKENS" in out, out
assert "finish=MAX_TOKENS" in out, out
assert "thoughts=298" in out, out
assert "out=42" in out, out
assert "max=340" in out, out
assert "answer=340" in out, out
assert "صاحب" not in out, "نص الرد اتسجل في اللوج"
print("النداء العادي: finishReason والتوكنز (منهم التفكير) بيتسجلوا، من غير نص الرد (PASS)")

# ------------------------------------------------------------------ 2) نداء البث
LINES = [
    'data: {"candidates":[{"content":{"parts":[{"text":"أهلاً، "}]}}]}',
    'data: {"candidates":[{"content":{"parts":[{"text":"أنا سند."}]},"finishReason":"STOP"}],'
    ' "usageMetadata":{"promptTokenCount":900,"candidatesTokenCount":18,'
    ' "thoughtsTokenCount":0,"totalTokenCount":918}}',
]
stream, handler, log = _capture()
try:
    client = _Client({}, LINES)
    text = asyncio.run(bot._collect(
        bot._stream_gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340), None))
finally:
    log.removeHandler(handler)
out = stream.getvalue()
assert text == "أهلاً، أنا سند.", text
assert "call=stream" in out, out
assert "finish=STOP" in out, out
assert "thoughts=0" in out, out
assert "chars=15" in out, out
print("البث: نفس الأرقام بتتسجل من آخر جزء (PASS)")

# ------------------------------------------------------------------ 3) البث بيسجل التفكير
LINES_THINK = [
    'data: {"candidates":[{"content":{"parts":[{"text":"تفكير داخلي طويل","thought":true}]}}]}',
    'data: {"candidates":[{"content":{"parts":[{"text":"رد قصير"}]},"finishReason":"MAX_TOKENS"}],'
    ' "usageMetadata":{"promptTokenCount":900,"candidatesTokenCount":9,'
    ' "thoughtsTokenCount":301,"totalTokenCount":1210}}',
]
stream, handler, log = _capture()
try:
    client = _Client({}, LINES_THINK)
    text = asyncio.run(bot._collect(
        bot._stream_gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340), None))
finally:
    log.removeHandler(handler)
out = stream.getvalue()
assert text == "رد قصير", text
assert "thought_chars=16" in out, out
assert "thoughts=301" in out, out
assert "finish=MAX_TOKENS" in out, out
print("البث: أجزاء التفكير بتتحسب ومش بتتحسب في نص الرد (PASS)")

# ------------------------------------------------------------------ 4) التفكير مقفول في الطلب
client = _Client(CUT)
asyncio.run(bot._gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340))
sent = client.requests[0]
assert sent["generationConfig"]["maxOutputTokens"] == 340, sent
assert sent["generationConfig"].get("thinkingConfig") == {"thinkingBudget": 0}, sent
print("الطلب: سقف الرد 340 وthinkingBudget=0 زي ما الإعدادات بتقول (PASS)")

# ------------------------------------------------------------------ 5) التفكير شغال: للرد ميزانيته لوحده
bot._THINK_MODE["gemini-test"] = "level"
try:
    stream, handler, log = _capture()
    try:
        client = _Client(CUT)
        asyncio.run(bot._gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340))
    finally:
        log.removeHandler(handler)
    out = stream.getvalue()
    sent = client.requests[0]
    assert "think=level" in out, out
    assert "answer=340" in out, out
    assert "max=852" in out, out
    assert sent["generationConfig"]["maxOutputTokens"] == 852, sent
    assert sent["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}, sent
finally:
    bot._THINK_MODE.pop("gemini-test", None)
print("التفكير شغال: الرد ليه 340 لوحده و512 للتفكير فوقهم (PASS)")

# ------------------------------------------------------------------ 6) ونفس الحاجة في البث
bot._THINK_MODE["gemini-test"] = "level"
try:
    stream, handler, log = _capture()
    try:
        client = _Client({}, LINES)
        asyncio.run(bot._collect(
            bot._stream_gemini(client, SETTINGS, "gemini-test", "sys", CONTENTS, 340), None))
    finally:
        log.removeHandler(handler)
    out = stream.getvalue()
    assert "answer=340" in out and "max=852" in out, out
finally:
    bot._THINK_MODE.pop("gemini-test", None)
print("البث مع التفكير: نفس الميزانية المنفصلة (PASS)")

# ------------------------------------------------------------------ 5) سؤال الهوية له رد كامل
CHAT = bot.chat_system(user_name=None, mode=None, extra="")
assert "إنت مين" in CHAT and "أنا سند، مساعدك: بظبط" in CHAT, "سؤال الهوية مش متغطي برد كامل"
assert "صاحب البوت عملي" in CHAT, "رد «مين عملك» اتشال"
assert "مساعدك على تيليجرام" not in CHAT, "رد الهوية لسه بيسمي قناة"
print("البرومبت: «إنت مين» له رد كامل ومحايد للقناة، و«مين عملك» زي ما هو (PASS)")

print("كل اختبارات أرقام الموديل عدّت")
