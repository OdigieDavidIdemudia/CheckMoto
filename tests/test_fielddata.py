from __future__ import annotations

import asyncio
import csv
import os
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TMP = Path(__file__).resolve().parent / ".tmp_field"
DB = Path(__file__).resolve().parent / f".tmp_field_{os.getpid()}.db"
os.environ["CHECKMOTO_ENV"] = "local"
os.environ["CHECKMOTO_EMBED_MODEL"] = "checkmoto-v0"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"

RATE = 16_000


def write_wav(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def synth(seed: int, knock: bool, rate_hz: float = 8.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(RATE * 3)) / RATE
    samples = 0.28 * np.sin(2 * np.pi * 60 * t) + 0.08 * np.sin(2 * np.pi * 120 * t) + rng.normal(0, 0.01, len(t))
    if knock:
        burst_len = int(RATE * 0.02)
        tb = np.arange(burst_len) / RATE
        burst = 0.55 * np.sin(2 * np.pi * 3000 * tb) * np.hanning(burst_len)
        step = int(RATE / rate_hz)
        for start in range(0, len(samples) - burst_len, step):
            samples[start : start + burst_len] += burst
    return samples


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    write_wav(TMP / "good1.wav", synth(1, False))
    write_wav(TMP / "good2.wav", synth(2, False, 7.5))
    write_wav(TMP / "bad1.wav", synth(3, True, 8.0))
    write_wav(TMP / "bad2.wav", synth(4, True, 9.0))

    manifest = TMP / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "kind", "item_key", "label", "source", "consent", "fault_tag"])
        writer.writerow(["good1.wav", "audio", "engine_knock", "good", "test_field", "yes", ""])
        writer.writerow(["good2.wav", "audio", "engine_knock", "good", "test_field", "yes", ""])
        writer.writerow(["bad1.wav", "audio", "engine_knock", "bad", "test_field", "yes", "rod_knock"])
        writer.writerow(["bad2.wav", "audio", "engine_knock", "bad", "test_field", "yes", "rod_knock"])
        writer.writerow(["bad2.wav", "audio", "engine_knock", "bad", "test_field", "no", "no consent"])

    cases = TMP / "cases.csv"
    with cases.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "kind", "item_key", "expected"])
        writer.writerow(["good1.wav", "audio", "engine_knock", "good"])
        writer.writerow(["good2.wav", "audio", "engine_knock", "good"])
        writer.writerow(["bad1.wav", "audio", "engine_knock", "bad"])
        writer.writerow(["bad2.wav", "audio", "engine_knock", "bad"])

    from app.database import Session, create_schema, engine
    from app.fielddata import calibrate, coverage, import_manifest
    from app.references import ingest_file
    from app.seed import seed_database

    async def run() -> None:
        await create_schema()
        await seed_database()
        async with Session() as session:
            report = await import_manifest(session, manifest)
            print(f"import: {report.imported} imported, {report.duplicates} duplicate, {len(report.skipped)} skipped")
            assert report.imported == 4, report.lines()
            assert len(report.skipped) == 1 and "consent" in report.skipped[0]

            again = await import_manifest(session, manifest)
            assert again.imported == 0 and again.duplicates == 4, again.lines()

            table, gaps = await coverage(session, minimum=2)
            print(f"coverage: {table}")
            row = next(item for item in table if item["item_key"] == "engine_knock")
            assert row["good"] == 2 and row["bad"] == 2
            assert not gaps, gaps

            result = await calibrate(session, cases)
            best = result["best"]
            print(
                f"calibration: threshold {best.threshold:.2f} precision {best.precision:.2f} "
                f"recall {best.recall:.2f} fpr {best.false_positive_rate:.2f}"
            )
            assert best.recall >= 0.75, best
            assert best.false_positive_rate <= 0.05, best

        await engine.dispose()

    asyncio.run(run())

    DB.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(DB) + suffix).unlink(missing_ok=True)
    for path in TMP.glob("*"):
        path.unlink()
    TMP.rmdir()
    print("Field data test passed.")


if __name__ == "__main__":
    main()
