# Trace

Turn corporate norms into OPA Rego policies, with every rule traced back to the clause it implements.

Work in progress. Licensed under Apache-2.0.

## Development

Backend (Python 3.12, [uv](https://docs.astral.sh/uv/)):

```bash
uv sync --extra api
uv run uvicorn alquist_trace.api:app --port 8000   # API at /api, docs at /docs
uv run python -m pytest                            # tests, no network
```

Web app (Node 22, pnpm), in a second terminal:

```bash
cd web
pnpm install
pnpm dev        # http://localhost:5173, proxies /api to :8000
pnpm test       # Vitest
```

`pnpm build` writes `web/dist`, which the backend then serves from its own origin.
Model access is configured by environment variables; see `.env.example`.
