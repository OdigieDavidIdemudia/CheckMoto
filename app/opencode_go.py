from __future__ import annotations

"""OpenCode Go fallback for when Gemini is exhausted.

Only one model is allowed: deepseek-v4.1-flash. The Go plan bills through a
dedicated path (`/inference/go/openai/v1`); the general `/inference/openai/v1`
path is pay-as-you-go and returns 402 even with a Go key.

The API key may be pasted from the console with its `opencode-` label prefix.
That prefix is stripped because the bearer token starts at `oc_sk_`.
"""

import json
import uuid
from typing import Any

import httpx

from app.config import get_settings
from app.json_utils import parse_json_block

BASE = "https://opencode.ai/inference/go/openai/v1"
MODEL = "deepseek-v4.1-flash"  # console name: DeepSeek V4.1 Flash 1017
SESSION_ID = f"checkmoto-{uuid.uuid4().hex}"


class FallbackError(RuntimeError):
    pass


def configured() -> bool:
    return bool(get_settings().opencode_go_api_key)


def _key() -> str:
    raw = (get_settings().opencode_go_api_key or "").strip()
    if raw.startswith("opencode-"):
        raw = raw.removeprefix("opencode-")
    if not raw:
        raise FallbackError("No OpenCode Go API key configured.")
    return raw


def _content(parts: list[dict[str, Any]] | None) -> tuple[list[dict[str, Any]], bool]:
    """Convert Gemini-style parts into OpenAI chat content.

    Returns (content, audio_skipped). DeepSeek V4.1 Flash accepts text and
    images, not audio, so audio parts are dropped and the caller is told.
    """
    content: list[dict[str, Any]] = []
    audio_skipped = False
    for part in parts or []:
        if "text" in part:
            content.append({"type": "text", "text": str(part["text"])})
            continue
        inline = part.get("inlineData") or part.get("inline_data")
        if not inline:
            continue
        mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
        data = inline.get("data")
        if mime.startswith("audio/"):
            audio_skipped = True
            continue
        if data and mime:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{data}"},
                }
            )
    return content, audio_skipped


def generate_json(
    prompt: str,
    *,
    system: str = "",
    parts: list[dict[str, Any]] | None = None,
    schema: dict[str, Any] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 900,
    timeout: float = 60.0,
) -> dict[str, Any]:
    key = _key()
    content, audio_skipped = _content(parts)
    if audio_skipped:
        content.insert(
            0,
            {
                "type": "text",
                "text": (
                    "Audio could not be analysed by this fallback model. Set audio_severity "
                    "to 'none', assess only what is visible, and mention the missing audio in notes."
                ),
            },
        )
    if prompt:
        content.insert(0, {"type": "text", "text": prompt})
    if schema is not None:
        content.insert(
            0,
            {
                "type": "text",
                "text": (
                    "Return one JSON object that conforms to this JSON Schema, with no markdown. "
                    "Keep free-text fields under 40 words. Schema: "
                    + json.dumps(schema, separators=(",", ":"))
                ),
            },
        )
    if not content:
        content = [{"type": "text", "text": "Return a JSON object."}]

    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": content})

    # This model reasons before answering; reasoning tokens count against the
    # cap. Leave headroom so a short answer is not cut off mid-JSON.
    budget = max(int(max_tokens), 4000)
    last_error = ""
    for attempt in range(2):
        payload: dict[str, Any] = {
            "model": MODEL,
            "messages": messages,
            "temperature": float(temperature),
            "max_tokens": budget,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}

        try:
            response = httpx.post(
                f"{BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {key}",
                    "x-opencode-session": SESSION_ID,
                },
                json=payload,
                timeout=timeout,
            )
        except Exception as exc:  # noqa: BLE001 - network failure is reported upstream
            raise FallbackError(f"OpenCode Go unreachable: {exc.__class__.__name__}") from exc

        if response.status_code != 200:
            raise FallbackError(f"OpenCode Go HTTP {response.status_code}: {(response.text or '')[:200]}")

        try:
            body = response.json()
            choice = (body.get("choices") or [{}])[0]
            text = ((choice.get("message") or {}).get("content")) or ""
            finish = choice.get("finish_reason")
            if not text.strip():
                last_error = f"empty content (finish_reason={finish})"
                if finish == "length" and attempt == 0:
                    budget = min(8000, budget * 2)
                    continue
                raise FallbackError(f"OpenCode Go returned {last_error}.")
            data = parse_json_block(text)
        except FallbackError:
            raise
        except Exception as exc:  # noqa: BLE001 - likely truncated JSON
            last_error = str(exc)
            if attempt == 0:
                budget = min(8000, budget * 2)
                continue
            raise FallbackError(
                f"OpenCode Go returned unusable JSON after retry: {last_error}"
            ) from exc

        if not isinstance(data, dict):
            raise FallbackError("OpenCode Go returned JSON that is not an object.")
        if audio_skipped:
            data["audio_audible"] = False
        return data

    raise FallbackError(f"OpenCode Go failed: {last_error}")


def check() -> dict[str, Any]:
    """Cheap auth/model check: one tiny generation. Spends a few tokens.

    The Go model reasons before answering, so leave room for reasoning tokens;
    too small a cap yields empty content.
    """
    return generate_json('Reply with JSON {"ok": true}.', max_tokens=200)


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    if "--check" not in sys.argv:
        print("usage: python -m app.opencode_go --check")
    elif not configured():
        print("No key. Set OPENCODE_GO_API_KEY.")
    else:
        try:
            print("ok:", check())
        except FallbackError as exc:
            print("FAIL:", exc)
