"""The request of one run. What the stages produce stays in the files of the run folder and in their own
output models (named in config/pipeline.yaml)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    run_dir: Path = Field(description='The run folder: inputs, intermediate files, results and stage records.')
