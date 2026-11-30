from __future__ import annotations

"""Gemini REST client with key rotation and model fallback.

Ported from PrivBox (`api/lib/gemini_client.py`), which proved the pattern on the
free tier: each call starts at the next key so quota spreads across keys, and a
quota/availability failure falls through to the next key, then the next model.

Talks to the REST `v1beta` endpoint over httpx, so there is no SDK version drift.

CLI:
    python -m app.gemini_client --check
"""

import itertools
import json
import sys
import threading
import time
from typing import Any, Callable

import httpx

from app import opencode_go
from app.config import get_settings
from app.json_utils import parse_json_block

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_FALLBACKS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash"]

_counter = itertools.count()
_counter_lock = threading.Lock()

Poster = Callable[..., Any]


class GeminiError(RuntimeError):
    pass


def _post(url: str, params: dict | None = None, json: dict | None = None, timeout: float = 60.0) -> Any:
    return httpx.post(url, params=params, json=json, timeout=timeout)


def _ordered_keys(keys: list[str] | None) -> list[str]:
    pool = [key for key in (keys or get_settings().gemini_api_keys) if key]
    if not pool:
        raise GeminiError("No Gemini API key configured.")
    with _counter_lock:
        start = next(_counter) % len(pool)
    return pool[start:] + pool[:start]


def _should_failover(status: int, detail: str) -> bool:
    if status in (401, 403, 404, 429, 500, 502, 503, 504):
        return True
    low = detail.lower()
    return status == 400 and ("api key" in low or "quota" in low)


def _extract_text(data: dict[str, Any]) -> str:
    candidates = data.get("candidates") or []
    if not candidates:
        blocked = (data.get("promptFeedback") or {}).get("blockReason")
        raise GeminiError(f"No candidates{(' (blocked: ' + blocked + ')') if blocked else ''}.")
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    text = "".join(str(part.get("text", "")) for part in parts).strip()
    if text:
        return text
    reason = candidates[0].get("finishReason") or "unknown"
    raise GeminiError(f"Empty response (finishReason={reason}).")


_GEMINI_COOLDOWN_SECONDS = 300
_gemini_down_until = 0.0


def gemini_available() -> bool:
    """False while a recent Gemini failure is cooling down."""
    return time.time() >= _gemini_down_until


def _mark_gemini_down() -> None:
    global _gemini_down_until
    _gemini_down_until = time.time() + _GEMINI_COOLDOWN_SECONDS


def reset_circuit() -> None:
    """Forget a cooldown (tests and an explicit retry from the CLI)."""
    global _gemini_down_until
    _gemini_down_until = 0.0


