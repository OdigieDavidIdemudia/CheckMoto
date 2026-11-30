from __future__ import annotations

"""Deterministic engine-bay audio analysis (Layer 1, offline).

Decodes the clip to 16 kHz mono with PyAV (bundled FFmpeg, no system install),
then measures:

  * level: RMS, peak, crest factor
  * spectrum: centroid, flatness, spectral flux
  * knock signal: transient bursts in the 2–8 kHz band above the noise floor,
    plus low-frequency rumble (20–200 Hz) typical of a misfire or exhaust leak

The output is a severity band (`none`, `minor`, `moderate`, `severe`) that feeds
the same 0/5/10/20 penalty mapping as Gemini. This is a v0 heuristic: it flags
"something is knocking repeatedly", not which component. Swap in a trained model
(YAMNet/CLAP or a fine-tuned classifier) behind `analyze_audio` later.
"""

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

Severity = Literal["none", "minor", "moderate", "severe"]

SAMPLE_RATE = 16_000
FRAME = 1024
HOP = 512
KNOCK_BAND_HZ = (2_000, 8_000)
RUMBLE_BAND_HZ = (20, 200)
# Below this RMS the clip is treated as silence (no usable engine sound).
QUIET_RMS_DB = -45.0


@dataclass
class AudioAnalysis:
    severity: Severity
    knock_score: float
    knocks_per_second: float
    rms_db: float
    peak_db: float
    crest_factor: float
    spectral_flatness: float
    rumble_ratio: float
    duration_seconds: float
    notes: list[str] = field(default_factory=list)

    def as_metrics(self) -> dict[str, float | str | list[str]]:
        return {
            "severity": self.severity,
            "knock_score": round(self.knock_score, 2),
            "knocks_per_second": round(self.knocks_per_second, 2),
            "rms_db": round(self.rms_db, 1),
            "peak_db": round(self.peak_db, 1),
            "crest_factor": round(self.crest_factor, 2),
            "spectral_flatness": round(self.spectral_flatness, 4),
            "rumble_ratio": round(self.rumble_ratio, 4),
            "duration_seconds": round(self.duration_seconds, 2),
            "notes": self.notes,
        }


def decode_audio(path: Path) -> np.ndarray:
    """Decode any supported container to a mono float32 array at 16 kHz."""
    import av

    container = av.open(str(path))
    try:
        stream = next(s for s in container.streams if s.type == "audio")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        chunks: list[np.ndarray] = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    finally:
        container.close()

    if not chunks:
        raise ValueError("The audio file contains no decodable audio.")

    samples = np.concatenate(chunks).astype(np.float32) / 32768.0
    return samples


def to_wav_bytes(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Encode mono float32 samples as a 16-bit PCM WAV in memory.

    Gemini accepts wav/mp3/aiff/aac/ogg/flac but not the browser's WebM/Opus, so
    every clip is transcoded here before it is attached to a request.
    """
    import io
    import wave

    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)
    return buffer.getvalue()


def _db(value: float) -> float:
    return 20 * math.log10(max(value, 1e-9))


def _frames(samples: np.ndarray) -> np.ndarray:
    if len(samples) < FRAME:
        return np.zeros((0, FRAME), dtype=np.float32)
    count = 1 + (len(samples) - FRAME) // HOP
    index = np.arange(FRAME)[None, :] + HOP * np.arange(count)[:, None]
    return samples[index]


def _band_energy(magnitudes: np.ndarray, freqs: np.ndarray, low: float, high: float) -> np.ndarray:
    mask = (freqs >= low) & (freqs < high)
    if not mask.any():
        return np.zeros(magnitudes.shape[0], dtype=np.float32)
    return (magnitudes[:, mask] ** 2).sum(axis=1)


def analyze_audio(path: Path) -> AudioAnalysis:
    return analyze_samples(decode_audio(path))


def analyze_samples(samples: np.ndarray) -> AudioAnalysis:
    if len(samples) < SAMPLE_RATE // 2:
        raise ValueError("Audio clip is shorter than 0.5 seconds.")

    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples**2)))
    crest = peak / rms if rms > 0 else 0.0
    duration = len(samples) / SAMPLE_RATE

    # A phone in a quiet room, or a recording that never reached the engine bay,
    # carries no evidence. Treat it as "none" rather than a false minor fault.
    if _db(rms) < QUIET_RMS_DB:
        return AudioAnalysis(
            severity="none",
            knock_score=0.0,
            knocks_per_second=0.0,
            rms_db=_db(rms),
            peak_db=_db(peak),
            crest_factor=crest,
            spectral_flatness=0.0,
            rumble_ratio=0.0,
            duration_seconds=duration,
            notes=["Audio is too quiet to analyse; no engine sound detected."],
        )

    frames = _frames(samples)
    window = np.hanning(FRAME).astype(np.float32)
    spectrum = np.abs(np.fft.rfft(frames * window, axis=1))
    freqs = np.fft.rfftfreq(FRAME, 1 / SAMPLE_RATE)
    power = spectrum**2
    total = power.sum(axis=1) + 1e-12

    flatness = float(np.mean(np.exp(np.mean(np.log(power + 1e-12), axis=1)) / (np.mean(power, axis=1) + 1e-12)))

    knock_band = _band_energy(spectrum, freqs, *KNOCK_BAND_HZ)
    rumble = _band_energy(spectrum, freqs, *RUMBLE_BAND_HZ)
    rumble_ratio = float(np.sum(rumble) / (np.sum(total) + 1e-12))

    # Transient bursts: frames whose high-band energy jumps well above the median.
    baseline = float(np.median(knock_band))
    spread = float(np.median(np.abs(knock_band - baseline))) + 1e-12
    threshold = baseline + 6.0 * spread
    bursts = (knock_band > threshold).astype(np.int8)
    # Count burst onsets, not every frame a burst covers, so the rate is events/second.
    onsets = int(np.sum(np.diff(np.concatenate(([0], bursts))) == 1))
    knocks_per_second = onsets / duration if duration > 0 else 0.0
    knock_energy_ratio = float(np.sum(knock_band[bursts]) / (np.sum(knock_band) + 1e-12))

    # 0..100 knock score. A steady engine idles at 0; a rhythmic knock climbs fast.
    # Requires at least two onsets: isolated noise spikes should not score.
    score = 0.0
    if onsets >= 2:
        score += min(55.0, knocks_per_second * 18.0)
        score += min(25.0, knock_energy_ratio * 60.0)
        if crest > 6.0:
            score += min(10.0, (crest - 6.0) * 3.0)
        if flatness < 0.02 and rumble_ratio > 0.55:
            score += 5.0
    score = max(0.0, min(100.0, score))

    if score >= 70:
        severity: Severity = "severe"
    elif score >= 45:
        severity = "moderate"
    elif score >= 20:
        severity = "minor"
    else:
        severity = "none"

    notes: list[str] = []
    if knocks_per_second >= 3:
        notes.append(f"Rhythmic high-frequency bursts at {knocks_per_second:.1f}/s.")
    if rumble_ratio > 0.6:
        notes.append("Most energy is low-frequency rumble; check for misfire or exhaust leak.")
    if crest > 8:
        notes.append("Very peaky waveform; possible metallic transient.")

    return AudioAnalysis(
        severity=severity,
        knock_score=score,
        knocks_per_second=knocks_per_second,
        rms_db=_db(rms),
        peak_db=_db(peak),
        crest_factor=crest,
        spectral_flatness=flatness,
        rumble_ratio=rumble_ratio,
        duration_seconds=duration,
        notes=notes,
    )
