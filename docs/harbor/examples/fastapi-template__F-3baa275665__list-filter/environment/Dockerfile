# Agent environment for ForgeBench task fastapi-template__F-3baa275665__list-filter (generated; see README.md).
# Dependency recipe validated by ForgeBench, base images pinned by digest:
FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
COPY --from=ghcr.io/astral-sh/uv:0.9.7@sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142 /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH=/opt/venv/bin:$PATH
WORKDIR /deps
COPY deps/ .
RUN uv sync --frozen --no-install-workspace --package app && rm -rf /deps /root/.cache/uv

# Task layer: the repository at the starting commit, owned by a non-root user.
RUN useradd --create-home --shell /bin/bash agent && install -d -o agent -g agent /app
ENV CI=1 DATABASE_URL=postgresql://postgres:forgebench@db:5432/app FASTAPI_ENV=development PYTHONPATH=/app/backend
WORKDIR /app
COPY --chown=agent:agent app/ /app/
