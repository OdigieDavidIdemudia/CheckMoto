# Reference Matching — Correct vs Faulty, Stored as Fingerprints

Date: 2026-11-28
Status: proposal for discussion

## 1. The idea, stated precisely

We do not need to store the reference photo or sound itself. We need three things:

1. **A fixed extractor** — a function that turns any input into a vector of numbers.
2. **Reference vectors** — the extractor's output for known-good and known-bad examples.
3. **A decision rule** — a distance/similarity threshold that maps "how close is this to good vs bad" to a severity band.

That is what "converting the data into mathematical functions" means in practice. The
vector is a fingerprint: a few kilobytes per reference instead of megabytes of media.

```
clip  ──▶ extract() ──▶ [0.12, -0.44, ... 1024 numbers] ──▶ compare to references ──▶ severity
```

The same extractor must run at ingest time and at check time, with the same
preprocessing. Version both together, or old references silently stop matching.

## 2. What each modality can actually support

### Audio (engine bay)

| Representation | Size | Good for | Weak at |
|---|---|---|---|
| Handcrafted (RMS, crest, onset rate, MFCC mean/std, spectral flux) | ~40 floats | Rhythmic knocks, rumble, level problems | Distinguishing component causes |
| YAMNet (AudioSet) | 1024 floats | Engine, vehicle, machinery, knock-adjacent classes | Fine-grained fault types |
| PANNs CNN14 | 2048 floats | Strong general audio tagging; good backbone | Needs fine-tuning for car faults |
| LAION-CLAP | 512 floats | Zero-shot text prompts ("rod knock") | ~2 GB model; server only |

**Do not store one average vector per class.** Idle sounds vary by model, temperature,
phone mic, and distance. Store **5–20 prototypes per class** (k-means centroids or all
reference vectors) and take the best match. On 15-second clips, also keep a
time-resolved profile (per-0.5s features) so a knock in one segment is not averaged away.

### Images (dashboard, engine bay, body)

| Representation | Size | Good for | Weak at |
|---|---|---|---|
| Global embedding (CLIP / DINOv2) | 512–1024 floats | Retrieval: "show me similar photos" | Judging a specific part's condition |
| Detector output (YOLO boxes + classes) | ~20 floats per icon | **Which warning lights are lit** | Parts with no trained class |
| Colour/shape features (HSV histograms, contours) | ~50 floats | Lit icon presence, rust/fluid colour patches | Lighting variation |
| Gemini structured read | JSON | Taped-over lamps, odometer, VIN, context | Offline, cost, latency |

For warning lights, the detector vector is far more reliable than an image embedding.
For "is this engine bay clean or leaking?", a global embedding is a weak signal; Gemini
plus a few local colour/texture features is better.

## 3. Storage math

Assume 18 checklist items, 25 models, 2 classes (good/bad), 8 references each:

- Audio: 18 × 25 × 2 × 8 = 7,200 vectors × 1,024 float32 × 4 B ≈ **29 MB**
- Images: same count × 768 × 4 B ≈ **22 MB**
- Prototypes and stats: negligible
- Metadata: a few MB

Even 100,000 references stay under 400 MB. Storage is not the problem; **curation and
labelling are.** Keep raw media (optional) in object storage keyed by SHA-256 for audit
and retraining. Embeddings alone cannot be retrained against a new model.

## 4. Where references come from

| Source | Content | Licence | Fit |
|---|---|---|---|
| **VISC8** (Zenodo 5606504) | 5,980 interior vehicle clips, 8 vehicle classes, 48 kHz | CC BY 4.0 | Normal idle/road noise priors, not faults |
| **ESC-50** | 2,000 environmental clips incl. engine | CC BY-NC 3.0 | Negative examples only (non-commercial clause) |
| **MIMII** | Industrial machine anomaly sounds | CC BY-SA 4.0 | Method validation, not cars |
| **FSD50K** | 51k clips, 200 AudioSet classes | Per-clip CC | Broad negatives, some engine/knock |
| **Vehicle dashboard indicators** (Kaggle) | 554 images, 29 indicator classes | Open Database | Warning-light classifier training |
| **Car Dashboard Icons FINAL** (Roboflow) | 199 images, 10 classes | Check dataset page | Small starter set |
| **car-warning-light-detection** (Hugging Face) | ResNet50, 68 classes, ONNX + PyTorch | Check model card | Pretrained detector baseline |
| **Own field captures** | Real Nigerian cars, phone mic/camera | Ours | The only source with true condition labels |

There is **no public "engine knock by model" dataset**. Knock sounds exist in foley and
sound-effect libraries, but they are not car-specific and mostly not licensed for this
use. Plan on recording our own: 20–50 clips per car during Week 4 field testing, split
good/bad by the mechanic's verdict.

Legal notes:
- Do not scrape Jiji/Carloaded listing photos into the reference store. Copyright and
  seller privacy both apply.
- CC BY requires attribution in the app's credits.
- ESC-50's NC clause may block commercial use; verify before bundling.
- Manufacturer press images need permission; prefer own captures.

## 5. Schema (Neon + pgvector)

Neon ships pgvector; enable with `CREATE EXTENSION IF NOT EXISTS vector;`.

