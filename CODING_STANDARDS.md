# Coding standards

Judgement calls the reviewer checks on every change. Formatting, imports and types are left to ruff and tsc.

- **One check of a policy.** Compiling, the package and comparing outputs on cases go through
  `evaluate.check_cases`, and OPA is called only through `opa.py`. A new caller reuses them, so the feedback loop,
  re-verification and `trace eval` always judge a policy the same way.
- **Citation statuses are typed.** Python compares against `citations.rego.Status`; the web types every status as
  `CitationStatus` from `web/src/api/types.ts`, so tsc catches a misspelt one.
- **Norm packs are read through `packs.py`.** A pack's id (`pack.json` id, else the folder name), its task files
  and hidden tests come from there, so every part of the app addresses a pack the same way.
- **Glossary words in identifiers.** Names, API fields, UI text and docs use the terms of `GLOSSARY.md`
  (norm pack, norm document, task, case, policy, rule, citation) and stay clear of the words it lists to avoid.
- **Hidden tests stay hidden.** Nothing a model sees (prompt, feedback, run input folder) is built from
  `tests.json` or `reference.rego`.
