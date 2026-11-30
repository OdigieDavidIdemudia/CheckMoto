from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw

from app.clip import available, embed

TMP = Path(__file__).resolve().parent / ".tmp_clip"
DB = Path(__file__).resolve().parent / f".tmp_clip_{os.getpid()}.db"


def dashboard(path: Path, background: tuple[int, int, int], lamp: tuple[int, int, int]) -> Path:
    """A cluster photo. `background` sets the scene; `lamp` the lit warning icon.

    CLIP is a scene-level embedding: two photos of the same cluster with only the lamp
    colour changed score ~0.93, which is why lamp detection needs a detector rather than
    this backend. The test uses visibly different scenes, the retrieval use case.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (640, 400), background)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((40, 260, 600, 380), radius=24, outline=(60, 70, 84), width=3)
    for x in (120, 260, 400, 520):
        draw.ellipse((x, 140, x + 64, 204), fill=(40, 46, 56))
    draw.ellipse((120, 140, 184, 204), fill=lamp)
    draw.line((300, 320, 360, 320), fill=(90, 100, 116), width=4)
    image.save(path, format="JPEG", quality=90)
    return path


def main() -> None:
    if not available():
        print("CLIP model not fetched; run: python -m app.clip --fetch")
        return

    amber = dashboard(TMP / "amber.jpg", (14, 18, 24), (235, 170, 30))
    red = dashboard(TMP / "red.jpg", (120, 30, 30), (240, 60, 60))

    a = embed(amber)
    b = embed(red)
    similarity = float(np.dot(a.vector, b.vector))
    print(f"dims: {len(a.vector)} | cosine(amber, red) = {similarity:.3f}")
    assert len(a.vector) >= 128
    assert similarity < 0.9, f"scenes should separate in feature space, got {similarity:.3f}"

    os.environ["CHECKMOTO_IMAGE_EMBED_MODEL"] = "clip"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"

    from app.database import Session, create_schema, engine
    from app.references import embed_path, ingest_file, match_references
    from app.seed import seed_database

    async def run() -> None:
        await create_schema()
        await seed_database()
        async with Session() as session:
            await ingest_file(session, amber, kind="image", label="good", item_key="dashboard_lights", source="test_clip")
            await ingest_file(session, red, kind="image", label="bad", item_key="dashboard_lights", source="test_clip")

            good = await match_references(session, "dashboard_lights", "image", embed_path(amber, "image"))
            bad = await match_references(session, "dashboard_lights", "image", embed_path(red, "image"))
            print(f"amber -> {good.severity} (margin {good.margin:.3f})")
            print(f"red   -> {bad.severity} (margin {bad.margin:.3f})")
            assert good.severity in {"none", "minor"}, good.severity
            assert bad.severity in {"moderate", "severe"}, bad.severity

        await engine.dispose()

    asyncio.run(run())

    DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(DB) + suffix).unlink(missing_ok=True)
    for path in TMP.glob("*"):
        path.unlink()
    TMP.rmdir()
    print("CLIP test passed.")


if __name__ == "__main__":
    main()
