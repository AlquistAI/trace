# Trace

Turns corporate norms into OPA Rego policies whose rules cite the norm text they implement. Domain vocabulary: `GLOSSARY.md`.

## Layout

- `src/alquist_trace/`: the Python package. `pipeline/` runs the stages of `config/pipeline.yaml` as a graph on a run
  folder; `steps/` are the stages (load, retrieve, generate, verify); `packs.py` reads norm packs in the NormRego
  format; `retrieval.py` is the hybrid search over the norm documents; `prompt.py` builds the prompt, which includes
  the Rego v1 reference card `rego_reference.md`; `opa.py` runs OPA (check, evaluate, a batch of cases);
  `evaluate.py` scores runs on the hidden tests of their pack (`trace eval`) with `check_cases`, the one check of a
  policy on cases, which `feedback.py` uses on the public examples between turns and the verify stage after them;
  `providers/` are the LLM providers;
  `citations/` is the quote matcher and the citation check of a policy;
  `api/` is the FastAPI backend; `cli.py` is the `trace` command.
- `packs/`: bundled norm packs (fictional). Hidden files of a task (`reference.rego`, `tests.json`) never reach a run.
- `tests/`: pytest, no network. `web/`: React + Vite review app, Vitest tests next to the components.
- `examples/t1_loan_answer.md`: the answer the README quick start feeds through `LLM_PROVIDER=file` (no API key);
  `tests/test_docs.py` keeps it, `docker-compose.yml` and the README's configuration reference (every environment
  variable the code reads, also in `.env.example`) in step with the code.

## Commands

```bash
scripts/fetch_opa.sh                       # once: the pinned OPA into .tools/ (tests that need OPA skip without it)
uv run trace run packs/demo_equipment_harbourlight t1_loan --dry-run   # a run; --dry-run calls no model
uv run --extra api python -m pytest        # Python tests
uv run ruff check src tests && uv run ruff format --check src tests
scripts/check_leaks.sh                     # home paths; internal names too with LEAK_PATTERNS (a CI secret)
cd web && pnpm test && pnpm exec tsc -b    # web tests (two workers) and type check
docker compose up --build                  # the whole app on :8000 (built web + API + OPA)
```

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues of `AlquistAI/trace`, managed with `gh`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