```sql
create table reference_assets (
  id uuid primary key,
  checklist_template_id uuid not null references checklist_templates(id),
  vehicle_id uuid references vehicles(id),        -- null = universal
  kind text not null check (kind in ('audio','image')),
  label text not null check (label in ('good','bad')),
  fault_tag text,                                  -- 'timing_chain', 'oil_leak', ...
  source text not null,                            -- 'visc8', 'field_2026_12', ...
  licence text,
  sha256 text not null unique,
  media_url text,                                  -- optional raw media
  embedding vector(1024),
  features jsonb,                                  -- handcrafted stats
  embed_model text not null,                       -- 'yamnet-1.0' | 'panns-cnn14'
  preprocess_version int not null,
  quality real,                                    -- reviewer confidence 0..1
  created_at timestamptz default now()
);

create index on reference_assets using hnsw (embedding vector_cosine_ops);
```

Query at check time:

```sql
select label, 1 - (embedding <=> $1) as similarity
from reference_assets
where checklist_template_id = $2
  and embed_model = $3
  and preprocess_version = $4
order by embedding <=> $1
limit 5;
```

Decision rule per item: weighted vote of the top-k, with a minimum similarity and a
minimum margin between the best good and best bad match. Below the margin, return
`unsure` rather than guessing.

## 6. The risk to manage

A false **F** is the worst outcome: the buyer walks away from a good car, or accuses a
seller wrongly. Similarity matches must stay **advisory** until they are calibrated:

1. Keep the dealbreaker gate and Gemini as authoritative.
2. Use reference matching to *raise* attention, not to *lower* a grade.
3. Calibrate per item on a held-out set; track precision, recall and false-F rate.
4. Show the user which reference examples matched ("similar to a recorded rod knock"),
   so a wrong match is visible.

## 7. Phased plan

| Phase | Work | Model cost | Status |
|---|---|---|---|
| A | Schema, ingestion CLI, storage, block-weighted cosine kNN; audio uses v0 features | None | **Done** |
| B | Add YAMNet (audio) and CLIP/DINOv2 or a warning-light detector (images); re-embed | 16 MB audio, ~350 MB image | Audio done; images next |
| C | Per-model overrides where the universal item is not enough (M271 chain, CVT whine) | None | Later |
| D | Calibrate thresholds on field data; add a small fine-tuned classifier if needed | Training run | Later |

### Phase A implementation notes

- `app/references.py` holds both extractors, the matcher, and the CLI.
- Both fingerprints are 64 dims and L2-normalised. Similarity is **block-weighted
  cosine**, because the first version scored a knock clip at 0.99 against a clean clip:
  brief bursts vanish in an average spectrum.
  - Audio blocks: spectral shape (w1.0), burst fraction (w3.5), band variability (w1.0),
    global stats (w1.5).
  - Image blocks: hue histogram (w3.0), saturation/value (w1.0), brightness grid (w0.5),
    edges/colourfulness (w0.5).
- Measured on synthetic references: clean → none (margin −0.35), knock → severe
  (margin +0.35); red lamp set → none, blue lamp set → severe.
- Matching is exact brute force in numpy. 100k × 64 floats is milliseconds, so pgvector
  is deferred until the reference set or query volume demands it. The table already
  stores `embedding` as JSON, which works on SQLite and Postgres identically.
- Checklist items now carry stable `item_key` values (e.g. `engine_knock`) so references
  and evidence bind to semantics, not to database UUIDs.

### Phase B — YAMNet audio (done)

`app/yamnet.py` runs the `audiomagic/yamnet-onnx` export (Apache-2.0, 16 MB) through
onnxruntime. The mel frontend is inside the graph, so it takes a raw 16 kHz waveform and
returns per-frame AudioSet scores plus 1024-d embeddings; we mean-pool the embeddings and
L2-normalise.

| Check | Result |
|---|---|
| Synthetic clean vs knock | cosine 0.55–0.57 |
| Matching (clean → none, knock → severe) | margin ≈ 0.43 |
| 3-second clip on CPU | ~18 ms |
| Top labels | returned with each embedding (AudioSet names) |

Enable with `CHECKMOTO_EMBED_MODEL=yamnet`. References are filtered by `embed_model`, so
switching backends requires re-ingesting; the old v0 rows are simply ignored.

### Phase B — CLIP images (done)

`app/clip.py` runs Xenova's quantized ONNX export of OpenAI CLIP ViT-B/32 (MIT, 89 MB).
Images are resized to 224, centre-cropped, CLIP-normalised, and embedded to 512-d.
Enable with `CHECKMOTO_IMAGE_EMBED_MODEL=clip`.

| Check | Result |
|---|---|
| Different scenes (dark vs flood-red cluster) | cosine 0.858 → none / moderate |
| Same scene, only the lamp colour changed | cosine **0.933** → none / minor |
| One image on CPU | ~50 ms |

That second row is the measured proof of the limit: CLIP is scene-level. It ranks whole
photos against labelled good/bad examples (engine bay clean vs oily, interior worn vs
clean), but it cannot judge a single lamp. For lamps, a detector that reads *which icons
are lit* is the right tool, and Gemini remains the primary reader for taped-over bulbs.

### CLI

```powershell
# Label a folder and store fingerprints
python -m app.references ingest .\clips\knock --kind audio --label bad --item engine_knock --source field_2026_12

# Fingerprint one file and see the nearest references
python -m app.references match .\clip.m4a --kind audio --item engine_knock

# Count what is stored
python -m app.references stats
```

## 8. Decisions needed

1. Store raw media alongside embeddings, or embeddings only? (Recommend raw in object
   storage: needed for audit, retraining, and showing the user what matched.)
2. Start with universal references for 18 items, or per-model from day one? (Recommend
   universal first; per-model only where the field data demands it.)
3. Run embeddings server-side only, or on-device for offline checks? (Recommend
   server-side first; on-device YAMNet via tfjs later.)
4. Who labels "good vs bad"? A mechanic's verdict is the only trustworthy label.
