# Writing your own norm pack

A **norm pack** is a folder with the norm documents of one organisation and one **task** per decision they govern.
The format is the NormRego benchmark's, so its packs work as they are. The bundled
[`packs/demo_equipment_harbourlight`](../packs/demo_equipment_harbourlight) is a complete example to copy.

**Who writes what**

- The organisation: the norm documents, in Markdown, as they are.
- The owners of each decision: a task with a few public examples.
- Optionally, anyone who wants a score: hidden tests for `trace eval`.

## Folder layout

![The folder of a norm pack: pack.json, docs/ and the four task files are seen by the model; tests.json and any other file in a task folder stay hidden](img/norm-pack-layout.svg)

A citation addresses a norm document by its file name and line numbers, so keep one clause per line or paragraph,
and do not renumber a document once policies cite it.

## The fields

| File | Field | Meaning |
| --- | --- | --- |
| `pack.json` | `docs` | Required. The norm documents in reading order; amendments after what they amend. |
| | `id` | The pack's id; without it, the folder name. Letters, digits, `_ . -`, unique among the packs. |
| | `organisation`, `title` | Named in the prompt; shown in the web. |
| | `always_include` | Documents put into the prompt in full rather than searched. Without it, those whose file name contains `defin` or `glossar`. |
| `task.json` | `package` | The Rego package the policy must declare: the address the calling system queries, not an output. |
| | `outputs` | The decision: the rules the policy must define, each `{name, type, description}`, e.g. `boolean`, `number`, `set<string>`. |
| | `id`, `title` | The folder name of the task; its name in the web. Other fields are notes for you. |

## From task to policy

![A task's statement, input schema, contract and public examples go to the LLM, which writes the policy; your system then queries OPA at the package path with a case as input and gets the outputs back](img/task-to-policy.svg)

- **`task.md`** says when the policy is asked and what it decides, plus anything the norms leave open.
- **`input_schema.json`** is a JSON Schema of a case. Describe every field: the model reads the descriptions, and
  retrieval searches the norms with them.
- **`examples.json`** holds a few cases with expected outputs, `[{"input": {...}, "expected": {...}}]`. They are
  in the prompt and checked after every turn.
- **`tests.json`** has the same shape plus a `name`. Cover the edges the norms draw: thresholds, exceptions, the
  date an amendment takes effect.

From the demo's `t1_loan`:

```json
{
  "id": "t1_loan",
  "title": "Equipment loan check",
  "package": "harbourlight.equipment.loan",
  "outputs": [
    {"name": "allow", "type": "boolean", "description": "true iff the loan breaks no clause"},
    {"name": "violations", "type": "set<string>", "description": "numbers of the violated clauses"}
  ]
}
```

## Running it

- **Web:** under *Your own norm pack*, click **Choose folder** and pick the pack folder, then start a run on a task.
- **Command line:** `uv run trace run path/to/my_pack my_task` (add `--dry-run` to see only the prompt), then
  `uv run trace eval runs/ --packs path/to/my_pack` if the task has hidden tests.

What a run does and what it writes is in the [README](../README.md#displaying-results).
