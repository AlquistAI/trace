"""The stages of the pipeline (config/pipeline.yaml). Each reads and writes files of the run folder, so each can
run on its own once the files it reads exist.

  load       norm pack + task -> RUN_DIR/input/ (pack.json, docs/, task/: only what the model may see)
  generate   RUN_DIR/input/ -> prompt.json, prompt.md, answer.md, policy.rego
  verify     policy.rego + RUN_DIR/input/docs/ -> citations.json (the citation map)
"""
