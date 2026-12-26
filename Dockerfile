# Supported platform: linux/amd64 only. camel-ai pins psutil<6, and psutil 5.9.8 ships
# no aarch64 Linux wheel, so arm64 would need a compiler toolchain and is not tested.
FROM node:22-bookworm-slim AS frontend
WORKDIR /src
COPY frontend/package*.json ./frontend/
RUN npm ci --prefix frontend
COPY frontend ./frontend
COPY locales ./locales
RUN npm run build --prefix frontend

FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1 FLASK_HOST=0.0.0.0 FLASK_PORT=3000 \
    UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy \
    HF_HOME=/app/backend/.cache/huggingface
# Dependencies come from uv.lock (CPU-only torch on Linux); cached until the lock changes.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
# The app runs from source (python serve.py), so the project itself is not installed.
COPY backend ./
# The backend loads the shared language registry and translations from /app/locales.
COPY locales /app/locales
COPY --from=frontend /src/frontend/dist /app/frontend/dist
RUN useradd -m -u 10001 socimorrow \
    && mkdir -p uploads logs log .cache/huggingface \
    && chown -R socimorrow:socimorrow uploads logs log .cache
USER socimorrow
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=3)"]
CMD ["/app/backend/.venv/bin/python", "serve.py"]
