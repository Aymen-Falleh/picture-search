FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.3 /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
# The cache keeps finished downloads, so a retry after a network drop continues from there.
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_LINK_MODE=copy UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=2 \
    uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY --from=web /web/dist ./static
ENV DATA_DIR=/data PHOTOS_DIR=/photos STATIC_DIR=/app/static HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
USER 1000:1000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
