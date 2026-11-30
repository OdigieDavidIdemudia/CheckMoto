from __future__ import annotations

"""Seed data for CheckMoto.

All prices and repair costs are ESTIMATES for review only (`price_source: estimate`).
Replace them with scraped medians (Jiji, Carloaded, Cars45) and validated Lagos
workshop costs before launch. Do not market the numbers in this file as market data.
"""

# Prices are the median for a 2005 model and are adjusted upward to 2022 with
# YEAR_GROWTH_PER_YEAR. Both local (Nigerian-used) and tokunbo (foreign-used) medians
# are given in Naira. Car list confirmed by the product owner on 2026-11-28.
VEHICLES: list[dict] = [
    {"make": "Toyota", "model": "Corolla", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 4_000_000, "tokunbo": 7_800_000},
    {"make": "Toyota", "model": "Camry", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 5_200_000, "tokunbo": 9_500_000},
    {"make": "Honda", "model": "Accord", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 4_600_000, "tokunbo": 8_600_000},
    {"make": "Honda", "model": "Civic", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 3_800_000, "tokunbo": 7_200_000},
    {"make": "Toyota", "model": "Highlander", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 8_500_000, "tokunbo": 14_500_000},
    {"make": "Toyota", "model": "RAV4", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 6_500_000, "tokunbo": 11_500_000},
    {"make": "Lexus", "model": "RX 350", "year_start": 2007, "year_end": 2022, "tier": "japanese", "local": 9_000_000, "tokunbo": 15_500_000},
    {"make": "Honda", "model": "CR-V", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 5_500_000, "tokunbo": 9_000_000},
    {"make": "Honda", "model": "Pilot", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 7_200_000, "tokunbo": 12_000_000},
    {"make": "Hyundai", "model": "Sonata", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 4_200_000, "tokunbo": 7_500_000},
    {"make": "Hyundai", "model": "Elantra", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 3_400_000, "tokunbo": 6_200_000},
    {"make": "Hyundai", "model": "Tucson", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 5_200_000, "tokunbo": 9_000_000},
    {"make": "Hyundai", "model": "Santa Fe", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 5_800_000, "tokunbo": 10_000_000},
    {"make": "Kia", "model": "Sportage", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 4_800_000, "tokunbo": 8_500_000},
    {"make": "Kia", "model": "Sorento", "year_start": 2005, "year_end": 2022, "tier": "korean", "local": 5_200_000, "tokunbo": 9_200_000},
    {"make": "Mercedes-Benz", "model": "C-Class", "year_start": 2007, "year_end": 2022, "tier": "german_luxury", "local": 6_200_000, "tokunbo": 10_500_000},
    {"make": "Mercedes-Benz", "model": "E-Class", "year_start": 2007, "year_end": 2022, "tier": "german_luxury", "local": 7_200_000, "tokunbo": 12_000_000},
    {"make": "Mercedes-Benz", "model": "GLE-Class", "year_start": 2015, "year_end": 2022, "tier": "german_luxury", "local": 18_000_000, "tokunbo": 28_000_000},
    {"make": "Toyota", "model": "Sienna", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 6_200_000, "tokunbo": 10_500_000},
    {"make": "Toyota", "model": "Land Cruiser Prado", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 11_000_000, "tokunbo": 18_500_000},
    {"make": "Lexus", "model": "ES 350", "year_start": 2007, "year_end": 2018, "tier": "japanese", "local": 8_000_000, "tokunbo": 13_500_000},
    {"make": "Lexus", "model": "LX 570", "year_start": 2008, "year_end": 2021, "tier": "japanese", "local": 24_000_000, "tokunbo": 38_000_000},
    {"make": "Nissan", "model": "Altima", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 4_200_000, "tokunbo": 7_800_000},
    {"make": "Nissan", "model": "Pathfinder", "year_start": 2005, "year_end": 2022, "tier": "japanese", "local": 6_200_000, "tokunbo": 10_500_000},
    {"make": "Ford", "model": "Explorer", "year_start": 2005, "year_end": 2019, "tier": "american", "local": 5_200_000, "tokunbo": 9_000_000},
]

