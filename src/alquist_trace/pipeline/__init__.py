"""The pipeline as a graph of stages, each reading and writing files of one run folder.

  config.py    config/pipeline.yaml: the stages in run order, each an async function and its output model
  schemas.py   the request of a run
  runner.py    run_stage(): runs one stage and writes its record RUN_DIR/stages/NN-<stage>.json
  graph.py     the stages chained into a graph (the only module that imports pydantic_graph)

The files in the run folder are the only state; the graph adds the order and the records.
"""

from .config import Config, Stage, load_config
from .graph import build_graph, run_pipeline
from .runner import RunDeps, run_stage
from .schemas import RunRequest

__all__ = ['Config', 'RunDeps', 'RunRequest', 'Stage', 'build_graph', 'load_config', 'run_pipeline', 'run_stage']
