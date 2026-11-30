from __future__ import annotations

"""Reference fingerprints: store correct/faulty examples as vectors, not media.

Phase A implementation. Two deterministic 64-dimension extractors:

  * audio  — 32 log-spaced spectral bands, mean and standard deviation of log energy
  * image  — hue/saturation/value histograms, 5x5 brightness grid, edge and colour stats

Vectors are L2-normalised, so cosine similarity is a dot product. Matching is exact
(brute force) which is fast at this scale: 100k x 64 floats is a few milliseconds in
numpy. pgvector/HNSW can replace the scan later without changing the interface.

The output is `Evidence`, the same shape Gemini produces. The grading engine never
imports this module.
"""

import argparse
import asyncio
import hashlib
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audio_analysis import SAMPLE_RATE, analyze_samples, decode_audio
from app.config import get_settings
from app.models import ReferenceAsset

EMBED_DIM = 64
# Block layouts: hue/bursts carry more evidence than averages, so they weigh more.
# (start, end, weight)
AUDIO_BLOCKS = ((0, 32, 1.0), (32, 48, 3.5), (48, 56, 1.0), (56, 64, 1.5))
IMAGE_BLOCKS = ((0, 16, 3.0), (16, 32, 1.0), (32, 57, 0.5), (57, 64, 0.5))
EMBED_MODEL = "checkmoto-v0"
PREPROCESS_VERSION = 1
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Similarity is cosine on unit vectors. These gates are deliberately conservative:
# below MIN_SIMILARITY the matcher reports nothing rather than guessing.
MIN_SIMILARITY = 0.55
MARGIN_BANDS = ((0.02, "none"), (0.08, "minor"), (0.15, "moderate"), (math.inf, "severe"))

Severity = Literal["none", "minor", "moderate", "severe"]


@dataclass
class Evidence:
    item_key: str
    kind: str
    severity: Severity
    confidence: float
    margin: float
    best_good: float | None
    best_bad: float | None
    matched: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "item_key": self.item_key,
            "kind": self.kind,
            "severity": self.severity,
            "confidence": round(self.confidence, 3),
            "margin": round(self.margin, 3),
            "best_good": None if self.best_good is None else round(self.best_good, 3),
            "best_bad": None if self.best_bad is None else round(self.best_bad, 3),
            "matched": self.matched,
        }


def _normalise(vector: np.ndarray) -> list[float]:
    norm = float(np.linalg.norm(vector))
    if norm == 0:
        return [0.0] * len(vector)
    return (vector / norm).astype(float).tolist()


def extract_audio_embedding(path: Path) -> list[float]:
    samples = decode_audio(path)
    frame = 1024
    hop = 512
    if len(samples) < frame:
        raise ValueError("Audio clip is too short to fingerprint.")
    count = 1 + (len(samples) - frame) // hop
    index = np.arange(frame)[None, :] + hop * np.arange(count)[:, None]
    window = np.hanning(frame).astype(np.float32)
    spectrum = np.abs(np.fft.rfft(samples[index] * window, axis=1)) ** 2
    freqs = np.fft.rfftfreq(frame, 1 / SAMPLE_RATE)

    edges = np.geomspace(50, 7500, 33)
    bands = np.zeros((spectrum.shape[0], 32), dtype=np.float32)
    for i in range(32):
        mask = (freqs >= edges[i]) & (freqs < edges[i + 1])
        if mask.any():
            bands[:, i] = spectrum[:, mask].sum(axis=1)

    log_bands = np.log10(bands + 1e-10)
    means = log_bands.mean(axis=0)
    means -= means.mean()  # spectral shape, not absolute loudness

    # Burst fraction per band: builds a transient signature the mean would hide.
    median = np.median(bands, axis=0)
    mad = np.median(np.abs(bands - median), axis=0) + 1e-12
    burst = np.mean(bands > (median + 4.0 * mad), axis=0).astype(np.float32)
    burst16 = burst.reshape(16, 2).mean(axis=1)

    std8 = log_bands.std(axis=0).reshape(8, 4).mean(axis=1)
    std8 -= std8.mean()

    analysis = analyze_samples(samples)
    globals8 = np.array(
        [
            min(1.0, analysis.knocks_per_second / 10.0),
            min(1.0, analysis.crest_factor / 10.0),
            min(1.0, analysis.rumble_ratio),
            min(1.0, analysis.spectral_flatness * 10.0),
            min(1.0, analysis.knock_score / 100.0),
            min(1.0, analysis.duration_seconds / 15.0),
            max(0.0, min(1.0, (analysis.rms_db + 60.0) / 60.0)),
            max(0.0, min(1.0, (analysis.peak_db + 60.0) / 60.0)),
        ],
        dtype=np.float32,
    )

    vector = np.concatenate([means, burst16, std8, globals8])
    if len(vector) != EMBED_DIM:
        raise AssertionError(f"audio embedding is {len(vector)} dims, expected {EMBED_DIM}")
    return _normalise(vector)


