from __future__ import annotations

import json
import re
from typing import Any


def parse_json_block(text: str) -> Any:
    """Parse a JSON object from a model response, tolerating code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.I | re.M)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            candidate = cleaned[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                # Literal newlines inside strings: escape them. A lambda avoids
                # re.sub interpreting "\n" in the replacement as a newline again.
                repaired = re.sub(r"(?<!\\)\n", lambda _: "\\n", candidate)
                return json.loads(repaired)
        raise