def generate_json(
    prompt: str,
    *,
    system: str = "",
    parts: list[dict[str, Any]] | None = None,
    schema: dict[str, Any] | None = None,
    models: list[str] | None = None,
    keys: list[str] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 900,
    timeout: float = 60.0,
    poster: Poster | None = None,
) -> dict[str, Any]:
    """Generate one JSON object.

    Gemini is primary: keys rotate, then models fall back. If all of that fails,
    the only permitted fallback is OpenCode Go `deepseek-v4.1-flash`. A failed
    Gemini is remembered for five minutes so callers do not pay the timeout on
    every request while it is down.
    """
    settings = get_settings()
    errors: list[str] = []
    started = time.time()
    fallback_ready = poster is None and opencode_go.configured()

    def call_fallback() -> dict[str, Any]:
        data = opencode_go.generate_json(
            prompt,
            system=system,
            parts=parts,
            schema=schema,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        data.setdefault("_provider", "opencode-go")
        return data

    if fallback_ready and not gemini_available():
        try:
            return call_fallback()
        except Exception as exc:  # noqa: BLE001 - fall through to Gemini
            errors.append(f"[opencode-go] {exc}")

    requested = settings.gemini_model
    chain: list[str] = []
    for name in models or [requested, *settings.gemini_model_fallbacks]:
        if name and name not in chain:
            chain.append(name)

    try:
        pool = _ordered_keys(keys)
    except GeminiError as exc:
        errors.append(str(exc))
        if fallback_ready:
            try:
                return call_fallback()
            except Exception as fallback_exc:  # noqa: BLE001
                errors.append(f"[opencode-go] {fallback_exc}")
        raise GeminiError("Gemini request failed: " + " | ".join(errors[-3:])) from exc

    post = poster or _post

    content_parts: list[dict[str, Any]] = [{"text": prompt}, *(parts or [])]
    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": content_parts}],
        "generationConfig": {
            "temperature": float(temperature),
            "maxOutputTokens": int(max_tokens),
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if schema is not None:
        payload["generationConfig"]["responseMimeType"] = "application/json"
        payload["generationConfig"]["responseSchema"] = schema

    timed_out = False
    for model in chain:
        url = f"{BASE}/{model}:generateContent"
        model_blocked = False
        for index, key in enumerate(pool):
            remaining = timeout - (time.time() - started)
            if remaining <= 1:
                timed_out = True
                break
            try:
                response = post(
                    url,
                    params={"key": key},
                    json=payload,
                    timeout=min(timeout, max(1.0, remaining)),
                )
            except httpx.TimeoutException as exc:
                errors.append(f"[{model}] key {index + 1}: {exc.__class__.__name__}")
                timed_out = True
                break
            except Exception as exc:  # noqa: BLE001 - network errors fail over
                errors.append(f"[{model}] key {index + 1}: {exc.__class__.__name__}")
                continue

            if response.status_code == 200:
                try:
                    data = parse_json_block(_extract_text(response.json()))
                except (GeminiError, json.JSONDecodeError) as exc:
                    errors.append(f"[{model}] key {index + 1}: {exc}")
                    continue
                if not isinstance(data, dict):
                    raise GeminiError("Gemini returned JSON that is not an object.")
                return data

            detail = (response.text or "")[:300]
            errors.append(f"[{model}] key {index + 1}: HTTP {response.status_code} {detail}")
            if response.status_code in (404, 429):
                model_blocked = True
            if not _should_failover(response.status_code, detail):
                break

        if timed_out:
            break
        if not model_blocked:
            break

    if poster is None:
        _mark_gemini_down()

    # Gemini exhausted (quota, retired model, timeout): use the only permitted
    # fallback model. Injected posters are tests and never reach the network.
    if fallback_ready:
        try:
            return call_fallback()
        except Exception as exc:  # noqa: BLE001 - report both failures
            errors.append(f"[opencode-go] {exc}")

    raise GeminiError(
        "Gemini request failed after "
        f"{round(time.time() - started, 1)}s: " + " | ".join(errors[-4:])
    )


def validate_keys(
    keys: list[str] | None = None,
    poster: Poster | None = None,
    getter: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Check each key against the models endpoint. Spends no generation tokens.

    The models endpoint is a GET. The generator is a POST, hence the separate
    callables: tests can inject either without hitting the network.
    """
    pool = [key for key in (keys or get_settings().gemini_api_keys) if key]
    results: list[dict[str, Any]] = []
    for index, key in enumerate(pool):
        try:
            if getter is not None:
                response = getter(BASE, params={"key": key}, timeout=20.0)
            elif poster is not None:
                response = poster(BASE, params={"key": key}, json=None, timeout=20.0)
            else:
                response = httpx.get(BASE, params={"key": key}, timeout=20.0)
            ok = response.status_code == 200
            count = len((response.json() or {}).get("models") or []) if ok else 0
            results.append({
                "index": index + 1,
                "ok": ok,
                "models": count,
                "detail": "" if ok else (response.text or "")[:200],
            })
        except Exception as exc:  # noqa: BLE001
            results.append({"index": index + 1, "ok": False, "models": 0, "detail": str(exc)})
    return results


def _cli() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--check" not in sys.argv:
        print("usage: python -m app.gemini_client --check")
        return
    settings = get_settings()
    print(f"model: {settings.gemini_model} | fallbacks: {settings.gemini_model_fallbacks}")
    keys = settings.gemini_api_keys
    print(f"keys configured: {len(keys)}")
    if not keys:
        print("No keys. Set GEMINI_API_KEY (comma-separated for multiple).")
        return
    for row in validate_keys(keys):
        status = "ok" if row["ok"] else "FAIL"
        print(f"  key {row['index']}: {status} models={row['models']} {row['detail']}")


if __name__ == "__main__":
    _cli()
