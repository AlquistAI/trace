# The whole app in one image: the built web client served by the API, with OPA. See docker-compose.yml.

FROM node:22-slim AS web
WORKDIR /web
RUN corepack enable
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/ ./
RUN pnpm build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/fetch_opa.sh scripts/
RUN scripts/fetch_opa.sh
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --frozen --no-dev --extra api
COPY packs/ packs/
COPY examples/ examples/
COPY --from=web /web/dist web/dist
ENV TRACE_STORAGE=/data/runs
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "alquist_trace.api:app", "--host", "0.0.0.0", "--port", "8000"]
