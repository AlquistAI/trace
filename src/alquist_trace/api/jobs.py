"""Runs on disk and their background jobs.

Storage ($TRACE_STORAGE, default ./runs), one folder per run, which is also the run folder of the pipeline:

  <run_id>/                id = YYYYMMDD-HHMMSS-xxxx (creation time + 4 random hex digits)
    status.json            {id, name, created, state, state_since, error, warnings}
    input/                 the uploaded norm documents (Markdown)
    stages/                one record per pipeline stage
    ...                    whatever the stages write

Life cycle (`state` in status.json):  queued -> running -> done | error

Jobs run in a thread pool of the server process. Nothing survives a restart, so `recover_interrupted` marks runs
left queued or running as error on start-up. Every status.json write goes through one lock and an atomic rename.
"""

from __future__ import annotations

import os
import secrets
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Literal

from ..files import read_json, write_json
from ..pipeline import Config, RunRequest, run_pipeline

RunState = Literal['queued', 'running', 'done', 'error']
ACTIVE: tuple[RunState, ...] = ('queued', 'running')
INTERRUPTED = 'interrupted by a server restart'
DOCUMENT_SUFFIXES = {'.md'}

lock = threading.RLock()  # every read-modify-write of status.json
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='trace-job')


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec='microseconds')  # orders runs created within one second


def storage_root() -> Path:
    root = Path(os.environ.get('TRACE_STORAGE') or 'runs').resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def run_dir(rid: str) -> Path:
    """Folder of an existing run. KeyError for unknown ids and anything that could leave the storage."""
    if not rid or '/' in rid or '\\' in rid or rid.startswith('.'):
        raise KeyError(rid)
    path = storage_root() / rid
    if not (path / 'status.json').is_file():
        raise KeyError(rid)
    return path


def read_status(rid: str) -> dict:
    with lock:
        return read_json(run_dir(rid) / 'status.json')


def update_status(rid: str, **changes) -> dict:
    with lock:
        status = read_status(rid)
        if 'state' in changes and changes['state'] != status.get('state'):
            status['state_since'] = now()
        status.update(changes)
        write_json(run_dir(rid) / 'status.json', status)
        return status


def list_runs() -> list[dict]:
    """All runs, newest first; folders without a readable status.json are skipped."""
    out = []
    for path in storage_root().iterdir():
        try:
            out.append(read_json(path / 'status.json'))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda s: (s.get('created', ''), s['id']), reverse=True)


def create_run(name: str, warnings: list[str] | None = None) -> tuple[str, Path]:
    """A new run folder with an empty input/; returns (id, folder)."""
    with lock:
        while True:
            rid = datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(2)
            path = storage_root() / rid
            if not path.exists():
                break
        (path / 'input').mkdir(parents=True)
        created = now()
        write_json(path / 'status.json', {'id': rid, 'name': name, 'created': created, 'state': 'queued', 'state_since': created, 'error': None,
                                          'warnings': warnings or []})  # fmt: skip
    return rid, path


def document_name(filename: str | None) -> tuple[str, bool]:
    """Base name of an uploaded file (folders dropped) and whether it is a norm document."""
    base = Path((filename or '').replace('\\', '/')).name
    return base, bool(base) and not base.startswith('.') and Path(base).suffix.lower() in DOCUMENT_SUFFIXES


def save_document(path: Path, name: str, data: BinaryIO) -> None:
    """Store an uploaded norm document in the run folder (`name` from document_name)."""
    with (path / 'input' / name).open('wb') as f:
        shutil.copyfileobj(data, f)


def documents(path: Path) -> list[Path]:
    return sorted(p for p in (path / 'input').iterdir() if p.is_file())


def document(path: Path, name: str) -> Path:
    """A norm document of a run by its file name; KeyError when there is none such."""
    found = next((p for p in documents(path) if p.name == name), None)
    if found is None:
        raise KeyError(name)
    return found


UPLOAD_STAGES = Config()  # an upload has norm documents but no task yet, so no stage of the pipeline can run on it


def start(rid: str, config: Config | None = None) -> None:
    """Run the pipeline (`config`, default UPLOAD_STAGES) on the run folder in the background; the run goes to done (or error)."""
    _executor.submit(_job, rid, config)


def _job(rid: str, config: Config | None) -> None:
    try:
        update_status(rid, state='running')
        run_pipeline(RunRequest(run_dir=run_dir(rid)), config or UPLOAD_STAGES)
    except Exception as error:  # noqa: BLE001 - shown to the user
        update_status(rid, state='error', error=f'{type(error).__name__}: {error}'[:2000])
        return
    update_status(rid, state='done', error=None)


def recover_interrupted() -> None:
    for status in list_runs():
        if status.get('state') in ACTIVE:
            update_status(status['id'], state='error', error=INTERRUPTED)
