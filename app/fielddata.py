from __future__ import annotations

"""Field data intake and matcher calibration.

The reference store is only as good as its labelled examples. This module makes
collection repeatable:

    python -m app.fielddata template --out field/manifest.csv
    python -m app.fielddata import field/2026-12-camry/manifest.csv --dry-run
    python -m app.fielddata import field/2026-12-camry/manifest.csv
    python -m app.fielddata coverage --min 5
    python -m app.fielddata calibrate field/2026-12-camry/cases.csv

Manifest columns (required): file, kind, item_key, label, source, consent
Optional: vehicle, fault_tag, licence, captured_by, captured_at, notes

`consent` must be yes/true/1. Field recordings are of third-party cars; without a
recorded consent row we do not ingest the file.

Cases file for calibration: file, kind, item_key, expected (good|bad)
"""

import argparse
import asyncio
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from sqlalchemy import func, select

from app.config import get_settings
from app.references import (
    AUDIO_EXTENSIONS,
    IMAGE_EXTENSIONS,
    MIN_SIMILARITY,
    audio_model_name,
    embed_path,
    image_model_name,
    ingest_file,
    match_raw,
)
from app.models import ReferenceAsset

MANIFEST_COLUMNS = [
    "file",
    "kind",
    "item_key",
    "label",
    "source",
    "consent",
    "vehicle",
    "fault_tag",
    "licence",
    "captured_by",
    "captured_at",
    "notes",
]
REQUIRED = {"file", "kind", "item_key", "label", "source", "consent"}
TRUTHY = {"yes", "true", "1", "y", "granted"}


@dataclass
class ImportReport:
    imported: int = 0
    duplicates: int = 0
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def lines(self) -> Iterable[str]:
        yield f"imported {self.imported}, duplicates {self.duplicates}, skipped {len(self.skipped)}, errors {len(self.errors)}"
        for row in self.skipped:
            yield f"  skipped: {row}"
        for row in self.errors:
            yield f"  error: {row}"


