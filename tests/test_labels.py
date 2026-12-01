"""Keeps buyer-facing item names identical in the backend and the web app.

A key that leaks to a buyer screen (for example "dashboard_lights") is a bug.
Both maps must cover every checklist key in app/seed_data.py.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.seed_data import ITEM_KEYS
from app.service import ITEM_LABELS

ROOT = Path(__file__).resolve().parents[1]
LABELS_TS = ROOT / "web" / "lib" / "labels.ts"


def _parse_ts_labels() -> dict[str, str]:
    source = LABELS_TS.read_text(encoding="utf-8")
    block = source.split("const ITEM_LABELS", 1)[1].split("};", 1)[0]
    return dict(re.findall(r'(\w+):\s*"([^"]*)"', block))


def test_python_labels_cover_every_item() -> None:
    assert set(ITEM_LABELS) == set(ITEM_KEYS), set(ITEM_KEYS) ^ set(ITEM_LABELS)


def test_labels_have_no_underscores() -> None:
    for key, label in ITEM_LABELS.items():
        assert "_" not in label, (key, label)
        assert label.strip() == label and label, (key, label)


def test_web_labels_match_backend() -> None:
    assert _parse_ts_labels() == ITEM_LABELS


if __name__ == "__main__":
    test_python_labels_cover_every_item()
    test_labels_have_no_underscores()
    test_web_labels_match_backend()
    print("label tests passed")
