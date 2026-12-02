# Trace

Trace turns written corporate norms into [OPA](https://www.openpolicyagent.org/) Rego policies in which every
rule cites the clause it implements. You give it a **norm pack** (a few Markdown documents: policies, definitions,
amendments) and a **task** (a statement, an input schema, public examples and the expected rules). Trace retrieves
the relevant clauses, asks an LLM for a policy, and checks the answer with `opa check`, the expected package and the
public examples, sending failures back to the model for up to four turns. Then it verifies each citation against
the norm text. In the review web you see the policy next to the numbered norm documents. A click on a citation
opens and highlights the cited lines. You can edit the policy, re-verify it and download it.

![The pipeline: a norm pack and task are loaded, the relevant clauses retrieved, the LLM writes a cited policy in up to four turns checked by OPA, each citation is verified, and the result is reviewed in the web; trace eval optionally scores it on hidden tests](docs/img/pipeline.svg)

![The review screen: the policy with clickable citations on the left, the cited lines of the norm document highlighted on the right](docs/review-screen.png)

## Results

One run over an external benchmark of **105 tasks** in 21 norm packs, scored on hidden tests the model never sees
(`gpt-6.1-terra`, default settings):

| Solved | Valid citations | First turn | Cost | Time per task |
|---|---|---|---|---|
| **103 / 105 (98 %)** | **98 %** of cited rules | 95 of 105 tasks | **≈ 3 USD** in total | median **55 s** |

Details, the two misses and caveats: [`docs/results.md`](docs/results.md).

Licensed under Apache-2.0. Words such as norm pack, task, policy, rule and citation are defined in
[GLOSSARY.md](GLOSSARY.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/) (it brings Python 3.12) and, for the web, Node 22 with
[pnpm](https://pnpm.io/). No API key is needed: the quick start reviews a ready-made answer for the bundled demo
pack via the `file` provider.

```bash
git clone https://github.com/AlquistAI/trace.git && cd trace
scripts/fetch_opa.sh                         # the pinned OPA binary into .tools/opa
```

Start the backend (one command; `uv` installs the dependencies on first use):

```bash
LLM_PROVIDER=file LLM_ANSWER_FILE=examples/t1_loan_answer.md \
  uv run --extra api uvicorn alquist_trace.api:app --port 8000
```

Start the web in a second terminal (one command):

```bash
pnpm --dir web install && pnpm --dir web dev  # http://localhost:5173, /api is proxied to :8000
```

Open http://localhost:5173, pick **Equipment loan and return norms**, task **Equipment loan check** (`t1_loan`),
and start the run. When it is done, open it: the policy is on the left, the norm documents on the right. Click a
citation to jump to its lines. The example answer contains one citation with shifted line numbers, which Trace
repairs, and one paraphrased quote, which is listed as a warning. The file provider always returns the same answer,
so only `t1_loan` passes with it; connect a model (below) for the other task.

### With Docker

```bash
docker compose up --build                    # http://localhost:8000
```

This builds the web, fetches OPA and serves everything from one origin. Without a `.env` file it uses the file
provider with the example answer, as above. With a `.env` (see [Connecting your LLM](#connecting-your-llm)) it uses
your model. Runs are kept in the `runs` volume.

### From the command line

```bash
uv run trace run packs/demo_equipment_harbourlight t1_loan --dry-run   # writes the prompt, calls no model (nor embeddings)
LLM_PROVIDER=file LLM_ANSWER_FILE=examples/t1_loan_answer.md \
  uv run trace run packs/demo_equipment_harbourlight t1_loan          # the whole pipeline -> runs/<time>-t1_loan/
uv run trace eval runs/                                                # solve rate and citation validity
```

`trace --help` lists every command and option.

To bring your own norms, see [Writing your own norm pack](docs/norm-packs.md): the folder layout, the task files
and how to upload a pack in the web.

## Connecting your LLM

Trace reads its settings from environment variables. A `.env` file in the working directory is read as well:
copy `.env.example` to `.env` and fill it in. Variables already set in the environment win over `.env`. The
provider is chosen with `LLM_PROVIDER` or, on the command line, with `--provider`.

**OpenAI-compatible (`openai`, the default).** Any chat-completions endpoint: OpenAI itself, a router, or a local
server such as vLLM.

```bash
LLM_PROVIDER=openai
LLM_BASE_URL=http://localhost:8001/v1   # leave empty for api.openai.com
LLM_API_KEY=...                         # may stay empty for a local server with a custom LLM_BASE_URL
LLM_MODEL=Qwen/Qwen3-32B
```

Retrieval also embeds the norm text with `text-embedding-3-small` on the same endpoint by default. If your endpoint
has no embedding model, set `TRACE_EMBEDDINGS` to one it has, point `EMBED_BASE_URL`/`EMBED_API_KEY` elsewhere, or
use `TRACE_EMBEDDINGS=none` (keyword search only). When embeddings fail, retrieval falls back to keyword search and
records why in `retrieval.json`.

**Anthropic (`anthropic`).** `ANTHROPIC_API_KEY` and `LLM_MODEL`.

**A file (`file`).** No model call. The answer is read from `LLM_ANSWER_FILE`, so a policy written elsewhere (by
another tool, a person or an earlier run) goes through the same checks and review. The file is a model answer: the
policy in a ```` ```rego ```` block, with or without prose around it (see `examples/t1_loan_answer.md`).

**Your own provider.** A provider is a class with `__init__(**options)` and `complete(messages) -> Reply`.
`messages` are OpenAI-style dicts (`role` system, user or assistant):

```python
from alquist_trace import providers
from alquist_trace.providers import Reply


class MyProvider:
    def __init__(self, **options):
        pass

    def complete(self, messages: list[dict]) -> Reply:
        text = call_my_model(messages)  # your code
        return Reply(text=text, model='my-model', usage={'input_tokens': 0, 'output_tokens': 0})


providers.register('mine', MyProvider)
```

To make it built in, add one line to `PROVIDERS` in `src/alquist_trace/providers/__init__.py`, e.g.
`'mine': 'mypackage.mine:MyProvider'`. The module is imported only when the provider is used.

## Displaying results

**In the web.** The first page lists the bundled norm packs (and any you upload as a norm pack folder), their tasks, and earlier runs. Starting a run shows its progress. The run page has the policy in a code
editor with Rego highlighting on the left and the norm documents with line numbers on the right, with a divider you
can drag. Citations are clickable: a click switches the right pane to the cited document, scrolls to the lines and
highlights them, and hovering shows the cited text. Rules with invalid citations are listed with their warnings.
Selecting lines in a norm document lists the rules that cite them. Once the run is done you can edit the policy,
save it as a new version, re-verify it (compile check, package, public examples, citations) and download it.

**On disk.** Every run is a folder under `runs/` (or `$TRACE_STORAGE`):

```
<run>/
  input/                  what the model may see: pack.json, docs/, task/ (hidden tests are never copied)
  retrieval.json          the queries, the ranked chunks, the chunks chosen for the prompt
  prompt.md, prompt.json  the first prompt
  turns/NN/               each turn: prompt.json, answer.md, check.json (passed + the feedback sent back)
  answer.md               the last answer
  policy.rego             the current policy
  check.json              the check of the current policy (compile, package, public examples) and its version
  citations.json          the citation map of that version: every rule with its citations and their status
  stages/NN-<stage>.json  a summary of each stage
  versions/NN.rego        the saved versions once you edit in the web (01 is the generated policy)
```

**Through the API.** The backend is a small FastAPI app. Its schema is at `/openapi.json` and interactive docs are
at `/docs` (http://localhost:8000/docs).

**Evaluation.** `trace eval RUN...` scores runs on the hidden tests of their norm pack with OPA. It reports the
solve rate (runs whose policy passes every hidden test) and citation validity (the share of cited rules whose
citations are valid or repaired), per task and overall. `RUN` is a run folder or a folder of runs. The hidden tests
come from the run's pack, looked up by id in the bundled `packs/` or in each `--packs PATH`. That path can be a pack
or a folder of packs, for example a checkout of a benchmark in the same format. `--json` prints the report as JSON.

```bash
uv run trace eval runs/ --packs ../benchmark/packs
```

## Linking output to source lines

**Syntax.** A citation is a Rego comment directly above the rule it supports:

```
# [[<document file name>:<from>-<to>]] "<quoted text>"
```

Line numbers are 1-based lines of the norm document, and a single line is written `12-12`. Several citation lines
may precede one rule, and a long quote may continue on further comment lines. Citations are comments, so the
policy stays valid Rego. Rules without a citation (defaults, helpers) are allowed and reported as *uncited*.

**The prompt snippet.** Every prompt asks for citations with this text (from `src/alquist_trace/prompt.py`):

````
Directly above each rule that implements a norm, put one comment line per clause it relies on:

# [[<document file name>:<from>-<to>]] "<quoted text>"

The document is the file name of a norm document, the line numbers are those shown in front of its lines (write
one line as `12-12`), and the quoted text is copied word for word from those lines. When a rule relies on a
definition, an amendment or an exception, cite that too. Defaults and helper rules need no citation.
````

The norm documents in the prompt are shown with their line numbers, so the model can cite them.

**Worked example.** From `examples/t1_loan_answer.md`, for the demo pack:

```rego
# [[02_definitions.md:12-12]] "High-Value Equipment means an item of Equipment whose replacement value is 2,000 EUR or more."
# [[03_memo_2026_05.md:7-8]] "With effect from 1 June 2026, the threshold in the definition of High-Value Equipment is lowered from 2,000 EUR to 1,500 EUR."
high_value_threshold := 1500 if input.today >= "2026-06-01"

else := 2000

# [[01_equipment_policy.md:14-14]] "A loan of Equipment shall not exceed 14 calendar days."
violations contains "2.1" if input.days > max_days
```

Both citations of `high_value_threshold` are *valid*: each quote is found on the cited lines. The quote may be near
verbatim, so differences in whitespace and Markdown are tolerated. The citation of the `"2.1"` rule cites line 14,
but the quote is on line 15. Trace finds the quote and *repairs* the citation to `15-15`.

**Invalid references.** A citation is *invalid* when it is malformed, names a document that is not in the pack, has
no quote, has a quote that is not in the document, or has a quote that changes a number of the source. An invalid
citation is a warning and never fails a run. In the web it shows as plain text with a warning marker, and the rule
appears in the list of rules with warnings. In `citations.json` it has `status: invalid` and a `reason`. A rule's
status is the worst of its citations'. `trace eval` counts a cited rule as valid when all of its citations are
valid or repaired.

## Configuration reference

Every setting is an environment variable (or a line in `.env`).

| Variable | Default | Meaning |
| --- | --- | --- |
| `LLM_PROVIDER` | `openai` | The LLM provider: `openai`, `anthropic`, `file`, or one you registered. |
| `LLM_BASE_URL` | empty (api.openai.com) | The OpenAI-compatible endpoint, e.g. `http://localhost:8000/v1`. |
| `LLM_API_KEY` | `OPENAI_API_KEY` | The key of that endpoint. It may stay empty for a custom `LLM_BASE_URL`. |
| `LLM_MODEL` | none (required for `openai` and `anthropic`) | The model name. |
| `OPENAI_API_KEY` | none | Used when `LLM_API_KEY` (or, for embeddings, `EMBED_API_KEY`) is empty. |
| `ANTHROPIC_API_KEY` | none | The key for `LLM_PROVIDER=anthropic`. |
| `LLM_ANSWER_FILE` | none (required for `file`) | The answer file for `LLM_PROVIDER=file`. |
| `TRACE_EMBEDDINGS` | `text-embedding-3-small` | Retrieval embeddings: a model name on the embeddings endpoint, `hash` (offline, for tests) or `none` (keyword search only). |
| `EMBED_BASE_URL` | `LLM_BASE_URL` | The OpenAI-compatible endpoint for embeddings. |
| `EMBED_API_KEY` | `LLM_API_KEY` | The key for embeddings. |
| `TRACE_RETRIEVAL_TOKENS` | `12000` | How many tokens of norm text retrieval puts into the prompt. |
| `TRACE_STORAGE` | `runs` (in the working directory) | Where runs, and norm packs uploaded in the web, are stored. |
| `TRACE_PACKS` | `packs` (in the repository) | The bundled norm packs the web offers. |
| `TRACE_WEB_DIST` | `web/dist` (in the repository) | The built web client, which the API serves from its own origin when it exists. |
| `OPA_BIN` | `.tools/opa`, else `opa` on `PATH` | The OPA binary. |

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

## Development

```bash
uv run --extra api python -m pytest                  # Python tests (tests that need OPA skip without it)
uv run ruff check src tests && uv run ruff format --check src tests
cd web && pnpm test && pnpm exec tsc -b              # web tests and type check
pnpm --dir web build                                 # web/dist, which the backend then serves at :8000
```

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). Trace is licensed under the [Apache License 2.0](LICENSE).
