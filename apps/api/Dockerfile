# syntax=docker/dockerfile:1
# Build context: repository root (see docker-compose.yml).
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first, so code changes do not reinstall them.
COPY apps/api/pyproject.toml apps/api/uv.lock apps/api/.python-version apps/api/README.md ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-install-project

COPY apps/api/src ./src
COPY apps/api/alembic ./alembic
COPY apps/api/alembic.ini ./
COPY tenants ./tenants
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen

RUN useradd --create-home --uid 10001 cleo
USER cleo

EXPOSE 8000
# Single instance: migrating and seeding the demo data at startup is acceptable (both idempotent).
CMD ["sh", "-c", "alembic upgrade head && python -m cleo.infrastructure.seed && exec uvicorn cleo.api.app:app --host 0.0.0.0 --port 8000 --timeout-graceful-shutdown 5"]
