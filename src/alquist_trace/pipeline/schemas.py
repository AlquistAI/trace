"""The request of one run. What the stages produce stays in the files of the run folder and in their own
output models (named in config/pipeline.yaml)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    run_dir: Path = Field(description='The run folder: inputs, intermediate files, results and stage records.')
    pack: Path | None = Field(default=None, description='The norm pack folder; the load stage copies what the model may see into RUN_DIR/input.')
    task: str | None = Field(default=None, description='The id of the task in the norm pack.')
    provider: str | None = Field(default=None, description='The LLM provider by name; default $LLM_PROVIDER, else openai.')
    dry_run: bool = Field(default=False, description='Write the prompt and call no model.')
