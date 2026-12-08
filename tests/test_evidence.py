from __future__ import annotations

import sys
import wave
from pathlib import Path

from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.audio_analysis import KnockResult
from app.evidence import analyze_audio_bundle, analyze_photo_bundle, BUNDLES, _band

TMP = Path(__file__).resolve().parent / ".tmp_evidence"
RATE = 16_000


def write_wav(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def synth(seed: int, knock: bool) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(RATE * 3)) / RATE
    samples = 0.28 * np.sin(2 * np.pi * 60 * t) + 0.08 * np.sin(2 * np.pi * 120 * t) + rng.normal(0, 0.01, len(t))
    if knock:
        burst_len = int(RATE * 0.02)
        tb = np.arange(burst_len) / RATE
        burst = 0.55 * np.sin(2 * np.pi * 3000 * tb) * np.hanning(burst_len)
        for start in range(0, len(samples) - burst_len, int(RATE / 8)):
            samples[start : start + burst_len] += burst
    return samples


async def main() -> None:
    assert set(BUNDLES) == {"cold_start", "engine_bay", "cluster", "interior", "wheels"}
    assert BUNDLES["cold_start"]["items"] == ["engine_knock", "timing_chain", "engine_mounts"]

    # A low knock score is "not enough evidence", never a pass.
    assert _band(0) == "unsure"
    assert _band(39.9) == "unsure"
    assert _band(40) == "minor_wear"
    assert _band(70) == "fail"

    def fake_knock(path: Path) -> KnockResult:
        if path.name == "knock.wav":
            return KnockResult("knock", 0.9, "Knock-like sound detected.")
        return KnockResult("unsure", None, "The clip is not clear enough to classify.")

    with patch("app.evidence.classify_knock", side_effect=fake_knock):
        clean = analyze_audio_bundle(write_wav(TMP / "clean.wav", synth(1, False)))
        knock = analyze_audio_bundle(write_wav(TMP / "knock.wav", synth(2, True)))
    clean_by_key = {row.item_key: row for row in clean}
    knock_by_key = {row.item_key: row for row in knock}

    print("clean:", {k: v.status for k, v in clean_by_key.items()})
    print("knock:", {k: v.status for k, v in knock_by_key.items()})
    assert clean_by_key["engine_knock"].status == "unsure"
    assert knock_by_key["engine_knock"].status == "fail"
    assert knock_by_key["engine_knock"].confidence > clean_by_key["engine_knock"].confidence

    photo = await analyze_photo_bundle("cluster", [])
    assert [row.item_key for row in photo] == ["dashboard_lights"]
    assert photo[0].source == "image"

    for path in TMP.glob("*"):
        path.unlink()
    TMP.rmdir()
    print("Evidence tests passed.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
