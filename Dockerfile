# Builds the SPA, then a Python image that serves API + SPA, runs the bubblewrap sandbox and LibreOffice conversions.
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN apt-get update \
 && apt-get install -y --no-install-recommends bubblewrap ca-certificates curl git jq unzip \
    procps less wget zip tree file bc sqlite3 iputils-ping xz-utils bzip2 rsync \
    libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui fonts-dejavu fonts-liberation \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/pyproject.toml ./
RUN uv pip install --system --no-cache -r pyproject.toml
COPY backend/ ./
COPY --from=web /web/build /srv/static
ENV AUI_STATIC_DIR=/srv/static AUI_DATA_DIR=/data PYTHONUNBUFFERED=1
RUN useradd --uid 1000 --create-home app && mkdir -p /data && chown app:app /data
USER app
VOLUME /data
EXPOSE 8080
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8080 --proxy-headers"]
