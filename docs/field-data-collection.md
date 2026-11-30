# Field Data Collection and Calibration

The matcher is only as good as its labelled examples. This guide is the protocol for
collecting them, importing them, and turning them into thresholds.

## Why this comes before more modelling

Every threshold in `app/references.py` (similarity floor 0.55, margin bands 0.02/0.08/0.15)
is currently uncalibrated on real Nigerian cars and real phone microphones. The synthetic
tests prove the plumbing, not the accuracy. A false **F** tells a buyer to walk away from a
good car, so we need measured precision and recall before the matcher influences a grade.

## What to collect

Per model in the Top 25, aim for:

| Item | Count | Notes |
|---|---|---|
| Engine audio, good | 10–15 | Idle + cold start, mechanic says no fault |
| Engine audio, bad | 10–15 | Confirmed knock, tick, whine, misfire |
| Dashboard cluster, good | 10–15 | Key ON, all lamps lit, no fault |
| Dashboard cluster, bad | 10–15 | Known lamp fault or taped-over bulb |
| Engine bay, good | 10 | Dry, clean |
| Engine bay, bad | 10 | Oil leak, coolant residue, rust |
| Undercarriage/body | optional | Flood rust, accident repair |

Absolute minimum to calibrate one item: **5 good + 5 bad**. Twenty per class gives usable
precision estimates.

## Consent (required)

Field recordings are of third-party cars. We record consent in the manifest, not just in
the app.

Ask the owner, in their own language if needed:

> "I am testing an inspection app. May I record 15 seconds of the engine and photograph
> the dashboard for our private test set? The recording is used only to check the app's
> accuracy, never published, and deleted after 90 days. Your plate and VIN will not be in
> the photos. You can say no and we will not record."

Record `consent=yes` only when the owner agreed. `consent=no` rows are skipped by the
importer. Do not photograph number plates, VIN plates, or faces. Strip GPS by re-saving
photos (the app's normaliser does this; manual imports should too).

## Audio protocol

- 15 seconds, phone 30–50 cm from the bonnet, slightly off to one side.
- Cold start first: record from key-on through the first 15 seconds.
- Then idle after warm-up, then a gentle rev to 2,000 rpm and back.
- No talking, no wind, phone on a stable surface or held still.
- Name files `{model}-{year}-{condition}-{tag}-{index}.m4a`, e.g.
  `camry-2015-cold-rodknock-01.m4a`.

## Photo protocol

- Cluster: key to ON, engine off, all lamps visible, no flash reflection, fill the frame.
- Bay: bonnet open, daylight or torch, shoot the valve cover, then the sump area.
- Body: sills, strut towers, spare-wheel well (flood checks).
- Name files `{model}-{year}-{part}-{condition}-{index}.jpg`, e.g.
  `camry-2015-cluster-good-02.jpg`.

## Folder layout

```
field/
  2026-12-camry-ikeja/
    manifest.csv
    cases.csv
    audio/
      camry-2015-cold-rodknock-01.m4a
      ...
    images/
      camry-2015-cluster-good-01.jpg
      ...
```

Generate a template:

```powershell
python -m app.fielddata template --out field/2026-12-camry-ikeja/manifest.csv
```

## Manifest

| Column | Required | Meaning |
|---|---|---|
| `file` | yes | Path relative to the manifest |
| `kind` | yes | `audio` or `image` |
| `item_key` | yes | Checklist key, e.g. `engine_knock`, `dashboard_lights` |
| `label` | yes | `good` or `bad` |
| `source` | yes | Batch id, e.g. `field_2026_12` |
| `consent` | yes | `yes/true/1`; anything else is skipped |
| `vehicle` | no | Vehicle UUID from `vehicles` (blank = universal) |
| `fault_tag` | no | e.g. `rod_knock`, `timing_chain`, `oil_leak` |
| `licence` | no | Internal or third-party licence note |
| `captured_by` / `captured_at` / `notes` | no | Provenance |

## Import and check

```powershell
# See what would happen first
python -m app.fielddata import field/2026-12-camry-ikeja/manifest.csv --dry-run

# Import (duplicates by SHA-256 are skipped automatically)
python -m app.fielddata import field/2026-12-camry-ikeja/manifest.csv

# Coverage, including items with nothing collected yet
python -m app.fielddata coverage --min 5 --all
```

Use the YAMNet and CLIP backends for real media:

```powershell
$env:CHECKMOTO_EMBED_MODEL="yamnet"
$env:CHECKMOTO_IMAGE_EMBED_MODEL="clip"
```

Re-ingest after changing backends; references are tagged with the model that produced them.

## Calibrate

`cases.csv` is a held-out set that is **not** in the manifest:

```csv
file,kind,item_key,expected
audio/camry-2016-cold-clean-07.m4a,audio,engine_knock,good
audio/corolla-2014-cold-knock-03.m4a,audio,engine_knock,bad
```

```powershell
python -m app.fielddata calibrate field/2026-12-camry-ikeja/cases.csv --max-fpr 0.05
```

Output:

```
cases 40 | suggested threshold 0.09 | precision 0.91 recall 0.84 FPR 0.03 F1 0.87
file,expected,margin,flagged_at_suggested
...
```

The script sweeps margins from 0.02 to 0.30 and picks the best F1 that respects the
false-positive ceiling. Precision is the priority: a false F is worse than a missed fault,
because the checklist still catches most mechanical problems.

Only after a calibrated threshold exists should `Evidence` be wired into the grading API.
Until then the matcher stays advisory.

## Housekeeping

- Keep the raw batch archived outside the repo; `models/`, `uploads/` and `field/` are
  git-ignored.
- Record the batch id in `source` so a bad batch can be traced and removed.
- Re-run coverage after each batch; a model with good coverage only for `engine_knock`
  cannot support price claims for its transmission items.
