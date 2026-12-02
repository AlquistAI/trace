# Results

One run of the whole pipeline (`trace run`, then `trace eval`) on every task of an external benchmark in the norm
pack format: **105 tasks over 21 norm packs** of fictional organisations, each pack about 500 lines of norm documents.
The hidden tests come from the benchmark and the model never sees them.

Setup: December 2026, model `gpt-6.1-terra` through the OpenAI provider, `text-embedding-3-small` for retrieval,
default settings (at most 4 turns), one run per task, 4 runs in parallel.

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
