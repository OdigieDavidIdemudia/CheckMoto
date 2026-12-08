from __future__ import annotations

"""YAMNet audio embeddings (AudioSet), via ONNX Runtime.

Optional Phase B backend for reference matching. The model is a 16 MB ONNX export
of Google's YAMNet (Apache-2.0) whose mel frontend is baked in: it takes a raw
16 kHz mono waveform and returns per-frame class scores (521) plus 1024-d
embeddings. We mean-pool the embeddings over frames and L2-normalise.

Fetch the model first:

    python -m app.yamnet --fetch

Then enable it for reference matching:

    CHECKMOTO_EMBED_MODEL=yamnet
"""

import csv
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.audio_analysis import decode_audio
from app.config import ROOT

MODEL_DIR = ROOT / "models"
MODEL_PATH = MODEL_DIR / "yamnet.onnx"
CLASS_MAP_PATH = MODEL_DIR / "yamnet_class_map.csv"
MODEL_URL = "https://huggingface.co/audiomagic/yamnet-onnx/resolve/main/yamnet.onnx"
CLASS_MAP_URL = "https://huggingface.co/audiomagic/yamnet-onnx/resolve/main/yamnet_class_map.csv"
MODEL_NAME = "yamnet-onnx"
EMBED_DIM = 1024

_session = None
_labels: list[str] | None = None


@dataclass
class AudioEmbedding:
    vector: list[float]
    labels: list[dict] = field(default_factory=list)


def available() -> bool:
    return MODEL_PATH.exists() and CLASS_MAP_PATH.exists()


def fetch(force: bool = False) -> tuple[Path, Path]:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for url, path in ((MODEL_URL, MODEL_PATH), (CLASS_MAP_URL, CLASS_MAP_PATH)):
        if path.exists() and not force:
            continue
        print(f"Downloading {url} ...")
        urllib.request.urlretrieve(url, path)
    return MODEL_PATH, CLASS_MAP_PATH


def _load() -> tuple[object, list[str]]:
    global _session, _labels
    if _session is None:
        if not available():
            raise RuntimeError("YAMNet model missing. Run: python -m app.yamnet --fetch")
        import onnxruntime as ort

        _session = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
    if _labels is None:
        with CLASS_MAP_PATH.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        _labels = [row.get("display_name") or row.get("name") or "" for row in rows]
    return _session, _labels


def _normalise(vector: np.ndarray) -> list[float]:
    norm = float(np.linalg.norm(vector))
    return [0.0] * len(vector) if norm == 0 else (vector / norm).astype(float).tolist()


def embed_samples(samples: np.ndarray, top_k: int = 5) -> AudioEmbedding:
    """Embed already-decoded 16 kHz mono audio to avoid a second decode in Ofure v1."""
    session, labels = _load()
    if samples.size == 0:
        raise ValueError("Audio clip is empty.")
    inputs = {item.name: samples.astype(np.float32) for item in session.get_inputs()}
    outputs = session.run(None, inputs)
    # Contract: [scores (frames, 521), embeddings (frames, 1024), log-mel].
    scores = np.asarray(outputs[0], dtype=np.float32)
    embeddings = np.asarray(outputs[1], dtype=np.float32)

    pooled = embeddings.mean(axis=0)
    mean_scores = scores.mean(axis=0)
    order = np.argsort(mean_scores)[::-1][:top_k]
    top = [
        {"label": labels[index] if index < len(labels) else str(index), "score": round(float(mean_scores[index]), 3)}
        for index in order
    ]
    return AudioEmbedding(vector=_normalise(pooled), labels=top)


def embed(path: Path, top_k: int = 5) -> AudioEmbedding:
    return embed_samples(decode_audio(path), top_k=top_k)


def _cli() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--fetch" in sys.argv:
        model, class_map = fetch(force="--force" in sys.argv)
        print(f"ready: {model} ({model.stat().st_size / 1e6:.1f} MB)")
        print(f"labels: {class_map}")
        return
    if "--check" in sys.argv:
        print(f"available: {available()}")
        if available():
            session, labels = _load()
            print(f"input: {[i.name + ' ' + str(i.shape) for i in session.get_inputs()]}")
            print(f"outputs: {[o.name + ' ' + str(o.shape) for o in session.get_outputs()]}")
            print(f"labels: {len(labels)}")
        return
    print("usage: python -m app.yamnet --fetch | --check")


if __name__ == "__main__":
    _cli()
