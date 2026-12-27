# Imagen única para producción (Render): FastAPI sirve la API en /api y el frontend en /.
# Para desarrollo con servicios separados, usa docker-compose.yml.

# ---------- 1. Build del frontend ----------
FROM node:22-alpine AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# URL vacía = peticiones relativas a la misma web que sirve el frontend.
ENV VITE_API_URL=""
RUN npm run build

# ---------- 2. Backend ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ANONYMIZED_TELEMETRY=False \
    PORT=8000 \
    STATIC_DIR=/app/static \
    CHROMA_PATH=/data/chroma_db \
    STORAGE_PATH=/data/pdfs

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/*.py ./
COPY --from=frontend /app/dist ./static

RUN useradd --create-home --uid 1000 app && mkdir -p /data && chown -R app:app /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health', timeout=4)"

# Render asigna $PORT; en local se usa 8000.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
