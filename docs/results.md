# Results

One run of the whole pipeline (`trace run`, then `trace eval`) on every task of an external benchmark in the norm
pack format: **105 tasks over 21 norm packs** of fictional organisations, each pack about 500 lines of norm documents.
The hidden tests come from the benchmark and the model never sees them.

## Setup

| | |
|---|---|
| Trace | v0.1.0, `main` at the merge of #15 (the pipeline code has not changed since) |
| Model | `gpt-6.1-terra` through the OpenAI API (`openai` provider) |
| Sampling | API defaults: no `temperature`, `top_p`, `max_tokens` or `reasoning_effort` set |
| Reasoning | the model's default; an estimated third of the billed output tokens were hidden reasoning (billed output vs. the visible answers) |
| Prompt | retrieved clauses (budget 12,000 tokens; every pack fitted whole), definitions in full, the Rego reference card, the task statement, input schema, public examples and output contract |
| Retrieval | BM25 + `text-embedding-3-small`, chunks of at most 1,000 characters |
| Feedback | at most 4 turns: `opa check`, the package and the public examples |
| OPA | 1.22.4 |
| Runs | one per task, 4 in parallel, December 2026 |

## Results

| | |
|---|---|
| **Solved** (the policy passes every hidden test) | **103 / 105 (98 %)** |
| **Rules with a valid citation** | **1,484 / 1,510 (98 %)** |
| Turns | 95 tasks solved on the first turn, 10 needed a second, none more |
| Tokens | 1.49 M in, 0.33 M out |
| Cost | about **3.15 USD** in total, 0.03 USD per task |
| Time | median 55 s per task, longest 190 s; about 45 min for all 105 |

**The two unsolved tasks** both miss a rule, not the syntax: one policy lets a later clause override a stricter
designation that takes precedence, and the other reports one violation where the case breaks two. The policies
compile and pass the public examples, so the feedback loop can't catch either; a reviewer reading the citations can.

**Caveats.** This is one run per task, so a second run can differ by a task or two. "Valid citation" means the quoted
text is at the cited lines; whether the clause justifies the rule is for the reviewer.
