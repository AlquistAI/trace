"""config/pipeline.yaml: which stages run, in which order, and what each returns.

stages:
  <name>:
    run: package.module.function    # async def (inputs: dict[str, BaseModel], deps: RunDeps) -> output
    output: package.module.Model    # the pydantic model the function returns
    record: true                    # write RUN_DIR/stages/NN-<name>.json (default)
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'pipeline.yaml'


class Stage(BaseModel):
    run: str = Field(description='Import path of `async def (inputs, deps) -> output`.')
    output: str = Field(description='Import path of the output model.')
    record: bool = Field(default=True, description='Write RUN_DIR/stages/NN-<stage>.json.')


class Config(BaseModel):
    stages: dict[str, Stage] = Field(default_factory=dict, description='The stages in run order.')


def resolve(path: str) -> Any:
    """The object behind an import path 'package.module.name'."""
    module, name = path.rsplit('.', 1)
    return getattr(importlib.import_module(module), name)


def load_config(path: Path = CONFIG) -> Config:
    return Config.model_validate(yaml.safe_load(Path(path).read_text(encoding='utf-8')) or {})
