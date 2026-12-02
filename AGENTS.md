# Trace

Turns corporate norms into OPA Rego policies whose rules cite the norm text they implement. Domain vocabulary: `GLOSSARY.md`.

## Layout

- `src/alquist_trace/`: the Python package; `steps/` are the pipeline stages of `config/pipeline.yaml`
  (load, retrieve, generate, verify), `api/` the FastAPI backend, `cli.py` the `trace` command.
- `evaluate.check_cases` is the one check of a policy on cases: the feedback loop, the verify stage and `trace eval`
  all go through it.
- `packs/`: bundled norm packs (fictional). Hidden files of a task (`reference.rego`, `tests.json`) never reach a run.
- `tests/test_docs.py` keeps the README configuration reference, `.env.example`, `docker-compose.yml` and
  `examples/t1_loan_answer.md` in step with the code.
- Review rules: `CODING_STANDARDS.md`.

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