def _block_cosine(a: np.ndarray, b: np.ndarray, blocks=AUDIO_BLOCKS) -> float:
    """Weighted similarity over feature blocks.

    Bursts are weighted higher than the average spectrum: an engine that knocks
    intermittently shares almost all of its average spectrum with a healthy one.
    """
    total_weight = 0.0
    score = 0.0
    for start, end, weight in blocks:
        va, vb = a[start:end], b[start:end]
        na, nb = float(np.linalg.norm(va)), float(np.linalg.norm(vb))
        # A block that is empty in either clip carries no evidence either way.
        block = float(np.dot(va, vb) / (na * nb)) if na > 1e-9 and nb > 1e-9 else 0.0
        score += weight * block
        total_weight += weight
    return score / total_weight if total_weight else 0.0


def extract_image_embedding(path: Path) -> list[float]:
    from PIL import Image, ImageOps

    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image = image.resize((160, 160), Image.LANCZOS)
        hsv = np.asarray(image.convert("HSV"), dtype=np.float32)
        gray = np.asarray(image.convert("L"), dtype=np.float32)

    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    hue_hist, _ = np.histogram(hue.ravel(), bins=16, range=(0, 256), weights=sat.ravel() / 255.0)
    sat_hist, _ = np.histogram(sat.ravel(), bins=8, range=(0, 256))
    val_hist, _ = np.histogram(val.ravel(), bins=8, range=(0, 256))
    hist = np.concatenate([hue_hist, sat_hist, val_hist]).astype(np.float32)
    hist = hist / (hist.sum() + 1e-9)

    grid = gray.reshape(5, 32, 5, 32).mean(axis=(1, 3)).reshape(-1) / 255.0
    gy, gx = np.gradient(gray / 255.0)
    magnitude = np.hypot(gx, gy)
    edges = np.array(
        [magnitude.mean(), magnitude.std(), float(np.percentile(magnitude, 90)), float((magnitude > 0.08).mean())]
    ) * 10.0
    colourfulness = float(np.std(hue) / 128.0 + np.mean(sat) / 510.0)
    brightness = np.array([gray.mean() / 255.0, gray.std() / 255.0])
    vector = np.concatenate([hist, grid, edges, [colourfulness], brightness]).astype(np.float32)
    if len(vector) != EMBED_DIM:
        raise AssertionError(f"image embedding is {len(vector)} dims, expected {EMBED_DIM}")
    return _normalise(vector)


YAMNET_NAME = "yamnet"
CLIP_NAME = "clip"


def audio_model_name(explicit: str | None = None) -> str:
    """Audio embedding backend: checkmoto-v0 (64-d) or yamnet (1024-d)."""
    name = (explicit or os.getenv("CHECKMOTO_EMBED_MODEL") or EMBED_MODEL).strip().lower()
    return YAMNET_NAME if name in {YAMNET_NAME, "yamnet-onnx"} else EMBED_MODEL


def image_model_name(explicit: str | None = None) -> str:
    """Image embedding backend: checkmoto-v0 (64-d) or clip (512-d)."""
    name = (explicit or os.getenv("CHECKMOTO_IMAGE_EMBED_MODEL") or EMBED_MODEL).strip().lower()
    return CLIP_NAME if name in {CLIP_NAME, "clip-vit-b32"} else EMBED_MODEL


