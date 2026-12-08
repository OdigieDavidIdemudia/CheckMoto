from __future__ import annotations

"""Deterministic engine-bay audio analysis (Layer 1, offline).

Decodes the clip to 16 kHz mono with PyAV (bundled FFmpeg, no system install),
then measures:

  * level: RMS, peak, crest factor
  * spectrum: centroid, flatness, spectral flux
  * knock signal: transient bursts in the 2–8 kHz band above the noise floor,
    plus low-frequency rumble (20–200 Hz). The heuristic is diagnostics only;
    Ofure v1 makes the knock decision and never detects misfire.

The output is a severity band (`none`, `minor`, `moderate`, `severe`) that feeds
the same 0/5/10/20 penalty mapping as Gemini. This is a v0 heuristic: it flags
"something is knocking repeatedly", not which component. Swap in a trained model
(YAMNet/CLAP or a fine-tuned classifier) behind `analyze_audio` later.
"""

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

from app.config import ROOT

Severity = Literal["none", "minor", "moderate", "severe"]
KnockClassification = Literal["knock", "no_knock_detected", "unsure"]

OFURE_DIR = ROOT / "app" / "assets" / "ofure_audio_v1"
OFURE_LR_PATH = OFURE_DIR / "ofure_audio_v1_lr.json"
OFURE_LR_MANIFEST_PATH = OFURE_DIR / "ofure_audio_v1_lr.json.manifest.json"

SAMPLE_RATE = 16_000
FRAME = 1024
HOP = 512
KNOCK_BAND_HZ = (2_000, 8_000)
RUMBLE_BAND_HZ = (20, 200)
# Below this RMS the clip is treated as silence (no usable engine sound).
QUIET_RMS_DB = -45.0


@dataclass(frozen=True)
class KnockResult:
    classification: KnockClassification
    score: float | None
    reason: str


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


def knock_band_ratio(samples: np.ndarray) -> float:
    """Share of power in the 2–8 kHz band. Matches the Ofure lab extractor exactly."""
    frames = _frames(samples)
    if frames.shape[0] == 0:
        return 0.0
    window = np.hanning(FRAME).astype(np.float32)
    power = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2
    freqs = np.fft.rfftfreq(FRAME, 1 / SAMPLE_RATE)
    mask = (freqs >= KNOCK_BAND_HZ[0]) & (freqs < KNOCK_BAND_HZ[1])
    return float(power[:, mask].sum() / (power.sum() + 1e-12))


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_ofure_lr():
    """Load the portable LR+YAMNet model after verifying its bytes.

    The lab's LightGBM joblib is stronger but needs a native LightGBM runtime; the
    checked-in LR JSON is the shippable variant and needs only numpy. A missing or
    mismatched file returns `unsure`, never a pass.
    """
    if not OFURE_LR_PATH.exists() or not OFURE_LR_MANIFEST_PATH.exists():
        return None, "Ofure v1 model is unavailable."
    try:
        manifest = json.loads(OFURE_LR_MANIFEST_PATH.read_text(encoding="utf-8"))
        expected_hash = str(manifest.get("stored_sha256") or "")
        expected_bytes = int(manifest.get("stored_bytes") or 0)
        if len(expected_hash) != 64 or expected_bytes != OFURE_LR_PATH.stat().st_size:
            return None, "Ofure v1 model integrity check failed."
        if _file_sha256(OFURE_LR_PATH) != expected_hash:
            return None, "Ofure v1 model integrity check failed."
        data = json.loads(OFURE_LR_PATH.read_text(encoding="utf-8"))
        mean = np.asarray(data["mean"], dtype=np.float64)
        scale = np.asarray(data["scale"], dtype=np.float64)
        coef = np.asarray(data["coef"], dtype=np.float64)
        if mean.shape != (1024,) or scale.shape != (1024,) or coef.shape != (1024,):
            return None, "Ofure v1 model is unreadable."
        return {
            "mean": mean,
            "scale": scale,
            "coef": coef,
            "intercept": float(data["intercept"]),
            "t_high": float(data["t_high"]),
            "t_low": float(data["t_low"]),
        }, ""
    except Exception:  # noqa: BLE001 - a classifier failure must never produce a pass
        return None, "Ofure v1 model is unavailable."


def classify_knock(path: Path) -> KnockResult:
    """Conservative Ofure v1 engine-knock classifier.

    `no_knock_detected` is deliberately not a pass. It only means this clip did not
    cross the model threshold; real phone-recording validation is still required.
    """
    try:
        samples = decode_audio(path)
    except Exception:
        return KnockResult("unsure", None, "Audio could not be read.")
    if len(samples) < SAMPLE_RATE // 2:
        return KnockResult("unsure", None, "Clip is shorter than 0.5 seconds.")
    analysis = analyze_samples(samples)
    if analysis.rms_db < QUIET_RMS_DB:
        return KnockResult("unsure", None, "Too quiet; no engine sound detected.")

    model, model_error = _load_ofure_lr()
    if model is None:
        return KnockResult("unsure", None, model_error)
    try:
        from app import yamnet

        if not yamnet.available():
            return KnockResult("unsure", None, "Audio embedding model is unavailable.")
        embedding = np.asarray(yamnet.embed_samples(samples).vector, dtype=np.float64)
        if embedding.shape != (1024,):
            return KnockResult("unsure", None, "Audio embedding is incomplete.")
        z = float(((embedding - model["mean"]) / model["scale"]) @ model["coef"] + model["intercept"])
        if z >= 0:
            score = 1.0 / (1.0 + math.exp(-z))
        else:
            exp_z = math.exp(z)
            score = exp_z / (1.0 + exp_z)
    except Exception:
        return KnockResult("unsure", None, "Audio analysis could not be completed.")

    if score >= model["t_high"]:
        return KnockResult("knock", score, "Knock-like sound detected.")
    if score < model["t_low"]:
        return KnockResult("no_knock_detected", score, "No knock heard in this clip.")
    return KnockResult("unsure", score, "The clip is not clear enough to classify.")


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
        notes.append("Most energy is low-frequency rumble; inspect for an engine or exhaust fault.")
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
