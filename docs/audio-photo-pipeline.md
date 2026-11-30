# Audio and Photo Pipeline — Research and Plan

Date: 2026-11-28

## 1. Findings from your repositories

### PrivBox — Video Transcript (`api/lib/video_transcript.py`)

| Aspect | What it does |
|---|---|
| Decode | `ffmpeg -vn -acodec pcm_s16le -ar 16000 -ac 1` → mono 16 kHz WAV |
| Model | `openai-whisper`, lazy import, sizes tiny → large, `base` default |
| Output | `text`, detected `language`, `segments[]` with start/end, optional `.txt` |
| Privacy | Fully local; weights cached after first download |

**Verdict:** excellent pattern for **decoding and segment timestamps**, but Whisper is speech ASR.
On engine noise it returns empty or hallucinated text. It cannot tell you "rod knock at 8 Hz".
Its real value for CheckMoto is transcribing the seller's walkaround video or voice note —
"the AC stopped working last year" — not the engine bay clip.

### PrivBox — Gemini client (`api/lib/gemini_client.py`)

- Talks to the REST `v1beta` API with `httpx`, so no SDK version churn.
- Rotates across multiple keys, starting at a different key each call.
- Falls over on 401/403/404/429/5xx and on "quota"/"api key" 400s.
- Falls back across a model list (`gemini-3.8-flash` → `3.5-flash` → `3.1-flash-lite`).
- Requests JSON with `responseSchema` and repairs fenced or newline-broken JSON.
- `validate_keys()` checks keys against the models endpoint without spending tokens.

**Verdict:** the most directly reusable piece. CheckMoto should adopt the key rotation and
model fallback before launch, especially on the free tier. Two changes when porting:
strip the `gemini-2.5` `thinkingConfig` special case if we move to 3.x, and keep the
JSON schema aligned with `AIAssessment`.

### faceswap-extension (`server.py`, `roop/`, `gfpgan/`, `web/`)

- FastAPI server with `POST /swap-face`, `POST /set-source`, and `WS /live-swap`.
- **ONNX Runtime + InsightFace** for detection/inference; OpenCV for frames.
- Optional GFPGAN post-processing; virtual-camera output for OBS.
- Browser extension (MV3) calls `localhost`; no cloud upload.
- PrivBox starts/stops the server and streams its logs.

**Verdict:** this is the "local inference server" pattern, and it transfers well:

1. **WebSocket live frame/tile streaming** → CheckMoto can stream a live engine-bay mic
   level meter and a repeating knock indicator, not just a 15-second upload.
2. **ONNX Runtime** → the right runtime for a small knock classifier or a warning-light
   detector, on the phone via `onnxruntime-web` or on the server.
3. **OpenCV pre-processing** → dashboard cluster cropping, exposure normalisation, and
   lit-icon detection before Gemini.
4. **Health + start/stop + logs** → exactly how the CheckMoto local analysis worker should
   be supervised in development.

### PrivBox — other reusable pieces

- `media_forge.py`: ffmpeg wrappers (compress, trim, convert, extract audio). Use these
  to standardise the 15-second clip before analysis.
- `api/index.py` middleware: 500 MB payload cap and per-IP rate limiting. Worth copying
  for the upload endpoint.

## 2. What was implemented now

| Piece | File | Notes |
|---|---|---|
| Audio decode (no system ffmpeg) | `app/audio_analysis.py` | PyAV bundles FFmpeg; `.m4a`, `.wav`, `.mp4` all work |
| Knock/rumble scoring | `app/audio_analysis.py` | Onset rate in 2–8 kHz, crest factor, rumble ratio → 0–100 → severity band |
| Photo normalisation | `app/photo_prep.py` | EXIF rotate, 1600 px long edge, JPEG q85, metadata stripped |
| Grade integration | `app/service.py` | Local audio severity and Gemini severity combined by taking the higher band |
| Tests | `tests/test_audio.py`, `tests/test_api.py` | Synthetic clean vs knock clip; upload path end to end |

Local analysis results on synthetic clips:

| Clip | Severity | Score | Onsets/s |
|---|---|---|---|
| Clean 60 Hz idle + noise | none | 0.0 | 0 |
| Same + 3 kHz burst at 8 Hz | severe | 72.1 | 8.0 |

