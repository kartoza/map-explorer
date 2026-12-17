# Build context is the repository root:
#   docker build -f docker/Dockerfile -t ghcr.io/kartoza/map-explorer:local .

FROM node:22-bookworm-slim AS frontend
WORKDIR /src
COPY package.json package-lock.json ./
COPY packages/map-explorer/package.json packages/map-explorer/package.json
COPY apps/standalone/frontend/package.json apps/standalone/frontend/package.json
RUN npm ci
COPY packages packages
COPY apps/standalone/frontend apps/standalone/frontend
RUN npm run build --workspace @kartoza/map-explorer \
 && npm run build --workspace @kartoza/map-explorer-standalone

FROM python:3.12-slim-bookworm AS runtime
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/backend/.venv/bin:$PATH" \
    MAP_EXPLORER_FRONTEND_DIR=/app/frontend/dist

WORKDIR /app/backend
COPY apps/standalone/backend/pyproject.toml apps/standalone/backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY apps/standalone/backend/ ./
COPY --from=frontend /src/apps/standalone/frontend/dist /app/frontend/dist
COPY docker/entrypoint.sh /app/entrypoint.sh

# The key below only lets collectstatic start. It is not kept in the image environment.
RUN SECRET_KEY=build-only-not-a-secret python manage.py collectstatic --noinput \
 && chmod +x /app/entrypoint.sh \
 && useradd --system --uid 10001 --home-dir /app app \
 && chown -R app:app /app/backend/staticfiles

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/app/entrypoint.sh"]
