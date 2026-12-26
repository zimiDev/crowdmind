FROM node:22-bookworm-slim AS frontend
WORKDIR /src
COPY frontend/package*.json ./frontend/
RUN npm ci --prefix frontend
COPY frontend ./frontend
COPY locales ./locales
RUN npm run build --prefix frontend

FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 FLASK_HOST=0.0.0.0 FLASK_PORT=3000
COPY backend/requirements*.txt ./backend/
RUN uv venv /app/backend/.venv \
    && uv pip install --python /app/backend/.venv/bin/python torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu \
    && uv pip install --python /app/backend/.venv/bin/python -r backend/requirements.txt -r backend/requirements-prod.txt
COPY backend ./backend
COPY --from=frontend /src/frontend/dist ./frontend/dist
RUN useradd -m -u 10001 socimorrow && mkdir -p backend/uploads backend/logs && chown -R socimorrow:socimorrow backend/uploads backend/logs
USER socimorrow
WORKDIR /app/backend
EXPOSE 3000
CMD ["/app/backend/.venv/bin/python", "serve.py"]