This is a heuristic v0. It says "something is knocking repeatedly", not which component.

## 3. Recommended stack, by stage

### Audio — engine condition

| Stage | Option | Why | Cost / licence |
|---|---|---|---|
| v0 (now) | Deterministic spectral + transient features | Offline, instant, explainable, no model download | Done |
| v1 | **YAMNet** (AudioSet) | Pretrained 521-class tagger; has engine and knock-adjacent classes; runs in Python and via tfjs | Apache-2.0 |
| v1 alt | **LAION-CLAP** zero-shot | Match free-text prompts ("rod knock", "belt squeal", "exhaust leak") with no training data | Apache-2.0 / MIT code |
| v1 alt | **PANNs** (CNN14) | Strong AudioSet tagging backbone; embeddings double as features for a small classifier | MIT |
| v2 | Fine-tuned classifier on PANNs/YAMNet embeddings | Needs 200–500 labelled Nigerian clips; highest accuracy | Own data |
| Datasets | VISC8 (5,980 engine clips), ESC-50 (engine class), MIMII (machine anomalies), FSD50K, AudioSet | Priors and negative examples | Research licences; check each |

Recommendation: ship v0 now, add YAMNet as a second opinion in v1, and only fine-tune
after collecting real clips during Week 4 field testing. CLAP is the fastest route to
zero-shot phrases, but it is a ~2 GB model and belongs on the server, not the phone.

### Audio — speech (seller notes, walkaround video)

| Tool | Role |
|---|---|
| **faster-whisper** | Best CPU/GPU throughput (CTranslate2, int8); batch transcription |
| **whisper.cpp** | No-Python, C++/WASM; good for an offline desktop helper or edge box |
| **WhisperX** | Word-level timestamps and speaker diarization when it matters |
| **Groq Whisper API** | Free-tier speed when online; already in the plan as Layer 3 |

PrivBox already proves the local Whisper path. For CheckMoto, reuse its decode helper and
run **faster-whisper** instead of `openai-whisper` for speed.

### Photos — dashboard and body

| Job | Option | Notes |
|---|---|---|
| Primary understanding | Gemini vision (wired) | Reads warning lights, taped-over icons, odometer, VIN plate |
| Warning-light detection | **Ultralytics YOLO11** + Roboflow Universe dashboard datasets | Needs a small labelled set; 200–400 images is enough for 8–12 icons |
| Lit-icon heuristics (no model) | OpenCV: crop cluster, HSV threshold amber/red, contour + circularity | Fast fallback for "is the check-engine light on?" |
| Odometer / VIN OCR | **PaddleOCR** or Tesseract | PaddleOCR is stronger on low-contrast LCD digits |
| Pre-processing | Pillow (done) | Rotate, downscale, strip GPS/device metadata |

Recommendation: keep Gemini as the primary reader, add the OpenCV lit-icon check as an
offline fallback, and train YOLO only if field tests show Gemini missing taped-over lamps.

## 4. Architecture fit

```
Phone (PWA)                     Server (FastAPI)                 Models
-----------                     -----------------                ------
15s audio  ──upload──────────▶  audio_analysis.py (PyAV+numpy)   v0: none
                                └─ optional YAMNet/CLAP  ───────▶  v1: ONNX/TF
dashboard  ──upload──────────▶  photo_prep.py (Pillow)
                                └─ Gemini 2.5/3.x vision ───────▶  cloud
checklist  ──JSON────────────▶  grading_engine.py (pure Python)
```

The photo and audio paths report severity bands; the grading engine stays pure and
deterministic. That keeps the offline TypeScript scorer in sync (it uses the same bands)
and means model swaps never change the grading maths.

## 5. Actions for the next iteration

1. Port PrivBox's key rotation and model fallback into `app/ai.py`; add `validate_keys`.
2. Add YAMNet as an optional second audio opinion behind a settings flag.
3. Add an OpenCV lit-icon check for dashboard photos (offline fallback).
4. Wire a 15-second cap and 500 MB payload limit on uploads.
5. When field clips exist, export embeddings and train a small knock classifier.