def read_manifest(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("manifest is empty")
    missing = REQUIRED - set(rows[0].keys())
    if missing:
        raise ValueError(f"manifest missing columns: {sorted(missing)}")
    return rows


def _allowed(kind: str) -> set[str]:
    return AUDIO_EXTENSIONS if kind == "audio" else IMAGE_EXTENSIONS


async def import_manifest(session, manifest_path: Path, dry_run: bool = False) -> ImportReport:
    rows = read_manifest(manifest_path)
    root = manifest_path.parent
    report = ImportReport()

    for index, row in enumerate(rows, start=2):
        name = (row.get("file") or "").strip()
        kind = (row.get("kind") or "").strip().lower()
        item_key = (row.get("item_key") or "").strip()
        label = (row.get("label") or "").strip().lower()
        source = (row.get("source") or "").strip()
        consent = (row.get("consent") or "").strip().lower()

        if kind not in {"audio", "image"}:
            report.errors.append(f"line {index} {name}: kind must be audio or image")
            continue
        if label not in {"good", "bad"}:
            report.errors.append(f"line {index} {name}: label must be good or bad")
            continue
        if consent not in TRUTHY:
            report.skipped.append(f"line {index} {name}: no recorded consent")
            continue
        if not item_key or not source:
            report.errors.append(f"line {index} {name}: item_key and source are required")
            continue

        path = (root / name).resolve()
        if not path.exists():
            report.errors.append(f"line {index} {name}: file not found")
            continue
        if path.suffix.lower() not in _allowed(kind):
            report.errors.append(f"line {index} {name}: unsupported {kind} extension {path.suffix}")
            continue

        if dry_run:
            report.imported += 1
            continue

        try:
            _, created = await ingest_file(
                session,
                path,
                kind=kind,
                label=label,
                item_key=item_key,
                source=source,
                licence=(row.get("licence") or None),
                vehicle_id=(row.get("vehicle") or None),
                fault_tag=(row.get("fault_tag") or None),
            )
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
            report.errors.append(f"line {index} {name}: {exc}")
            continue

        if created:
            report.imported += 1
        else:
            report.duplicates += 1

    return report


async def coverage(session, minimum: int = 5, include_empty: bool = False) -> tuple[list[dict], list[str]]:
    audio_model = audio_model_name()
    image_model = image_model_name()
    rows = list(
        (
            await session.execute(
                select(
                    ReferenceAsset.item_key,
                    ReferenceAsset.kind,
                    ReferenceAsset.label,
                    ReferenceAsset.embed_model,
                    func.count().label("count"),
                ).group_by(
                    ReferenceAsset.item_key,
                    ReferenceAsset.kind,
                    ReferenceAsset.label,
                    ReferenceAsset.embed_model,
                )
            )
        ).all()
    )
    summary: dict[tuple[str, str, str], int] = {}
    for item_key, kind, label, model, count in rows:
        expected = audio_model if kind == "audio" else image_model
        if model != expected:
            continue
        summary[(item_key, kind, label)] = summary.get((item_key, kind, label), 0) + count

    table: list[dict] = []
    gaps: list[str] = []
    keys = {(item_key, kind) for item_key, kind, _ in summary}
    if include_empty:
        from app.seed_data import ITEM_KEYS

        keys |= {(item_key, kind) for item_key in ITEM_KEYS for kind in ("audio", "image")}
    for item_key, kind in sorted(keys):
        good = summary.get((item_key, kind, "good"), 0)
        bad = summary.get((item_key, kind, "bad"), 0)
        table.append({"item_key": item_key, "kind": kind, "good": good, "bad": bad})
        if good < minimum or bad < minimum:
            gaps.append(f"{kind}:{item_key} has good={good} bad={bad} (want >={minimum} each)")
    return table, gaps


@dataclass
class Calibration:
    threshold: float
    tp: int
    fp: int
    tn: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def false_positive_rate(self) -> float:
        return self.fp / (self.fp + self.tn) if self.fp + self.tn else 0.0

    @property
    def f1(self) -> float:
        return 2 * self.precision * self.recall / (self.precision + self.recall) if self.precision + self.recall else 0.0


async def calibrate(session, cases_path: Path, max_fpr: float = 0.05) -> dict:
    with cases_path.open(newline="", encoding="utf-8-sig") as handle:
        cases = list(csv.DictReader(handle))
    if not cases:
        raise ValueError("cases file is empty")
    root = cases_path.parent

    observed: list[dict] = []
    for index, row in enumerate(cases, start=2):
        name = (row.get("file") or "").strip()
        kind = (row.get("kind") or "").strip().lower()
        item_key = (row.get("item_key") or "").strip()
        expected = (row.get("expected") or "").strip().lower()
        if kind not in {"audio", "image"} or expected not in {"good", "bad"}:
            raise ValueError(f"line {index}: kind must be audio/image and expected good/bad")
        path = (root / name).resolve()
        if not path.exists():
            raise FileNotFoundError(f"line {index}: {path} not found")
        embedding = embed_path(path, kind)
        raw = await match_raw(session, item_key, kind, embedding)
        if raw is None:
            raise ValueError(f"no references stored for {kind}:{item_key}")
        observed.append(
            {
                "file": name,
                "expected": expected,
                "margin": raw["margin"],
                "best": max(raw["best_good"] or 0.0, raw["best_bad"] or 0.0),
            }
        )

    sweep: list[Calibration] = []
    threshold = 0.02
    while threshold <= 0.3001:
        tp = fp = tn = fn = 0
        for row in observed:
            flagged = row["margin"] >= threshold and row["best"] >= MIN_SIMILARITY
            if flagged and row["expected"] == "bad":
                tp += 1
            elif flagged:
                fp += 1
            elif row["expected"] == "bad":
                fn += 1
            else:
                tn += 1
        sweep.append(Calibration(round(threshold, 2), tp, fp, tn, fn))
        threshold += 0.01

    # Prefer the best F1 that respects the false-positive ceiling; a false F is the
    # expensive error, so we never trade precision away for recall.
    eligible = [row for row in sweep if row.false_positive_rate <= max_fpr]
    pool = eligible or sweep
    best = max(pool, key=lambda row: (row.f1, row.precision))
    return {
        "cases": len(observed),
        "best": best,
        "sweep": sweep,
        "observed": observed,
        "false_positive_ceiling": max_fpr,
    }


def _write_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(MANIFEST_COLUMNS)
        writer.writerow(
            ["audio/camry-2015-knock-01.m4a", "audio", "engine_knock", "bad", "field_2026_12", "yes", "", "rod_knock", "", "DA", "", "cold start, 8 Hz knock confirmed"]
        )
        writer.writerow(
            ["images/camry-2015-cluster.jpg", "image", "dashboard_lights", "good", "field_2026_12", "yes", "", "", "", "DA", "", "key ON, all lamps lit"]
        )


def _cli() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Field data intake and calibration")
    sub = parser.add_subparsers(dest="command", required=True)

    template = sub.add_parser("template")
    template.add_argument("--out", type=Path, default=Path("field/manifest.csv"))

    imp = sub.add_parser("import")
    imp.add_argument("manifest", type=Path)
    imp.add_argument("--dry-run", action="store_true")

    cov = sub.add_parser("coverage")
    cov.add_argument("--min", type=int, default=5)
    cov.add_argument("--all", action="store_true", help="include items with zero references")

    cal = sub.add_parser("calibrate")
    cal.add_argument("cases", type=Path)
    cal.add_argument("--max-fpr", type=float, default=0.05)

    args = parser.parse_args()
    if args.command == "template":
        _write_template(args.out)
        print(f"wrote {args.out}")
        return

    from app.database import Session, create_schema

    async def run() -> None:
        await create_schema()
        async with Session() as session:
            if args.command == "import":
                report = await import_manifest(session, args.manifest, args.dry_run)
                print("\n".join(report.lines()))
            elif args.command == "coverage":
                table, gaps = await coverage(session, args.min, args.all)
                print(f"{'item_key':28} {'kind':6} {'good':>5} {'bad':>5}")
                for row in table:
                    print(f"{row['item_key']:28} {row['kind']:6} {row['good']:5} {row['bad']:5}")
                if gaps:
                    print("\ngaps:")
                    for gap in gaps:
                        print(f"  {gap}")
            else:
                result = await calibrate(session, args.cases, args.max_fpr)
                best: Calibration = result["best"]
                print(
                    f"cases {result['cases']} | suggested threshold {best.threshold:.2f} "
                    f"| precision {best.precision:.2f} recall {best.recall:.2f} "
                    f"FPR {best.false_positive_rate:.2f} F1 {best.f1:.2f}"
                )
                print("file,expected,margin,flagged_at_suggested")
                for row in result["observed"]:
                    flagged = row["margin"] >= best.threshold and row["best"] >= MIN_SIMILARITY
                    print(f"{row['file']},{row['expected']},{row['margin']:.3f},{flagged}")

    asyncio.run(run())


if __name__ == "__main__":
    _cli()
