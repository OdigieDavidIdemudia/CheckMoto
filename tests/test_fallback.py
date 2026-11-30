from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import gemini_client, opencode_go


class FakeResponse:
    def __init__(self, status: int, payload):
        self.status_code = status
        self._payload = payload
        self.text = payload if isinstance(payload, str) else json.dumps(payload)

    def json(self):
        return self._payload


def test_only_deepseek_model() -> None:
    assert opencode_go.MODEL == "deepseek-v4.1-flash"
    assert opencode_go.BASE.endswith("/inference/go/openai/v1")


def test_parts_conversion() -> None:
    parts = [
        {"text": "hello"},
        {"inlineData": {"mimeType": "image/jpeg", "data": "abc"}},
        {"inlineData": {"mimeType": "audio/wav", "data": "zzz"}},
    ]
    content, audio_skipped = opencode_go._content(parts)
    assert audio_skipped is True
    assert content[0] == {"type": "text", "text": "hello"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "data:image/jpeg;base64,abc"
    assert all("audio" not in json.dumps(item) for item in content)
    print("parts conversion: ok")


def test_fallback_when_gemini_fails() -> None:
    original_post = gemini_client._post
    original_fallback = opencode_go.generate_json
    original_configured = opencode_go.configured
    calls: list[str] = []

    def fake_post(url, params=None, json=None, timeout=60.0):
        calls.append(url)
        return FakeResponse(503, "high demand")

    def fake_fallback(prompt, **kwargs):
        calls.append("fallback")
        return {"items": [], "_provider": "opencode-go"}

    gemini_client._post = fake_post
    opencode_go.generate_json = fake_fallback
    opencode_go.configured = lambda: True
    gemini_client.reset_circuit()
    try:
        data = gemini_client.generate_json(
            "prompt",
            keys=["k"],
            models=["primary"],
            schema={"type": "OBJECT"},
            timeout=5,
        )
        assert data["_provider"] == "opencode-go", data
        assert calls[-1] == "fallback", calls

        # Circuit open: the next call skips Gemini and goes straight to fallback.
        calls.clear()
        again = gemini_client.generate_json("prompt", keys=["k"], models=["primary"], timeout=5)
        assert again["_provider"] == "opencode-go"
        assert calls == ["fallback"], calls
    finally:
        gemini_client._post = original_post
        opencode_go.generate_json = original_fallback
        opencode_go.configured = original_configured
        gemini_client.reset_circuit()
    print("gemini failure -> deepseek fallback: ok")


if __name__ == "__main__":
    test_only_deepseek_model()
    test_parts_conversion()
    test_fallback_when_gemini_fails()
    print("Fallback tests passed.")
