from __future__ import annotations

import sys
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.audio_analysis import analyze_audio, classify_knock

RATE = 16_000
TMP = Path(__file__).resolve().parent / ".tmp_audio"


def write_wav(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(samples, -1, 1)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((pcm * 32767).astype("<i2").tobytes())
    return path


def synth_clean(seconds: float = 3.0) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    rng = np.random.default_rng(7)
    engine = 0.28 * np.sin(2 * np.pi * 60 * t) + 0.08 * np.sin(2 * np.pi * 120 * t)
    return engine + rng.normal(0, 0.01, len(t))


def synth_knock(seconds: float = 3.0, rate_hz: float = 8.0) -> np.ndarray:
    clean = synth_clean(seconds)
    knock = np.zeros_like(clean)
    burst_len = int(RATE * 0.02)
    t_burst = np.arange(burst_len) / RATE
    burst = 0.55 * np.sin(2 * np.pi * 3000 * t_burst) * np.hanning(burst_len)
    step = int(RATE / rate_hz)
    for start in range(0, len(knock) - burst_len, step):
        knock[start:start + burst_len] += burst
    return clean + knock


def main() -> None:
    clean_path = write_wav(TMP / "clean.wav", synth_clean())
    knock_path = write_wav(TMP / "knock.wav", synth_knock())
    quiet_path = write_wav(TMP / "quiet.wav", np.random.default_rng(9).normal(0, 0.00005, RATE * 2))

    short_path = write_wav(TMP / "short.wav", synth_clean(0.25))
    clean = analyze_audio(clean_path)
    knock = analyze_audio(knock_path)
    quiet = analyze_audio(quiet_path)

    print(f"clean: severity={clean.severity} score={clean.knock_score:.1f} knocks/s={clean.knocks_per_second:.2f}")
    print(f"knock: severity={knock.severity} score={knock.knock_score:.1f} knocks/s={knock.knocks_per_second:.2f}")
    print(f"knock notes: {knock.notes}")
    print(f"metrics: {knock.as_metrics()}")

    order = {"none": 0, "minor": 1, "moderate": 2, "severe": 3}
    assert quiet.severity == "none", quiet.severity
    assert "too quiet" in quiet.notes[0]
    assert clean.severity in {"none", "minor"}, clean.severity
    assert order[knock.severity] >= 2, knock.severity
    assert order[knock.severity] > order[clean.severity]
    assert 6.0 <= knock.knocks_per_second <= 10.0, knock.knocks_per_second

    clean_knock = classify_knock(clean_path)
    knock_knock = classify_knock(knock_path)
    quiet_knock = classify_knock(quiet_path)
    short_knock = classify_knock(short_path)

    print(f"Ofure clean={clean_knock.classification} knock={knock_knock.classification} score={knock_knock.score}")
    # The synthetic clips are not field recordings; the real model is allowed to
    # return no_knock or unsure. It must never claim a pass for an unclear clip.
    assert clean_knock.classification in {"no_knock_detected", "unsure"}, clean_knock
    assert knock_knock.classification in {"knock", "no_knock_detected", "unsure"}, knock_knock
    assert quiet_knock.classification == "unsure", quiet_knock
    assert short_knock.classification == "unsure", short_knock

    fake_model = {
        "mean": np.zeros(1024),
        "scale": np.ones(1024),
        "coef": np.ones(1024),
        "intercept": 0.0,
        "t_high": 0.5,
        "t_low": 0.1,
    }
    with (
        patch("app.audio_analysis._load_ofure_lr", return_value=(fake_model, "")),
        patch(
            "app.yamnet.embed_samples",
            return_value=SimpleNamespace(vector=[1.0] * 1024),
        ),
    ):
        assert classify_knock(knock_path).classification == "knock"
    with (
        patch("app.audio_analysis._load_ofure_lr", return_value=(fake_model, "")),
        patch(
            "app.yamnet.embed_samples",
            return_value=SimpleNamespace(vector=[-1.0] * 1024),
        ),
    ):
        assert classify_knock(clean_path).classification == "no_knock_detected"

    bad_manifest = TMP / "bad.manifest.json"
    bad_manifest.write_text('{"stored_sha256":"0"}', encoding="utf-8")
    with patch("app.audio_analysis.OFURE_LR_MANIFEST_PATH", bad_manifest):
        assert classify_knock(knock_path).classification == "unsure"

    for path in (clean_path, knock_path, quiet_path, short_path, bad_manifest):
        path.unlink(missing_ok=True)
    try:
        TMP.rmdir()
    except OSError:
        pass
    print("Audio analysis test passed.")


if __name__ == "__main__":
    main()
