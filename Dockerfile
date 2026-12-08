FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CHECKMOTO_ENV=production \
    CHECKMOTO_UPLOAD_DIR=/data/uploads

WORKDIR /app

# PyAV wheels bundle FFmpeg, so no system codecs are needed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY shared ./shared

RUN mkdir -p /data/uploads /app/models \
    && python -m app.yamnet --fetch \
    && python -c "import onnxruntime; onnxruntime.InferenceSession('/app/models/yamnet.onnx', providers=['CPUExecutionProvider'])" \
    && python -c "from app.audio_analysis import _load_ofure_lr; model, error = _load_ofure_lr(); assert model is not None, error"

EXPOSE 8000

# On startup the app creates the schema and seeds the 25 vehicles if the database is empty.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
