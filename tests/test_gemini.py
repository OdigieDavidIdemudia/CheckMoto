from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import gemini_client
from app.audio_analysis import to_wav_bytes
import numpy as np


class FakeResponse:
    def __init__(self, status: int, payload):
        self.status_code = status
        self._payload = payload
        self.text = payload if isinstance(payload, str) else json.dumps(payload)

    def json(self):
        return self._payload


def ok_body(result: dict) -> dict:
    return {
        "candidates": [
            {"content": {"parts": [{"text": json.dumps(result)}]}, "finishReason": "STOP"}
        ]
    }


def reset_rotation() -> None:
    gemini_client._counter = itertools.count()


def test_key_rotation() -> None:
    reset_rotation()
    calls: list[str] = []

    def poster(url, params=None, json=None, timeout=None):
        calls.append(params["key"])
        if params["key"] == "bad":
            return FakeResponse(429, "quota exceeded")
        return FakeResponse(200, ok_body({"audio_severity": "minor", "dashboard_severity": "none"}))

    result = gemini_client.generate_json("prompt", keys=["bad", "good"], models=["m"], poster=poster)
    assert result["audio_severity"] == "minor"
    assert calls[0] == "bad" and calls[1] == "good", calls
    print("key rotation: ok")


def test_model_fallback() -> None:
    reset_rotation()
    urls: list[str] = []

    def poster(url, params=None, json=None, timeout=None):
        urls.append(url)
        if "m1" in url:
            return FakeResponse(404, "model not found")
        return FakeResponse(200, ok_body({"audio_severity": "none", "dashboard_severity": "severe"}))

    result = gemini_client.generate_json("prompt", keys=["k"], models=["m1", "m2"], poster=poster)
    assert result["dashboard_severity"] == "severe"
    assert "m1" in urls[0] and "m2" in urls[-1], urls
    print("model fallback: ok")


def test_all_fail() -> None:
    reset_rotation()

    def poster(url, params=None, json=None, timeout=None):
        return FakeResponse(500, "boom")

    try:
        gemini_client.generate_json("prompt", keys=["k"], models=["m"], poster=poster)
    except gemini_client.GeminiError as exc:
        assert "Gemini request failed" in str(exc)
        print("all fail: ok")
        return
    raise AssertionError("expected GeminiError")


def test_validate_keys() -> None:
    def poster(url, params=None, json=None, timeout=None):
        if params["key"] == "ok":
            return FakeResponse(200, {"models": [{"name": "a"}, {"name": "b"}]})
        return FakeResponse(403, "forbidden")

    rows = gemini_client.validate_keys(["ok", "bad"], poster=poster)
    assert rows[0]["ok"] and rows[0]["models"] == 2
    assert not rows[1]["ok"]
    print("validate keys: ok")


def test_parse_json_block() -> None:
    assert gemini_client.parse_json_block('```json\n{"a": 1}\n```') == {"a": 1}
    assert gemini_client.parse_json_block('noise {"a": 2} tail') == {"a": 2}
    repaired = '{"a": "line one\nline two"}'
    assert gemini_client.parse_json_block(repaired)["a"].startswith("line one")
    print("json repair: ok")


def test_wav_encoding() -> None:
    data = to_wav_bytes(np.zeros(1600, dtype=np.float32))
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE", data[:12]
    assert len(data) > 1600
    print("wav encoding: ok")


if __name__ == "__main__":
    test_key_rotation()
    test_model_fallback()
    test_all_fail()
    test_validate_keys()
    test_parse_json_block()
    test_wav_encoding()
    print("Gemini client tests passed.")
