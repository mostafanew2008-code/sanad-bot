"""اختبار شكل التفكير من أول نداء: الموديل اللي بيرفض thinkingBudget مايدفعش 400 كل restart."""
from __future__ import annotations

import asyncio
import json
import types

import bot

SETTINGS = types.SimpleNamespace(gemini_api_key="test-key", thinking_budget=0)
OK_BODY = {"candidates": [{"content": {"parts": [{"text": "تمام"}]}, "finishReason": "STOP"}],
           "usageMetadata": {"totalTokenCount": 10}}


class Resp:
    def __init__(self, code, body):
        self.status_code = code
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class Client:
    def __init__(self):
        self.calls = []

    async def post(self, url, json=None, headers=None):
        payload = json or {}
        self.calls.append(payload.get("generationConfig") or {})
        cfg = (payload.get("generationConfig") or {}).get("thinkingConfig") or {}
        if "thinkingBudget" in cfg:
            return Resp(400, {"error": {"code": 400, "message": "Request contains an invalid argument."}})
        return Resp(200, OK_BODY)


async def main():
    bot._THINK_MODE.clear()
    bot._THINK_MODE.update({m: "level" for m in bot._THINK_LEVEL_MODELS})

    c = Client()
    text, _ = await bot._gemini(c, SETTINGS, "gemini-3.5-flash-lite", "sys",
                                [{"role": "user", "parts": [{"text": "هاي"}]}], 200)
    assert text == "تمام", text
    assert len(c.calls) == 1, c.calls
    assert c.calls[0]["thinkingConfig"] == {"thinkingLevel": "low"}, c.calls[0]
    print("أول نداء للموديل المسجل: نداء واحد بس وبشكل level (PASS)")

    bot._THINK_MODE.clear()
    c2 = Client()
    text2, _ = await bot._gemini(c2, SETTINGS, "gemini-3.1-flash-lite", "sys",
                                 [{"role": "user", "parts": [{"text": "هاي"}]}], 200)
    assert text2 == "تمام"
    assert len(c2.calls) == 2, c2.calls
    assert bot._THINK_MODE.get("gemini-3.1-flash-lite") == "level", bot._THINK_MODE
    print("موديل جديد: بيجرب مرة وبيتعلم المستوى (PASS)")


asyncio.run(main())
print("كل اختبارات شكل التفكير عدّت")
