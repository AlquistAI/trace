"""The pipeline runner: stages from a config run in order on a run folder and each leaves a record there."""

import pytest
from pydantic import BaseModel

from alquist_trace.files import read_json
from alquist_trace.pipeline import RunRequest, load_config, run_pipeline


class Counted(BaseModel):
    lines: int


class Doubled(BaseModel):
    lines: int


async def count(inputs, deps) -> Counted:
    """A first stage: reads a file of the run folder."""
    text = (deps.run_dir / 'input' / 'input.md').read_text(encoding='utf-8')
    return Counted(lines=len(text.splitlines()))


async def double(inputs, deps) -> Doubled:
    """A second stage: works on the output of the first and writes a file."""
    doubled = Doubled(lines=inputs['count'].lines * 2)
    (deps.run_dir / 'doubled.txt').write_text(str(doubled.lines), encoding='utf-8')
    return doubled


async def wrong(inputs, deps) -> Counted:
    return Counted(lines=0)


def config(tmp_path, stages: str):
    path = tmp_path / 'pipeline.yaml'
    path.write_text(stages, encoding='utf-8')
    return load_config(path)


TWO_STAGES = f"""
stages:
  count:
    run: {__name__}.count
    output: {__name__}.Counted
  double:
    run: {__name__}.double
    output: {__name__}.Doubled
"""


def test_stages_run_in_order_and_record_their_results(tmp_path):
    run_dir = tmp_path / 'run'
    (run_dir / 'input').mkdir(parents=True)
    (run_dir / 'input' / 'input.md').write_text('a\nb\nc\n', encoding='utf-8')

    outputs = run_pipeline(RunRequest(run_dir=run_dir), config(tmp_path, TWO_STAGES))

    assert outputs['double'] == Doubled(lines=6)
    assert (run_dir / 'doubled.txt').read_text(encoding='utf-8') == '6'
    first, second = read_json(run_dir / 'stages' / '01-count.json'), read_json(run_dir / 'stages' / '02-double.json')
    assert (first['stage'], first['data']) == ('count', {'lines': 3})
    assert (second['stage'], second['inputs'], second['data']) == ('double', ['count'], {'lines': 6})


def test_a_stage_returning_another_type_than_configured_fails_the_run(tmp_path):
    stages = f'stages:\n  count:\n    run: {__name__}.wrong\n    output: {__name__}.Doubled\n'
    with pytest.raises(TypeError, match='count returned Counted'):
        run_pipeline(RunRequest(run_dir=tmp_path), config(tmp_path, stages))


def test_a_pipeline_without_stages_runs_through(tmp_path):
    assert run_pipeline(RunRequest(run_dir=tmp_path), config(tmp_path, 'stages: {}\n')) == {'request': RunRequest(run_dir=tmp_path)}
