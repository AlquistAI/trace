# Contributing

Thanks for helping. Bugs and ideas go to GitHub Issues; changes come as pull requests against `main`.

## Setup and checks

```bash
scripts/fetch_opa.sh && uv sync --extra api && pnpm --dir web install
```

Before you open a pull request, make sure these pass:

```bash
uv run --extra api python -m pytest                  # Python tests (tests that need OPA skip without it)
uv run ruff check src tests && uv run ruff format --check src tests
cd web && pnpm test && pnpm exec tsc -b              # web tests and type check
pnpm --dir web build                                 # web/dist, which the backend then serves at :8000
```

## Project structure

```
src/alquist_trace/
  cli.py              the trace command
  pipeline/           runs the stages of config/pipeline.yaml on a run folder
  steps/              the stages: load, retrieve, generate, verify
  packs.py            norm packs and tasks (see docs/norm-packs.md)
  retrieval.py        hybrid search (embeddings + BM25) over the norm documents
  prompt.py           the prompt, with the Rego v1 reference card rego_reference.md
  feedback.py         the check of an answer between turns (opa check, package, public examples)
  citations/          the quote matcher and the citation check of a policy
  evaluate.py         trace eval: hidden tests and citation validity
  providers/          the LLM providers
  api/                the FastAPI backend
web/                  the React + Vite review web
packs/                the bundled, fictional demo norm pack
examples/             a ready-made answer for the quick start
scripts/fetch_opa.sh  downloads the pinned OPA binary
tests/                pytest, no network
```

## Guidelines

- Tests check behaviour at public seams: a run folder produced from a norm pack and a task (with a scripted fake
  model and real OPA), the HTTP API, and what the review web shows. Tests make no network calls and need no API key.
- Use the domain words of `GLOSSARY.md` in code and docs; reviews also check the rules in `CODING_STANDARDS.md`.
- `TRACE_DOCKER_TESTS=1` also runs the test that validates `docker-compose.yml` (needs Docker).
- A new environment variable goes into the [configuration reference](docs/configuration.md) and into
  `.env.example`; a test checks both.
- Norm packs in this repository are fictional. Do not add real organisations' norms, credentials or internal hosts.
- A new LLM provider is one class plus one line in `src/alquist_trace/providers/__init__.py` (see
  [Connecting your LLM](docs/llm.md#your-own-provider)).

By contributing you agree that your contribution is licensed under the Apache License 2.0 (see `LICENSE`).
