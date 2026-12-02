"""Norm packs and tasks in the NormRego format, and their copy in a run folder.

  <pack>/
    pack.json                 {id, organisation, title, summary, docs: [file names in reading order], ...}
    docs/<file>.md            the norm documents
    tasks/<task>/
      task.md                 visible   the task statement
      task.json               visible   {id, title, package, outputs: [{name, type, description, ...}], ...}
      input_schema.json       visible   JSON Schema of the policy's `input`
      examples.json           visible   public examples [{input, expected}]
      reference.rego, tests.json, ...   hidden: never copied into a run, never shown to a model

The bundled packs are in $TRACE_PACKS, default <repo>/packs (bundled_root).

A pack is addressed by its id: pack.json `id`, else the name of its folder (pack_id).

A run keeps what the model may see in RUN_DIR/input/ with the same layout: pack.json, docs/, task/. Its pack.json
always has the pack's `id`, so the run folder names its pack whatever the folder it was loaded from.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from . import REPO
from .files import write_json

VISIBLE = ('task.md', 'task.json', 'input_schema.json', 'examples.json')


class PackError(ValueError):
    """A norm pack or task is missing or incomplete."""


@dataclass
class Document:
    name: str
    lines: list[str]  # line n of the document is lines[n - 1]


@dataclass
class Task:
    """What a model may see of one task of one pack."""

    pack: dict
    documents: list[Document]
    statement: str
    meta: dict
    schema: dict
    examples: list[dict]

    @property
    def package(self) -> str:
        return self.meta['package']


def bundled_root() -> Path:
    """The folder of the bundled norm packs: $TRACE_PACKS, default <repo>/packs."""
    return Path(os.environ.get('TRACE_PACKS') or REPO / 'packs')


def _read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def pack_meta(pack: Path) -> dict:
    """pack.json of a norm pack."""
    return _read(Path(pack) / 'pack.json')


def pack_id(pack: Path) -> str:
    """The id of a norm pack (or of the pack copied into a run's input folder): pack.json `id`, else its folder name."""
    return pack_meta(pack).get('id') or Path(pack).name


def task_ids(pack: Path) -> list[str]:
    return sorted(p.name for p in (Path(pack) / 'tasks').glob('*') if (p / 'task.json').is_file())


def task_meta(pack: Path, task_id: str) -> dict:
    """task.json of task `task_id` of a norm pack."""
    return _read(Path(pack) / 'tasks' / task_id / 'task.json')


def hidden_tests(pack: Path, task_id: str) -> list[dict]:
    """The hidden tests of a task, [{name, input, expected}] (tests.json); PackError when it has none."""
    path = Path(pack) / 'tasks' / task_id / 'tests.json'
    if not path.is_file():
        raise PackError(f'{pack_id(pack)}.{task_id} has no hidden tests (tests.json)')
    return _read(path)


def copy_visible(pack: Path, task_id: str, input_dir: Path) -> None:
    """Copy the pack's documents and the visible files of task `task_id` into a run's input folder."""
    pack = Path(pack)
    if not (pack / 'pack.json').is_file():
        raise PackError(f'{pack} is not a norm pack (no pack.json)')
    task = pack / 'tasks' / task_id
    if not (task / 'task.json').is_file():
        raise PackError(f'no task {task_id!r} in {pack.name}; tasks: {", ".join(task_ids(pack)) or "none"}')
    meta = pack_meta(pack)
    if not meta.get('docs'):
        raise PackError(f'{pack.name}/pack.json lists no documents')
    missing = [d for d in meta['docs'] if not (pack / 'docs' / d).is_file()] + [f for f in VISIBLE if not (task / f).is_file()]
    if missing:
        raise PackError(f'{pack.name}.{task_id}: missing {", ".join(missing)}')
    (input_dir / 'docs').mkdir(parents=True, exist_ok=True)
    (input_dir / 'task').mkdir(parents=True, exist_ok=True)
    write_json(input_dir / 'pack.json', {'id': pack_id(pack), **meta})
    for name in meta['docs']:
        _copy(pack / 'docs' / name, input_dir / 'docs' / name)
    for name in VISIBLE:
        _copy(task / name, input_dir / 'task' / name)


def _copy(source: Path, target: Path) -> None:
    """Copy through a temporary file, so a reader of the run folder (the API) never sees half a file."""
    tmp = target.with_name(target.name + '.tmp')
    shutil.copyfile(source, tmp)
    tmp.replace(target)


def read_task(input_dir: Path) -> Task:
    """The task as copied into a run's input folder by copy_visible."""

    def load(name: str):
        return _read(input_dir / name)

    if not (input_dir / 'task' / 'task.json').is_file():
        raise PackError(f'{input_dir} has no task: run the load step first')
    pack = load('pack.json')
    documents = [Document(name, (input_dir / 'docs' / name).read_text(encoding='utf-8').splitlines()) for name in pack['docs']]
    return Task(
        pack=pack,
        documents=documents,
        statement=(input_dir / 'task' / 'task.md').read_text(encoding='utf-8'),
        meta=load('task/task.json'),
        schema=load('task/input_schema.json'),
        examples=load('task/examples.json'),
    )
