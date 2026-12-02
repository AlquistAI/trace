# Trace

Turns corporate norms into OPA Rego policies whose rules cite the norm text they implement. Domain vocabulary: `GLOSSARY.md`.

## Layout

- `src/alquist_trace/`: the Python package. `pipeline/` runs the stages of `config/pipeline.yaml` as a graph on a run
  folder; `providers/` are the LLM providers; `citations/` is the quote matcher; `api/` is the FastAPI backend.
- `tests/`: pytest, no network. `web/`: React + Vite review app, Vitest tests next to the components.

## Commands

```bash
uv run python -m pytest                    # Python tests
uv run ruff check src tests && uv run ruff format --check src tests
cd web && pnpm test && pnpm exec tsc -b    # web tests and type check
```

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues of `AlquistAI/trace`, managed with `gh`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
