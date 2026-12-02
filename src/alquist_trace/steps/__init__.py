"""The stages of the pipeline (config/pipeline.yaml). Each reads and writes files of the run folder, so each can
run on its own once the files it reads exist.

  load       norm pack + task -> RUN_DIR/input/ (pack.json, docs/, task/: only what the model may see)
  retrieve   RUN_DIR/input/ -> retrieval.json (the clauses relevant to the task; definitions in full)
  generate   RUN_DIR/input/ (+ retrieval.json) -> prompt.json, prompt.md, answer.md, policy.rego
  verify     policy.rego + RUN_DIR/input/ -> check.json (opa check, package, public examples), citations.json (the
             citation map)
"""