# Price grows this much per year of model age covered by the range. A 2005 C-Class is
# discounted by (1 - growth * 17) against the 2022 median, floored at YEAR_FLOOR.
YEAR_GROWTH_PER_YEAR = 0.045
YEAR_FLOOR = 0.55

# Display order of checklist categories in the inspection flow.
CATEGORY_ORDER: dict[str, int] = {
    "engine_sound": 0,
    "transmission": 1,
    "suspension": 2,
    "electronics": 3,
    "body_flood": 4,
}

# Repair-cost multiplier by the brand tier of the vehicle.
TIER_REPAIR_MULTIPLIER: dict[str, float] = {
    "japanese": 1.0,
    "korean": 0.95,
    "american": 1.2,
    "german_luxury": 1.6,
}

# Stable keys for each checklist item. References, evidence and per-item reporting
# bind to these, never to database UUIDs. Order matches CHECKLIST_ITEMS below.
ITEM_KEYS: list[str] = [
    "engine_oil",
    "engine_knock",
    "transmission_engagement",
    "transmission_fluid",
    "flood_damage",
    "seat_belts",
    "dashboard_lights",
    "cabin_electronics",
    "exterior_lights",
    "steering",
    "suspension_bounce",
    "front_end_noise",
    "tyres_brakes",
    "timing_chain",
    "oil_leaks",
    "engine_mounts",
    "ac_cooling",
    "cv_boots",
]

