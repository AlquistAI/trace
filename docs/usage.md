# Running Trace and reading the results

## Docker

```bash
docker compose up --build                    # http://localhost:8000
```

This builds the web, fetches OPA and serves everything from one origin. Without a `.env` file it uses the file
provider with the example answer, as in the [quick start](../README.md#quick-start). With a `.env` (see
[Connecting your LLM](llm.md)) it uses your model. Runs are kept in the `runs` volume.

## Command line

```bash
uv run trace run packs/demo_equipment_harbourlight t1_loan --dry-run   # writes the prompt, calls no model (nor embeddings)
LLM_PROVIDER=file LLM_ANSWER_FILE=examples/t1_loan_answer.md \
  uv run trace run packs/demo_equipment_harbourlight t1_loan          # the whole pipeline -> runs/<time>-t1_loan/
uv run trace eval runs/                                                # solve rate and citation validity
```

`trace --help` lists every command and option.

## The review web

The first page lists the bundled norm packs (and any you upload as a norm pack folder), their tasks, and earlier
runs. Starting a run shows its progress.

The run page has the policy in a code editor on the left and the numbered norm documents on the right, with a
divider you can drag.

- A click on a citation switches the right pane to the cited document, scrolls to the lines and highlights them.
  Hovering shows the cited text.
- Rules with invalid citations are listed with their warnings.
- Selecting lines in a norm document lists the rules that cite them.
- Once the run is done you can edit the policy, save it as a new version, re-verify it (compile check, package,
  public examples, citations) and download it.

## The run folder

Every run is a folder under `runs/` (or `$TRACE_STORAGE`):

```
<run>/
  input/                  what the model may see: pack.json, docs/, task/ (hidden tests are never copied)
  retrieval.json          the queries, the ranked chunks, the chunks chosen for the prompt
  prompt.md, prompt.json  the first prompt
  turns/NN/               each turn: prompt.json, answer.md, check.json (passed + the feedback sent back);
                          while a streaming model writes, answer.partial.md (and reasoning.partial.json)
  answer.md               the last answer
  policy.rego             the current policy
  check.json              the check of the current policy (compile, package, public examples) and its version
  citations.json          the citation map of that version: every rule with its citations and their status
  stages/NN-<stage>.json  a summary of each stage
  versions/NN.rego        the saved versions once you edit in the web (01 is the generated policy)
```

## The API

The backend is a small FastAPI app. Its schema is at `/openapi.json` and interactive docs are at `/docs`
(http://localhost:8000/docs).

## Evaluation

`trace eval RUN...` scores runs on the hidden tests of their norm pack with OPA. `RUN` is a run folder or a folder
of runs. It reports, per task and overall:

- the **solve rate**: runs whose policy passes every hidden test;
- **citation validity**: the share of cited rules whose citations are valid or repaired.

The hidden tests come from the run's norm pack, looked up by id in the bundled `packs/` or in each `--packs PATH`.
That path can be a norm pack or a folder of them, for example another set of packs in the same format. `--json`
prints the report as JSON.

```bash
uv run trace eval runs/ --packs ../more-packs
```
