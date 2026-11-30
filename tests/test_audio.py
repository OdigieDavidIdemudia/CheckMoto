from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.audio_analysis import analyze_audio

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

    for path in (clean_path, knock_path, quiet_path):
        path.unlink(missing_ok=True)
    try:
        TMP.rmdir()
    except OSError:
        pass
    print("Audio analysis test passed.")


if __name__ == "__main__":
    main()