# Universal checklist. vehicle_id is NULL so every car inherits it. Repair costs are
# the Japanese-tier base and are multiplied by TIER_REPAIR_MULTIPLIER at seed time.
CHECKLIST_ITEMS: list[dict] = [
    {
        "category": "engine_sound",
        "weight": 10.0,
        "is_dealbreaker": False,
        "base_repair": 180_000,
        "beginner": "Engine oil on the dipstick should be amber or light brown, never milky or grey. Is it clean?",
        "everyday": "Check the dipstick and oil filler cap for clean oil with no coolant emulsion or sludge. Is the oil clean?",
        "enthusiast": "Inspect dipstick and filler cap for coolant emulsion, metallic glitter, or sludge. Is the oil condition acceptable?",
    },
    {
        "category": "engine_sound",
        "weight": 20.0,
        "is_dealbreaker": True,
        "base_repair": 1_800_000,
        "beginner": "When the engine idles, do you hear a loud knock, grinding, or metallic rattle? It should sound steady with no knocking.",
        "everyday": "On cold start, listen for knocking, lifter tick, or rattles that persist for more than 30 seconds.",
        "enthusiast": "Assess cold-start audio for rod knock, upper-engine tick, piston slap, or exhaust leak. Any hard knock?",
    },
    {
        "category": "transmission",
        "weight": 25.0,
        "is_dealbreaker": True,
        "base_repair": 2_500_000,
        "beginner": "With the engine running and the brake pressed, does the car engage Reverse and Drive smoothly without slipping or banging?",
        "everyday": "Test Reverse to Drive, then Drive to Reverse transition. Any slip, delay over 2 seconds, or harsh engagement?",
        "enthusiast": "Check shift quality, torque-converter stall speed, and CVT judder under light throttle. Any slip, flare, or harsh engagement?",
    },
    {
        "category": "transmission",
        "weight": 8.0,
        "is_dealbreaker": False,
        "base_repair": 90_000,
        "beginner": "The transmission fluid should be red or pink, not dark brown or burnt-smelling. Is it clean?",
        "everyday": "Check ATF colour and smell. Burnt or black fluid with a slipping feel?",
        "enthusiast": "Inspect ATF/fluid condition and colour. Any burnt smell, metal paste, or black fluid?",
    },
    {
        "category": "body_flood",
        "weight": 30.0,
        "is_dealbreaker": True,
        "base_repair": 3_500_000,
        "beginner": "Look under the seats and in the boot for wet carpets, muddy waterlines, or rusty bolts. Any sign of flooding?",
        "everyday": "Inspect under-seat wiring, seat rails, and boot floor for mud, silt, or fresh rust consistent with flood damage.",
        "enthusiast": "Check seat rails, connectors, spare-wheel well, and seat foam for silt, oxidation, or aftermarket wiring caused by flooding.",
    },
    {
        "category": "body_flood",
        "weight": 10.0,
        "is_dealbreaker": False,
        "base_repair": 140_000,
        "beginner": "Do the seat belts pull out smoothly and retract? A flooded car often has stiff or stained belts.",
        "everyday": "Check seat-belt retraction, staining, and buckle condition.",
        "enthusiast": "Assess seat belts for retraction, fraying, staining, and buckle corrosion.",
    },
    {
        "category": "electronics",
        "weight": 15.0,
        "is_dealbreaker": True,
        "base_repair": 400_000,
        "beginner": "Before starting the engine, do all dashboard warning lights come on, including the check-engine light? A light that never comes on may be taped over.",
        "everyday": "Run the key-on bulb check. Do all warning lights illuminate, and does the check-engine light come on and then go off?",
        "enthusiast": "Verify cluster bulb-check function. Confirm MIL, ABS, and SRS lamps illuminate at key-on and extinguish after start.",
    },
    {
        "category": "electronics",
        "weight": 6.0,
        "is_dealbreaker": False,
        "base_repair": 120_000,
        "beginner": "Do all the windows, mirrors, horn, wipers, and air conditioning work?",
        "everyday": "Check power windows, mirrors, central locking, horn, wipers, and AC cooling.",
        "enthusiast": "Function-test power windows, mirrors, central locking, horn, wipers, and AC vent temperature drop.",
    },
    {
        "category": "electronics",
        "weight": 5.0,
        "is_dealbreaker": False,
        "base_repair": 90_000,
        "beginner": "Are the headlights, brake lights, reverse light, and indicators all working?",
        "everyday": "Check all exterior lamps: headlights, brake lights, indicators, reverse, and hazards.",
        "enthusiast": "Verify all exterior lamp functions, including high beam, hazards, and reverse.",
    },
    {
        "category": "suspension",
        "weight": 12.0,
        "is_dealbreaker": False,
        "base_repair": 300_000,
        "beginner": "Does the car steer straight, and is the steering wheel free of vibration when driving?",
        "everyday": "Drive over a bumpy road: listen for clunks and check for steering pull or vibration at speed.",
        "enthusiast": "Assess steering centring, vibration, and rack/pinion play under load.",
    },
    {
        "category": "suspension",
        "weight": 15.0,
        "is_dealbreaker": False,
        "base_repair": 450_000,
        "beginner": "Push down on each corner of the car. Does it bounce back once and settle, without continuing to bounce?",
        "everyday": "Corner bounce test for worn shock absorbers, and check for visible strut leaks.",
        "enthusiast": "Assess struts and shock absorbers for leakage, bounce damping, and mount noise.",
    },
    {
        "category": "suspension",
        "weight": 10.0,
        "is_dealbreaker": False,
        "base_repair": 250_000,
        "beginner": "Listen for knocking or clunking from the front wheels when driving slowly over bumps.",
        "everyday": "Check for play and knocking from ball joints, control arms, and sway-bar links.",
        "enthusiast": "Test ball joints, tie-rod ends, control-arm bushings, and sway-bar links for play and knocking.",
    },
    {
        "category": "body_flood",
        "weight": 8.0,
        "is_dealbreaker": False,
        "base_repair": 200_000,
        "beginner": "Do all four tyres have matching tread, and are the brake pedal and handbrake firm?",
        "everyday": "Check tyre age and tread depth, brake pedal feel, and handbrake hold.",
        "enthusiast": "Assess tyre wear pattern and age, brake pad thickness, pedal firmness, and handbrake efficiency.",
    },
    {
        "category": "engine_sound",
        "weight": 10.0,
        "is_dealbreaker": False,
        "base_repair": 350_000,
        "beginner": "Do you hear a rattling chain noise at cold start that goes away after a few seconds?",
        "everyday": "Listen for timing-chain rattle on cold start. Does it disappear after a few seconds?",
        "enthusiast": "Assess for timing-chain rattle, VVT phaser noise, and belt condition.",
    },
    {
        "category": "engine_sound",
        "weight": 6.0,
        "is_dealbreaker": False,
        "base_repair": 120_000,
        "beginner": "Are there fresh oil leaks on the engine or under the car?",
        "everyday": "Check for oil leaks around the valve cover, sump, and under the engine bay.",
        "enthusiast": "Inspect for valve-cover, sump, rear-main-seal, and PCV-related leaks.",
    },
    {
        "category": "engine_sound",
        "weight": 5.0,
        "is_dealbreaker": False,
        "base_repair": 80_000,
        "beginner": "Does the engine shake or vibrate unusually at idle?",
        "everyday": "Check for engine vibration or shaking at idle, which may point to worn mounts.",
        "enthusiast": "Assess engine mount condition and idle stability for abnormal vibration.",
    },
    {
        "category": "body_flood",
        "weight": 8.0,
        "is_dealbreaker": False,
        "base_repair": 220_000,
        "beginner": "Does the air conditioning blow cold air within a minute?",
        "everyday": "Check AC vent temperature and cooling speed.",
        "enthusiast": "Measure AC vent temperature drop and inspect for compressor noise or refrigerant leaks.",
    },
    {
        "category": "suspension",
        "weight": 5.0,
        "is_dealbreaker": False,
        "base_repair": 60_000,
        "beginner": "Do the CV axle boots look intact, without grease spilling out?",
        "everyday": "Check CV boots for splits or grease leakage and listen for clicking on full lock.",
        "enthusiast": "Inspect CV joint boots for splits, grease leakage, and clicking on full lock.",
    },
]


