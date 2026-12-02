"""One runner for every stage: looks the stage up in the configuration, runs it and writes its record.

A record RUN_DIR/stages/NN-<stage>.json says what a stage did in this run: when, how long, with which version,
and its typed result. It is a record only: nothing reads it to decide what to run.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from .. import __version__
from ..files import write_json
from .config import Config, resolve


@dataclass
class RunDeps:
    """What every stage of one run gets: the configuration and the run folder."""

    config: Config
    run_dir: Path


async def run_stage(name: str, inputs: dict[str, BaseModel], deps: RunDeps) -> BaseModel:
    """Run stage `name` on the named outputs of the earlier stages and return its output."""
    stage = deps.config.stages[name]
    started = time.time()
    output = await resolve(stage.run)(inputs, deps)
    expected = resolve(stage.output)
    if not isinstance(output, expected):
        raise TypeError(f'stage {name} returned {type(output).__name__}, the configuration says {expected.__name__}')
    if stage.record:
        record = {
            'stage': name,
            'started': time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(started)),
            'seconds': round(time.time() - started, 1),
            'version': __version__,
            'inputs': [k for k in inputs if k != 'request'],
            'data': output.model_dump(mode='json'),
        }
        number = list(deps.config.stages).index(name) + 1
        write_json(deps.run_dir / 'stages' / f'{number:02d}-{name}.json', record)
    return output
