"""Stage load: copy the norm documents and the visible task files into RUN_DIR/input/."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..packs import PackError, copy_visible, pack_id, read_task


class DocumentLines(BaseModel):
    name: str
    lines: int


class Loaded(BaseModel):
    pack: str = Field(description='The id of the norm pack.')
    task: str = Field(description='The id of the task.')
    package: str = Field(description='The Rego package the policy must declare.')
    documents: list[DocumentLines] = Field(description='The norm documents in reading order, with their number of lines.')


async def load(inputs, deps) -> Loaded:
    request = inputs['request']
    if request.pack is None or request.task is None:
        raise PackError('the load stage needs a norm pack and a task')
    copy_visible(request.pack, request.task, deps.run_dir / 'input')
    task = read_task(deps.run_dir / 'input')
    return Loaded(
        pack=pack_id(deps.run_dir / 'input'),
        task=task.meta.get('id', request.task),
        package=task.package,
        documents=[DocumentLines(name=d.name, lines=len(d.lines)) for d in task.documents],
    )
