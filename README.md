# Trace

Trace turns written corporate norms into [OPA](https://www.openpolicyagent.org/) Rego policies in which every
rule cites the clause it implements. It retrieves the relevant clauses of a **norm pack**, has an LLM write a
policy that OPA checks over up to four turns, and verifies each citation against the norm text. A review web shows
the policy next to the cited lines.

![The pipeline: a norm pack and task are loaded, the relevant clauses retrieved, the LLM writes a cited policy in up to four turns checked by OPA, each citation is verified, and the result is reviewed in the web; trace eval optionally scores it on hidden tests](docs/img/pipeline.svg)

![The review screen: the policy with clickable citations on the left, the cited lines of the norm document highlighted on the right](docs/review-screen.png)

## Results

One run over an external benchmark of **105 tasks** in 21 norm packs, scored on hidden tests the model never sees
(`gpt-6.1-terra`, default settings):

| Solved | Valid citations | First turn | Cost | Time per task |
|---|---|---|---|---|
| **103 / 105 (98 %)** | **98 %** of cited rules | 95 of 105 tasks | **≈ 3 USD** in total | median **55 s** |

Details, the two misses and caveats: [`docs/results.md`](docs/results.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/) and, for the web, Node 22 with [pnpm](https://pnpm.io/). No API key: the
`file` provider returns a ready-made answer for the bundled demo norm pack.

```bash
git clone https://github.com/AlquistAI/trace.git && cd trace
scripts/fetch_opa.sh                                         # the pinned OPA into .tools/opa
LLM_PROVIDER=file LLM_ANSWER_FILE=examples/t1_loan_answer.md \
  uv run --extra api uvicorn alquist_trace.api:app --port 8000
pnpm --dir web install && pnpm --dir web dev                 # second terminal: http://localhost:5173
```

Open http://localhost:5173, pick **Equipment loan and return norms**, task **Equipment loan check**, and start the
run. Click a citation to jump to its lines: the example answer has one repaired citation and one invalid one,
listed as a warning.

From the command line: `uv run trace run packs/demo_equipment_harbourlight t1_loan --dry-run` writes the prompt
without calling a model.

## Your model, your norm packs

Point Trace at any OpenAI-compatible server (vLLM, a router, a hosted API), run every task of a folder of norm packs,
then score the runs on their hidden tests:

```bash
scripts/fetch_opa.sh
export LLM_BASE_URL=http://localhost:8001/v1 LLM_MODEL=<served model name> TRACE_EMBEDDINGS=none
# export LLM_TIMEOUT=7200                     # raise it if one answer of your model takes longer than 30 min

for t in /path/to/packs/*/tasks/*/; do        # one run per task; the run folders land in runs/
  pack=$(dirname "$(dirname "$t")"); uv run trace run "$pack" "$(basename "$t")"
done
uv run trace eval runs/ --packs /path/to/packs   # solve rate and citation validity per task and overall
```

A norm pack is a folder with `pack.json`, `docs/` and `tasks/` ([format](docs/norm-packs.md)). Each run folder
keeps the prompt, every turn, the final `policy.rego` and its citation map (`citations.json`).

## Documentation

- [Connecting your LLM](docs/llm.md): OpenAI-compatible, Anthropic, a file, or your own provider.
- [Running Trace and reading the results](docs/usage.md): Docker, the CLI, the review web, the run folder, `trace eval`.
- [Citations](docs/citations.md): the syntax, the prompt snippet, valid, repaired and invalid citations.
- [Writing your own norm pack](docs/norm-packs.md): the folder layout, the task files, uploading a pack.
- [Configuration reference](docs/configuration.md): every environment variable.
- [Results](docs/results.md): the benchmark run in detail.
- [Contributing](CONTRIBUTING.md): setup, tests, project structure.
- [Glossary](GLOSSARY.md): norm pack, task, policy, rule, citation and the other terms.

## Licence

Apache-2.0, see [LICENSE](LICENSE).