def year_factor(year: int, year_start: int) -> float:
    """Discount a model-year price against the newest year in the range."""
    age_below_newest = max(0, 2022 - year)
    return max(YEAR_FLOOR, 1.0 - YEAR_GROWTH_PER_YEAR * age_below_newest)


def vehicle_rows() -> list[dict]:
    rows: list[dict] = []
    for item in VEHICLES:
        rows.append(
            {
                "make": item["make"],
                "model": item["model"],
                "year_start": item["year_start"],
                "year_end": item["year_end"],
                "brand_tier": item["tier"],
                "ngn_price_local_median": item["local"],
                "ngn_price_tokunbo_median": item["tokunbo"],
                "price_source": "estimate",
                "optimal_specs": {
                    "price_basis_year": 2022,
                    "year_growth_per_year": YEAR_GROWTH_PER_YEAR,
                    "year_floor": YEAR_FLOOR,
                    "note": "Estimated Lagos medians. Replace with scraped data.",
                },
                "known_weak_points": {},
            }
        )
    return rows


def checklist_rows() -> list[dict]:
    if len(ITEM_KEYS) != len(CHECKLIST_ITEMS):
        raise ValueError(f"{len(CHECKLIST_ITEMS)} checklist items but {len(ITEM_KEYS)} keys")
    rows: list[dict] = []
    for item_key, item in zip(ITEM_KEYS, CHECKLIST_ITEMS):
        rows.append(
            {
                "item_key": item_key,
                "vehicle_id": None,
                "category": item["category"],
                "beginner_prompt": item["beginner"],
                "everyday_prompt": item["everyday"],
                "enthusiast_prompt": item["enthusiast"],
                "reference_media_url": None,
                "weight": item["weight"],
                "is_dealbreaker": item["is_dealbreaker"],
                "base_repair_cost_ngn": item["base_repair"],
            }
        )
    return rows
