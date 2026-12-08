# Multi-stage production Dockerfile for CodeChange Intelligence FastAPI backend
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    ENVIRONMENT=production \
    DATA_DIR=/app/data \
    ARTIFACTS_DIR=/app/artifacts \
    STORAGE_DIR=/app/storage

# Install minimal runtime git client for online point-in-time feature extraction (non-root compatible)
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid appuser --shell /usr/sbin/nologin --create-home appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app/ ./app/
COPY ml/ ./ml/
COPY storage/__init__.py ./storage/__init__.py
COPY storage/history_store.py ./storage/history_store.py
COPY artifacts/ ./artifacts/

RUN mkdir -p /app/data/raw /app/data/processed /app/data/manifests /app/artifacts/models /app/storage \
    && chown -R appuser:appuser /app \
    && git config --system --add safe.directory '*'

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=4)" || exit 1

# Single worker intentionally used with local JSONL persistence (AnalysisHistoryStore);
# swap AnalysisHistoryStore for PostgreSQL/Redis before running --workers > 1.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
