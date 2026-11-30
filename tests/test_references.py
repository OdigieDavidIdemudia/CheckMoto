from __future__ import annotations

import asyncio
import os
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHECKMOTO_ENV", "local")
# Each run gets its own database so leftover rows cannot break the dedupe checks.
REFS_DB = Path(__file__).resolve().parent / f".tmp_refs_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{REFS_DB.as_posix()}"

from PIL import Image

from app.database import Session, create_schema
from app.references import ingest_file, match_references
from app.seed import seed_database

RATE = 16_000
TMP = Path(__file__).resolve().parent / ".tmp_refs"


def write_wav(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def synth_clean(seconds: float = 3.0) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    rng = np.random.default_rng(3)
    return 0.28 * np.sin(2 * np.pi * 60 * t) + 0.08 * np.sin(2 * np.pi * 120 * t) + rng.normal(0, 0.01, len(t))


def synth_knock(seconds: float = 3.0, rate_hz: float = 8.0) -> np.ndarray:
    samples = synth_clean(seconds)
    burst_len = int(RATE * 0.02)
    t_burst = np.arange(burst_len) / RATE
    burst = 0.55 * np.sin(2 * np.pi * 3000 * t_burst) * np.hanning(burst_len)
    step = int(RATE / rate_hz)
    for start in range(0, len(samples) - burst_len, step):
        samples[start:start + burst_len] += burst
    return samples


def colour_image(path: Path, colour: tuple[int, int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (320, 240), colour)
    image.save(path)
    return path


async def run() -> None:
    await create_schema()
    await seed_database()
    async with Session() as session:
        clean = write_wav(TMP / "clean.wav", synth_clean())
        knock = write_wav(TMP / "knock.wav", synth_knock())

        good, created_good = await ingest_file(
            session, clean, kind="audio", label="good", item_key="engine_knock",
            source="test_synthetic", licence="test",
        )
        bad, created_bad = await ingest_file(
            session, knock, kind="audio", label="bad", item_key="engine_knock",
            source="test_synthetic", licence="test", fault_tag="rod_knock",
        )
        assert created_good and created_bad
        assert len(good.embedding) == 64

        duplicate, created_again = await ingest_file(
            session, knock, kind="audio", label="bad", item_key="engine_knock",
            source="test_synthetic", licence="test",
        )
        assert not created_again and duplicate.sha256 == bad.sha256

        from app.references import extract_audio_embedding

        clean_evidence = await match_references(session, "engine_knock", "audio", extract_audio_embedding(clean))
        knock_evidence = await match_references(session, "engine_knock", "audio", extract_audio_embedding(knock))
        print(f"clean -> {clean_evidence.as_dict()}")
        print(f"knock -> {knock_evidence.as_dict()}")

        assert clean_evidence.severity in {"none", "minor"}, clean_evidence.severity
        assert knock_evidence.severity in {"moderate", "severe"}, knock_evidence.severity
        assert knock_evidence.confidence > 0

        red = colour_image(TMP / "red.jpg", (220, 30, 30))
        blue = colour_image(TMP / "blue.jpg", (30, 30, 220))
        await ingest_file(session, red, kind="image", label="good", item_key="dashboard_lights", source="test_synthetic")
        await ingest_file(session, blue, kind="image", label="bad", item_key="dashboard_lights", source="test_synthetic")

        from app.references import extract_image_embedding

        red_evidence = await match_references(session, "dashboard_lights", "image", extract_image_embedding(red))
        blue_evidence = await match_references(session, "dashboard_lights", "image", extract_image_embedding(blue))
        print(f"red  -> {red_evidence.as_dict()}")
        print(f"blue -> {blue_evidence.as_dict()}")
        assert red_evidence.severity in {"none", "minor"}, red_evidence.severity
        assert blue_evidence.severity in {"moderate", "severe"}, blue_evidence.severity

        empty = await match_references(session, "unknown_item", "audio", extract_audio_embedding(clean))
        assert empty.severity == "none" and empty.confidence == 0 and not empty.matched

    for path in TMP.rglob("*"):
        if path.is_file():
            path.unlink()
    for folder in sorted(TMP.rglob("*"), reverse=True):
        if folder.is_dir():
            folder.rmdir()
    TMP.rmdir()

    from app.database import engine

    await engine.dispose()
    REFS_DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(REFS_DB) + suffix).unlink(missing_ok=True)
    print("Reference matching test passed.")


if __name__ == "__main__":
    asyncio.run(run())