def embed_path(path: Path, kind: str, model: str | None = None) -> list[float]:
    if kind == "audio":
        if audio_model_name(model) == YAMNET_NAME:
            from app.yamnet import embed as yamnet_embed

            return yamnet_embed(path).vector
        return extract_audio_embedding(path)
    if kind == "image":
        if image_model_name(model) == CLIP_NAME:
            from app.clip import embed as clip_embed

            return clip_embed(path).vector
        return extract_image_embedding(path)
    raise ValueError(f"Unknown kind: {kind}")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cosine(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return float(np.dot(va, vb) / denom) if denom else 0.0


async def ingest_file(
    session: AsyncSession,
    path: Path,
    *,
    kind: str,
    label: str,
    item_key: str,
    source: str,
    licence: str | None = None,
    vehicle_id: str | None = None,
    fault_tag: str | None = None,
    quality: float = 1.0,
) -> tuple[ReferenceAsset, bool]:
    """Store one reference. Returns (asset, created). Duplicate content is skipped."""
    if label not in ("good", "bad"):
        raise ValueError("label must be 'good' or 'bad'")
    sha = file_sha256(path)
    existing = await session.scalar(select(ReferenceAsset).where(ReferenceAsset.sha256 == sha))
    if existing:
        return existing, False

    model_name = audio_model_name() if kind == "audio" else image_model_name()
    embedding = embed_path(path, kind, model_name)
    media_dir = get_settings().upload_dir / "references" / kind
    media_dir.mkdir(parents=True, exist_ok=True)
    media_path = media_dir / f"{sha}{path.suffix.lower()}"
    if not media_path.exists():
        media_path.write_bytes(path.read_bytes())

    asset = ReferenceAsset(
        item_key=item_key,
        vehicle_id=vehicle_id,
        kind=kind,
        label=label,
        fault_tag=fault_tag,
        source=source,
        licence=licence,
        sha256=sha,
        media_url=str(media_path.relative_to(get_settings().upload_dir)),
        embedding=embedding,
        features={},
        embed_model=model_name,
        preprocess_version=PREPROCESS_VERSION,
        quality=quality,
    )
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return asset, True


async def ingest_folder(
    session: AsyncSession,
    folder: Path,
    **kwargs,
) -> tuple[int, int]:
    kind = kwargs["kind"]
    allowed = AUDIO_EXTENSIONS if kind == "audio" else IMAGE_EXTENSIONS
    created = skipped = 0
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in allowed:
            continue
        _, was_created = await ingest_file(session, path, **kwargs)
        created += int(was_created)
        skipped += int(not was_created)
    return created, skipped


async def match_raw(
    session: AsyncSession,
    item_key: str,
    kind: str,
    embedding: list[float],
    top_k: int = 5,
) -> dict | None:
    """Nearest references and the good/bad margin, with no banding applied.

    Calibration needs the raw margin; grading uses `match_references`.
    """
    model_name = audio_model_name() if kind == "audio" else image_model_name()
    rows = list(
        (
            await session.scalars(
                select(ReferenceAsset).where(
                    ReferenceAsset.item_key == item_key,
                    ReferenceAsset.kind == kind,
                    ReferenceAsset.embed_model == model_name,
                    ReferenceAsset.preprocess_version == PREPROCESS_VERSION,
                )
            )
        ).all()
    )
    if not rows:
        return None

    # Block weighting is specific to the 64-d handcrafted vector. YAMNet's 1024-d
    # embedding is compared with plain cosine.
    def score(row: ReferenceAsset) -> float:
        if (kind == "audio" and model_name == YAMNET_NAME) or (kind == "image" and model_name == CLIP_NAME):
            return cosine(embedding, row.embedding)
        blocks = AUDIO_BLOCKS if kind == "audio" else IMAGE_BLOCKS
        return _block_cosine(
            np.asarray(embedding, dtype=np.float32),
            np.asarray(row.embedding, dtype=np.float32),
            blocks,
        )

    scored = sorted(((score(row), row) for row in rows), key=lambda pair: pair[0], reverse=True)
    good = [sim for sim, row in scored if row.label == "good"]
    bad = [sim for sim, row in scored if row.label == "bad"]
    best_good = max(good) if good else None
    best_bad = max(bad) if bad else None

    matched = [
        {
            "similarity": round(sim, 3),
            "label": row.label,
            "source": row.source,
            "fault_tag": row.fault_tag,
        }
        for sim, row in scored[:top_k]
    ]
    if best_good is None or best_bad is None:
        return {"margin": 0.0, "best_good": best_good, "best_bad": best_bad, "matched": matched}
    return {
        "margin": best_bad - best_good,
        "best_good": best_good,
        "best_bad": best_bad,
        "matched": matched,
    }


async def match_references(
    session: AsyncSession,
    item_key: str,
    kind: str,
    embedding: list[float],
    top_k: int = 5,
) -> Evidence:
    raw = await match_raw(session, item_key, kind, embedding, top_k)
    if raw is None:
        return Evidence(item_key, kind, "none", 0.0, 0.0, None, None, [])

    best_good, best_bad, matched = raw["best_good"], raw["best_bad"], raw["matched"]
    # Both classes are needed to tell "good" from "bad".
    if best_good is None or best_bad is None:
        return Evidence(item_key, kind, "none", 0.0, 0.0, best_good, best_bad, matched)
    if max(best_good, best_bad) < MIN_SIMILARITY:
        return Evidence(item_key, kind, "none", 0.0, 0.0, best_good, best_bad, matched)

    margin = raw["margin"]
    severity: Severity = "none"
    for threshold, band in MARGIN_BANDS:
        if margin < threshold:
            severity = band  # type: ignore[assignment]
            break
    confidence = max(0.0, min(1.0, margin / 0.2)) * max(best_good, best_bad)
    return Evidence(item_key, kind, severity, confidence, margin, best_good, best_bad, matched)


def _cli() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="CheckMoto reference fingerprints")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="fingerprint a folder of labelled clips or photos")
    ingest.add_argument("folder", type=Path)
    ingest.add_argument("--kind", choices=["audio", "image"], required=True)
    ingest.add_argument("--label", choices=["good", "bad"], required=True)
    ingest.add_argument("--item", required=True, help="checklist item_key, e.g. engine_knock")
    ingest.add_argument("--source", required=True, help="e.g. visc8, field_2026_12")
    ingest.add_argument("--licence", default=None)
    ingest.add_argument("--vehicle", default=None)
    ingest.add_argument("--fault-tag", default=None)
    ingest.add_argument("--embed-model", choices=["checkmoto-v0", "yamnet"], default=None)
    ingest.add_argument("--image-embed-model", choices=["checkmoto-v0", "clip"], default=None)

    probe = sub.add_parser("match", help="fingerprint one file and match it")
    probe.add_argument("path", type=Path)
    probe.add_argument("--kind", choices=["audio", "image"], required=True)
    probe.add_argument("--item", required=True)
    probe.add_argument("--top", type=int, default=5)

    sub.add_parser("stats", help="count stored references")

    args = parser.parse_args()

    if getattr(args, "embed_model", None):
        os.environ["CHECKMOTO_EMBED_MODEL"] = args.embed_model
    if getattr(args, "image_embed_model", None):
        os.environ["CHECKMOTO_IMAGE_EMBED_MODEL"] = args.image_embed_model

    from app.database import Session, create_schema

    async def run() -> None:
        await create_schema()
        async with Session() as session:
            if args.command == "ingest":
                print(
                    f"audio embedding model: {audio_model_name()} | "
                    f"image embedding model: {image_model_name()}"
                )
                created, skipped = await ingest_folder(
                    session,
                    args.folder,
                    kind=args.kind,
                    label=args.label,
                    item_key=args.item,
                    source=args.source,
                    licence=args.licence,
                    vehicle_id=args.vehicle,
                    fault_tag=args.fault_tag,
                )
                print(f"Ingested {created} new, skipped {skipped} duplicate(s).")
            elif args.command == "match":
                embedding = embed_path(args.path, args.kind)
                evidence = await match_references(session, args.item, args.kind, embedding, args.top)
                print(f"severity={evidence.severity} confidence={evidence.confidence:.2f} margin={evidence.margin:.3f}")
                for row in evidence.matched:
                    print(f"  {row['similarity']:.3f} {row['label']:4} {row['source']}")
            else:
                rows = list((await session.scalars(select(ReferenceAsset))).all())
                by_key: dict[str, int] = {}
                for row in rows:
                    by_key[f"{row.kind}:{row.item_key}:{row.label}"] = by_key.get(f"{row.kind}:{row.item_key}:{row.label}", 0) + 1
                print(f"{len(rows)} reference(s)")
                for key, count in sorted(by_key.items()):
                    print(f"  {key}: {count}")

    asyncio.run(run())


if __name__ == "__main__":
    _cli()
