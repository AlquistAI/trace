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

A run keeps what the model may see in RUN_DIR/input/ with the same layout: pack.json, docs/, task/.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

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


def task_ids(pack: Path) -> list[str]:
    return sorted(p.name for p in (Path(pack) / 'tasks').glob('*') if (p / 'task.json').is_file())


def copy_visible(pack: Path, task_id: str, input_dir: Path) -> None:
    """Copy the pack's documents and the visible files of task `task_id` into a run's input folder."""
    pack = Path(pack)
    if not (pack / 'pack.json').is_file():
        raise PackError(f'{pack} is not a norm pack (no pack.json)')
    task = pack / 'tasks' / task_id
    if not (task / 'task.json').is_file():
        raise PackError(f'no task {task_id!r} in {pack.name}; tasks: {", ".join(task_ids(pack)) or "none"}')
    meta = json.loads((pack / 'pack.json').read_text(encoding='utf-8'))
    if not meta.get('docs'):
        raise PackError(f'{pack.name}/pack.json lists no documents')
    missing = [d for d in meta['docs'] if not (pack / 'docs' / d).is_file()] + [f for f in VISIBLE if not (task / f).is_file()]
    if missing:
        raise PackError(f'{pack.name}.{task_id}: missing {", ".join(missing)}')
    (input_dir / 'docs').mkdir(parents=True, exist_ok=True)
    (input_dir / 'task').mkdir(parents=True, exist_ok=True)
    _copy(pack / 'pack.json', input_dir / 'pack.json')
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
        return json.loads((input_dir / name).read_text(encoding='utf-8'))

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
