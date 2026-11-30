from __future__ import annotations

"""CLIP image embeddings (ViT-B/32 vision encoder), via ONNX Runtime.

Optional Phase B backend for image reference matching. The model is Xenova's
quantized ONNX export of OpenAI CLIP ViT-B/32 (MIT), which takes a 224x224 RGB
tensor and returns image features. We L2-normalise so cosine similarity is a dot
product.

Fetch the model first:

    python -m app.clip --fetch

Then enable it for image reference matching:

    CHECKMOTO_IMAGE_EMBED_MODEL=clip

This is a retrieval embedding, not a fault classifier. It answers "does this look
like the good/bad examples" — not "is this part faulty". Keep it advisory, per the
reference-matching design.
"""

import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from app.config import ROOT

MODEL_DIR = ROOT / "models"
MODEL_PATH = MODEL_DIR / "clip_vision_quantized.onnx"
MODEL_URL = (
    "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/onnx/vision_model_quantized.onnx"
)
MODEL_NAME = "clip-vit-b32"
IMAGE_SIZE = 224
EMBED_DIM = 512

MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)

_session = None


@dataclass
class ImageEmbedding:
    vector: list[float]


def available() -> bool:
    return MODEL_PATH.exists()


def fetch(force: bool = False) -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists() and not force:
        return MODEL_PATH
    print(f"Downloading {MODEL_URL} ...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    return MODEL_PATH


def _load():
    global _session
    if _session is None:
        if not available():
            raise RuntimeError("CLIP model missing. Run: python -m app.clip --fetch")
        import onnxruntime as ort

        _session = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
    return _session


def preprocess(path: Path) -> np.ndarray:
    """Resize the short side to 224, centre-crop, and normalise to a float32 CHW tensor."""
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        width, height = image.size
        scale = IMAGE_SIZE / min(width, height)
        resized = image.resize((max(IMAGE_SIZE, round(width * scale)), max(IMAGE_SIZE, round(height * scale))), Image.BICUBIC)
        left = (resized.width - IMAGE_SIZE) // 2
        top = (resized.height - IMAGE_SIZE) // 2
        cropped = resized.crop((left, top, left + IMAGE_SIZE, top + IMAGE_SIZE))

    array = np.asarray(cropped, dtype=np.float32) / 255.0
    array = (array - MEAN) / STD
    tensor = np.transpose(array, (2, 0, 1))[None, ...]
    return np.ascontiguousarray(tensor, dtype=np.float32)


def _normalise(vector: np.ndarray) -> list[float]:
    norm = float(np.linalg.norm(vector))
    return [0.0] * len(vector) if norm == 0 else (vector / norm).astype(float).tolist()


def embed(path: Path) -> ImageEmbedding:
    session = _load()
    tensor = preprocess(path)
    inputs = {item.name: tensor for item in session.get_inputs()}
    outputs = session.run(None, inputs)
    features = np.asarray(outputs[0], dtype=np.float32)

    # Transformers.js exports the vision encoder with a pooled/projected output
    # ([1, 512]) or the token sequence ([1, 50, 768]). Handle both.
    if features.ndim == 3:
        pooled = features[0, 0]
    elif features.ndim == 2:
        pooled = features[0]
    else:
        pooled = features.reshape(-1)
    return ImageEmbedding(vector=_normalise(pooled))


def _cli() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--fetch" in sys.argv:
        path = fetch(force="--force" in sys.argv)
        print(f"ready: {path} ({path.stat().st_size / 1e6:.1f} MB)")
        return
    if "--check" in sys.argv:
        print(f"available: {available()}")
        if available():
            session = _load()
            print(f"inputs: {[(i.name, i.shape) for i in session.get_inputs()]}")
            print(f"outputs: {[(o.name, o.shape) for o in session.get_outputs()]}")
        return
    print("usage: python -m app.clip --fetch | --check")


if __name__ == "__main__":
    _cli()
