"""The norm packs a run can start from: the bundled ones and the ones uploaded through the API.

  bundled    $TRACE_PACKS, default <repo>/packs                 read only
  uploaded   $TRACE_STORAGE/packs/<pack id>/                    one folder per upload, in the NormRego layout

A pack is addressed by its id (pack.json `id`, else its folder name). Uploaded packs keep their hidden task files
(reference policies, hidden tests) on disk for evaluation; the load stage never copies them into a run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import BinaryIO, Literal

from ..packs import PackError, task_ids
from .jobs import storage_root

REPO = Path(__file__).resolve().parents[3]
Source = Literal['bundled', 'uploaded']


def bundled_root() -> Path:
    return Path(os.environ.get('TRACE_PACKS') or REPO / 'packs')


def uploaded_root() -> Path:
    return storage_root() / 'packs'


def _meta(path: Path) -> dict:
    return json.loads((path / 'pack.json').read_text(encoding='utf-8'))


def pack_id(path: Path) -> str:
    return _meta(path).get('id') or path.name


def describe(path: Path, source: Source) -> dict:
    """What the review web shows of a pack: id, title, organisation, where it comes from and its tasks."""
    meta = _meta(path)
    tasks = []
    for tid in task_ids(path):
        task = json.loads((path / 'tasks' / tid / 'task.json').read_text(encoding='utf-8'))
        tasks.append({'id': tid, 'title': task.get('title') or tid})
    return {'id': meta.get('id') or path.name, 'title': meta.get('title') or path.name, 'organisation': meta.get('organisation', ''),
            'source': source, 'tasks': tasks}  # fmt: skip


def _folders(root: Path) -> list[Path]:
    return sorted(p for p in root.glob('*') if (p / 'pack.json').is_file()) if root.is_dir() else []


def list_packs() -> list[dict]:
    """Bundled packs first, then uploaded ones; each sorted by folder name. Unreadable packs are skipped."""
    out = []
    for source, root in (('bundled', bundled_root()), ('uploaded', uploaded_root())):
        for path in _folders(root):
            try:
                out.append(describe(path, source))
            except (OSError, ValueError):
                continue
    return out


SAFE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*')


def save_upload(files: list[tuple[str, BinaryIO]]) -> dict:
    """Store an uploaded norm pack and describe it. `files` are (path, content) as a browser sends a chosen folder:
    paths relative to the folder's parent; the pack's root is where its shallowest pack.json is, files outside it
    and hidden files are dropped. PackError when it is not a pack, FileExistsError when its id is taken."""
    entries = []
    for name, data in files:
        parts = (name or '').replace('\\', '/').split('/')
        if name.startswith('/') or any(p in ('', '.', '..') for p in parts):
            raise PackError(f'not a path inside the pack folder: {name!r}')
        entries.append((parts, data))
    roots = sorted((p[:-1] for p, _ in entries if p[-1] == 'pack.json'), key=len)
    if not roots:
        raise PackError('no pack.json in the upload: choose the folder of a norm pack')
    root = roots[0]
    meta = json.loads(next(d for p, d in entries if p == [*root, 'pack.json']).read())
    pid = str(meta.get('id') or (root[-1] if root else ''))
    if not SAFE_ID.fullmatch(pid):
        raise PackError(f'the pack id {pid!r} is not a plain name (letters, digits, _ . -)')
    try:
        find(pid)
        raise FileExistsError(f'a norm pack {pid!r} exists already')
    except KeyError:
        pass
    uploaded_root().mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.upload-', dir=uploaded_root()))
    try:
        for parts, data in entries:
            rel = parts[len(root) :]
            if parts[: len(root)] != root or any(p.startswith('.') for p in rel):
                continue
            target = tmp.joinpath(*rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            data.seek(0)
            with target.open('wb') as f:
                shutil.copyfileobj(data, f)
        missing = [d for d in meta.get('docs') or [] if not (tmp / 'docs' / d).is_file()]
        if not meta.get('docs') or missing:
            raise PackError(f'pack.json lists no documents, or they are missing in docs/: {", ".join(missing)}')
        if not task_ids(tmp):
            raise PackError('the pack has no task (tasks/<task>/task.json)')
        tmp.rename(uploaded_root() / pid)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return describe(uploaded_root() / pid, 'uploaded')


def find(pid: str) -> Path:
    """The folder of the pack `pid`; KeyError when there is none such."""
    for root in (bundled_root(), uploaded_root()):
        for path in _folders(root):
            try:
                if pack_id(path) == pid:
                    return path
            except (OSError, ValueError):
                continue
    raise KeyError(pid)
