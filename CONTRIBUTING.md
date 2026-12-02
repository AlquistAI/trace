# Contributing

Thanks for helping. Bugs and ideas go to GitHub Issues; changes come as pull requests against `main`.

- Set up as in the README: `scripts/fetch_opa.sh`, `uv sync --extra api`, `pnpm --dir web install`.
- Before you open a pull request, make sure these pass:

  ```bash
  uv run --extra api python -m pytest
  uv run ruff check src tests && uv run ruff format --check src tests
  cd web && pnpm test && pnpm exec tsc -b
  ```

- Tests check behaviour at public seams: a run folder produced from a norm pack and a task (with a scripted fake
  model and real OPA), the HTTP API, and what the review web shows. Tests make no network calls and need no API key.
- Use the domain words of `GLOSSARY.md` (norm pack, norm document, task, policy, rule, citation) in code and docs.
- `TRACE_DOCKER_TESTS=1` also runs the test that validates `docker-compose.yml` (needs Docker).
- A new environment variable goes into the configuration reference in `README.md` and into `.env.example`; a test
  checks both.
- Norm packs in this repository are fictional. Do not add real organisations' norms, credentials or internal hosts.
- A new LLM provider is one class plus one line in `src/alquist_trace/providers/__init__.py` (see the README).

By contributing you agree that your contribution is licensed under the Apache License 2.0 (see `LICENSE`).
