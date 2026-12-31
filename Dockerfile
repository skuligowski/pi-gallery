# Build: docker build -t pi-gallery .

# 1. The UI. Runs on the build machine's own platform: the built files work anywhere.
FROM --platform=$BUILDPLATFORM node:22.23.5-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. The backend and its dependencies, installed into /app/.venv.
FROM python:3.14.10-slim-trixie AS backend
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/app ./app
COPY backend/db ./db
COPY backend/indexer ./indexer
COPY backend/library ./library
COPY backend/taskqueue ./taskqueue
COPY backend/main.py ./main.py
COPY backend/media ./media
RUN uv sync --locked --no-dev --no-editable

# 3. The image that runs: no uv, no Node, no build tools.
FROM python:3.14.10-slim-trixie
RUN apt-get update \
  && apt-get install -y --no-install-recommends ffmpeg \
  && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=backend /app/.venv ./.venv
COPY --from=ui /ui/dist ./ui
ENV PI_GALLERY_UI_DIR=/app/ui
EXPOSE 8000
ENTRYPOINT ["/app/.venv/bin/pi-gallery"]
CMD ["web"]
