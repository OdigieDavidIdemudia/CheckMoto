from __future__ import annotations

import asyncio
import os
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.yamnet import available, embed

RATE = 16_000
TMP = Path(__file__).resolve().parent / ".tmp_yamnet"
DB = Path(__file__).resolve().parent / f".tmp_yamnet_{os.getpid()}.db"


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
    rng = np.random.default_rng(4)
    return 0.28 * np.sin(2 * np.pi * 60 * t) + 0.08 * np.sin(2 * np.pi * 120 * t) + rng.normal(0, 0.01, len(t))


def synth_knock(seconds: float = 3.0, rate_hz: float = 8.0) -> np.ndarray:
    samples = synth_clean(seconds)
    burst_len = int(RATE * 0.02)
    t = np.arange(burst_len) / RATE
    burst = 0.55 * np.sin(2 * np.pi * 3000 * t) * np.hanning(burst_len)
    step = int(RATE / rate_hz)
    for start in range(0, len(samples) - burst_len, step):
        samples[start : start + burst_len] += burst
    return samples


def main() -> None:
    if not available():
        print("YAMNet model not fetched; run: python -m app.yamnet --fetch")
        return

    clean_path = write_wav(TMP / "clean.wav", synth_clean())
    knock_path = write_wav(TMP / "knock.wav", synth_knock())

    clean = embed(clean_path)
    knock = embed(knock_path)
    similarity = float(np.dot(clean.vector, knock.vector))
    print(f"clean labels: {[row['label'] for row in clean.labels][:3]}")
    print(f"knock labels: {[row['label'] for row in knock.labels][:3]}")
    print(f"cosine(clean, knock) = {similarity:.3f}")

    assert len(clean.vector) == 1024 and len(knock.vector) == 1024
    assert clean.labels and knock.labels
    assert similarity < 0.95, "embeddings are too similar to separate classes"

    os.environ["CHECKMOTO_EMBED_MODEL"] = "yamnet"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"

    from app.database import Session, create_schema, engine
    from app.references import embed_path, ingest_file, match_references
    from app.seed import seed_database

    async def run() -> None:
        await create_schema()
        await seed_database()
        async with Session() as session:
            await ingest_file(session, clean_path, kind="audio", label="good", item_key="engine_knock", source="test_yamnet")
            await ingest_file(session, knock_path, kind="audio", label="bad", item_key="engine_knock", source="test_yamnet")

            clean_evidence = await match_references(session, "engine_knock", "audio", embed_path(clean_path, "audio"))
            knock_evidence = await match_references(session, "engine_knock", "audio", embed_path(knock_path, "audio"))
            print(f"clean -> {clean_evidence.severity} (margin {clean_evidence.margin:.3f})")
            print(f"knock -> {knock_evidence.severity} (margin {knock_evidence.margin:.3f})")

            assert clean_evidence.severity in {"none", "minor"}, clean_evidence.severity
            assert knock_evidence.severity in {"moderate", "severe"}, knock_evidence.severity

        await engine.dispose()

    asyncio.run(run())

    DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(DB) + suffix).unlink(missing_ok=True)
    for path in TMP.glob("*"):
        path.unlink()
    TMP.rmdir()
    print("YAMNet test passed.")


if __name__ == "__main__":
    main()
