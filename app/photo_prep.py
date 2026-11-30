from __future__ import annotations

"""Normalise uploaded photos before vision analysis.

Phone photos arrive rotated, oversized and sometimes as PNG/WebP. Gemini bills by
pixels, so cap the long edge at 1600 px, apply EXIF orientation, and re-encode to
JPEG. This also removes metadata (GPS, device) before anything leaves the device.
"""

from pathlib import Path

from PIL import Image, ImageOps

MAX_EDGE = 1600
JPEG_QUALITY = 85


def prepare_photo(path: Path) -> Path:
    """Rewrite `path` as a normalised JPEG and return the new path."""
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        width, height = image.size
        scale = min(1.0, MAX_EDGE / max(width, height))
        if scale < 1.0:
            image = image.resize((max(1, int(width * scale)), max(1, int(height * scale))), Image.LANCZOS)
        target = path.with_suffix(".jpg")
        image.save(target, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    if target != path and path.exists():
        path.unlink()
    return target
