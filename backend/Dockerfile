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

# Node.js runtime version used for the JS/TS OXC AST parser worker.
# Pinned for reproducible image builds; override with --build-arg.
ARG NODE_VERSION=v26.14.0
# rolldown version providing dist/parse-ast-index.mjs (matches frontend toolchain).
ARG ROLLDOWN_VERSION=1.3.4

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    ENVIRONMENT=production \
    DATA_DIR=/app/data \
    ARTIFACTS_DIR=/app/artifacts \
    STORAGE_DIR=/app/storage \
    TS_PARSER_MODULE_PATH=/opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs

# Install git (feature extraction), Node.js (JS/TS AST parser runtime), and the
# pinned rolldown OXC parser module for the TypeScript/JavaScript structural parser.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl xz-utils ca-certificates libatomic1 \
    && curl -fsSL "https://nodejs.org/dist/${NODE_VERSION}/node-${NODE_VERSION}-linux-x64.tar.xz" \
       -o /tmp/node.tar.xz \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 \
    && rm -f /tmp/node.tar.xz \
    && node --version \
    && npm --version \
    && npm install --prefix /opt/ts-parser "rolldown@${ROLLDOWN_VERSION}" \
       --no-audit --no-fund --loglevel=error \
    && test -f /opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs \
    && apt-get purge -y curl xz-utils \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid appuser --shell /usr/sbin/nologin --create-home appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app/ ./app/
COPY ml/ ./ml/
# Full storage package (history_store, repository_registry, experimental_registry)
# is required by the repositories and experimental API routers.
COPY storage/ ./storage/
COPY artifacts/ ./artifacts/

RUN mkdir -p /app/data/raw /app/data/processed /app/data/manifests /app/data/repositories \
    /app/data/evaluation /app/artifacts/models /app/storage \
    && chown -R appuser:appuser /app /opt/ts-parser \
    && git config --system --add safe.directory '*'

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=4)" || exit 1

# Single worker intentionally used with local JSONL persistence (AnalysisHistoryStore);
# swap AnalysisHistoryStore for PostgreSQL/Redis before running --workers > 1.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
