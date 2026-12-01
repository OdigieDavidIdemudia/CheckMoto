from __future__ import annotations

"""Seed CheckMoto from the reviewed estimate tables.

Usage:
    python seed.py --export     # write ../data/price_estimates.json and print a summary
    python seed.py --db         # create the schema (if missing) and upsert the seeds

Both flags can be combined: python seed.py --export --db

The database URL comes from DATABASE_URL. Without it, a local SQLite file is used so
the script can be exercised before Neon is wired in. All seeded prices are estimates
(price_source: estimate) and must be reviewed before launch.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app import seed_data
from app.database import Session, create_schema
from app.models import ChecklistTemplate, Vehicle

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
EXPORT_PATH = DATA_DIR / "price_estimates.json"


def export_estimates() -> dict:
    vehicles = seed_data.vehicle_rows()
    tiers = {row["make"] + " " + row["model"]: row["brand_tier"] for row in vehicles}

    checklist = []
    for row in seed_data.checklist_rows():
        checklist.append(
            {
                "category": row["category"],
                "weight": row["weight"],
                "is_dealbreaker": row["is_dealbreaker"],
                "base_repair_cost_ngn_japanese": row["base_repair_cost_ngn"],
                "beginner_prompt": row["beginner_prompt"],
                "everyday_prompt": row["everyday_prompt"],
                "enthusiast_prompt": row["enthusiast_prompt"],
            }
        )

    repair_by_tier = {
        tier: [
            {
                "category": row["category"],
                "weight": row["weight"],
                "is_dealbreaker": row["is_dealbreaker"],
                "repair_cost_ngn": round(row["base_repair_cost_ngn"] * multiplier, -3),
            }
            for row in seed_data.checklist_rows()
        ]
        for tier, multiplier in seed_data.TIER_REPAIR_MULTIPLIER.items()
    }

    payload = {
        "status": "ESTIMATES — review required before launch",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "vehicle_count": len(vehicles),
        "checklist_item_count": len(checklist),
        "price_source": "estimate",
        "vehicles": [
            {
                "make": row["make"],
                "model": row["model"],
                "years": f"{row['year_start']}–{row['year_end']}",
                "brand_tier": row["brand_tier"],
                "local_median_ngn_2022": row["ngn_price_local_median"],
                "tokunbo_median_ngn_2022": row["ngn_price_tokunbo_median"],
            }
            for row in vehicles
        ],
        "checklist": checklist,
        "repair_costs_by_tier": repair_by_tier,
        "year_rule": {
            "price_basis_year": 2022,
            "growth_per_year": seed_data.YEAR_GROWTH_PER_YEAR,
            "floor": seed_data.YEAR_FLOOR,
        },
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


async def seed_database() -> tuple[int, int]:
    await create_schema()
    inserted_vehicles = 0
    async with Session() as session:
        for row in seed_data.vehicle_rows():
            existing = await session.scalar(
                select(Vehicle).where(
                    Vehicle.make == row["make"],
                    Vehicle.model == row["model"],
                    Vehicle.year_start == row["year_start"],
                )
            )
            if existing:
                continue
            session.add(Vehicle(**row))
            inserted_vehicles += 1

        existing_checklist = await session.scalar(select(ChecklistTemplate).limit(1))
        inserted_items = 0
        if existing_checklist is None:
            for row in seed_data.checklist_rows():
                session.add(ChecklistTemplate(**row))
                inserted_items += 1

        await session.commit()
    return inserted_vehicles, inserted_items


async def sync_checklist_copy() -> int:
    """Update existing templates to the current reviewed wording.

    Seed data only inserts when the table is empty, so a copy fix would otherwise never
    reach an existing database. Safe and cheap to run on every boot.
    """
    rows = {row["item_key"]: row for row in seed_data.checklist_rows()}
    updated = 0
    async with Session() as session:
        templates = (
            await session.scalars(
                select(ChecklistTemplate).where(ChecklistTemplate.item_key.is_not(None))
            )
        ).all()
        for template in templates:
            row = rows.get(template.item_key or "")
            if row is None:
                continue
            current = (template.beginner_prompt, template.everyday_prompt, template.enthusiast_prompt)
            wanted = (row["beginner_prompt"], row["everyday_prompt"], row["enthusiast_prompt"])
            if current == wanted:
                continue
            template.beginner_prompt, template.everyday_prompt, template.enthusiast_prompt = wanted
            updated += 1
        await session.commit()
    return updated


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="CheckMoto seed tool")
    parser.add_argument("--export", action="store_true", help="write data/price_estimates.json")
    parser.add_argument("--db", action="store_true", help="seed the database from DATABASE_URL")
    args = parser.parse_args()

    if not args.export and not args.db:
        parser.print_help()
        return

    if args.export:
        payload = export_estimates()
        print(f"Exported {payload['vehicle_count']} vehicles and {payload['checklist_item_count']} checklist items")
        print(f"Review file: {EXPORT_PATH}")

    if args.db:
        vehicles, items = asyncio.run(seed_database())
        print(f"Inserted {vehicles} vehicles and {items} checklist templates")

        for tier, multiplier in seed_data.TIER_REPAIR_MULTIPLIER.items():
            tier_total = sum(round(row["base_repair_cost_ngn"] * multiplier, -3) for row in seed_data.checklist_rows())
            print(f"  {tier}: total repair exposure ₦{tier_total:,.0f}")


if __name__ == "__main__":
    main()
