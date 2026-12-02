"""Runs on disk, and the pipeline running on them in the background.

Storage ($TRACE_STORAGE, default ./runs), one folder per run, which is also the run folder of the pipeline:

  <run_id>/                id = YYYYMMDD-HHMMSS-xxxx (creation time + 4 random hex digits)
    status.json            {id, name, created, state, state_since, error, warnings, pack, task, pack_path}
    input/                 what the model may see of the norm pack and task (pack.json, docs/, task/)
    stages/                one record per pipeline stage
    policy.rego, ...       whatever the stages write; policy.rego is always the current policy
    check.json             the check of the current policy by the verify stage or a re-verify (else turns/NN/check.json counts)
    versions/NN.rego       the policy versions (1-based) once the reviewer saved an edit: 01 is the generated one
  packs/                   uploaded norm packs (catalogue.py); not a run

Life cycle (`state` in status.json):  queued -> running -> done | error

Runs go through the pipeline in a thread pool of the server process. Nothing survives a restart, so `recover_interrupted` marks runs
left queued or running as error on start-up. Every status.json write goes through one lock and an atomic rename.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Literal

from ..files import current_version, policy_versions, read_json, write_json
from ..packs import PackError, copy_visible
from ..pipeline import Config, RunRequest, load_config, run_pipeline
from ..steps.generate import MAX_TURNS
from ..steps.verify import verify_policy, warnings

RunState = Literal['queued', 'running', 'done', 'error']
ACTIVE: tuple[RunState, ...] = ('queued', 'running')
INTERRUPTED = 'interrupted by a server restart'

lock = threading.RLock()  # every read-modify-write of status.json
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='trace-run')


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


def create_run(name: str, pack: Path, task: str, pack_id: str) -> tuple[str, Path]:
    """A new run folder for task `task` of the norm pack at `pack`, with what the model may see already in input/
    (so its documents show while the pipeline runs); returns (id, folder). PackError when the task is not usable."""
    with lock:
        while True:
            rid = datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(2)
            path = storage_root() / rid
            if not path.exists():
                break
        path.mkdir(parents=True)
        try:
            copy_visible(pack, task, path / 'input')
        except PackError:
            shutil.rmtree(path)
            raise
        created = now()
        write_json(path / 'status.json', {'id': rid, 'name': name, 'created': created, 'state': 'queued', 'state_since': created, 'error': None,
                                          'warnings': [], 'pack': pack_id, 'task': task, 'pack_path': str(pack)})  # fmt: skip
    return rid, path


def documents(path: Path) -> list[Path]:
    """The norm documents of a run in reading order (pack.json `docs`)."""
    docs = path / 'input' / 'docs'
    order = read_json(path / 'input' / 'pack.json').get('docs', [])
    return [docs / name for name in order if (docs / name).is_file()]


def document(path: Path, name: str) -> Path:
    """A norm document of a run by its file name; KeyError when there is none such."""
    found = next((p for p in documents(path) if p.name == name), None)
    if found is None:
        raise KeyError(name)
    return found


def policy(path: Path) -> str | None:
    """The current policy of a run; None while there is none (still running, or the answer had no policy)."""
    file = path / 'policy.rego'
    return file.read_text(encoding='utf-8') if file.is_file() else None


def save_policy(path: Path, text: str) -> int:
    """Store `text` as a new version of the run's policy and make it the current one; returns its number."""
    with lock:
        folder = path / 'versions'
        folder.mkdir(exist_ok=True)
        current = path / 'policy.rego'
        if not policy_versions(path) and current.is_file():
            shutil.copyfile(current, folder / '01.rego')
        number = len(policy_versions(path)) + 1
        (folder / f'{number:02d}.rego').write_text(text, encoding='utf-8')
        current.write_text(text, encoding='utf-8')
        return number


def reverify(path: Path) -> None:
    """Verify the current policy version again with the verify stage: check.json and citations.json for it."""
    with lock:
        if current_version(path) is None:
            raise ValueError('the run has no policy to verify')
        verify_policy(path)


def progress(path: Path, status: dict, stages: list[str]) -> dict | None:
    """Where a running run is, from the files its stages left so far: `stage`, the stage going on (the first of
    `stages`, in run order, without a record in stages/); `stages`, all of them; `turn`, the number of the model turn
    while the generate stage goes on, and `max_turns`, the most it may take there; `answer`, that turn's answer so far,
    and `reasoning`, how many characters of reasoning the model sent in it (each None until the provider streams
    some). None when the run is not running."""
    if status.get('state') != 'running':
        return None
    recorded = {p.stem.split('-', 1)[-1] for p in (path / 'stages').glob('*.json')}
    stage = next((s for s in stages if s not in recorded), None)
    generating = stage == 'generate'
    turns = sorted(p for p in (path / 'turns').glob('*') if p.is_dir()) if generating else []
    answer = read_text(turns[-1] / 'answer.partial.md') if turns else None
    reasoning = read_text(turns[-1] / 'reasoning.partial.json') if turns else None
    return {'stage': stage, 'stages': stages, 'turn': len(turns) or None, 'max_turns': MAX_TURNS if generating else None,
            'answer': answer, 'reasoning': json.loads(reasoning)['characters'] if reasoning else None}  # fmt: skip


def read_text(path: Path) -> str | None:
    """The text of a file that may go any moment (a partial answer); None when it is not there."""
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return None


def verification(path: Path) -> dict:
    """The verification results of a run: `check`, the check of the policy ({passed, feedback}: check.json after a
    re-verify, else the check of the last turn's answer, turns/NN/check.json); `citations`, the citation map
    (citations.json); `warnings`, one line per invalid citation; `version`, the policy version they belong to. Each
    None (warnings empty) while there is none."""
    rechecked = path / 'check.json'
    checks = [rechecked] if rechecked.is_file() else sorted((path / 'turns').glob('*/check.json'))
    check = read_json(checks[-1]) if checks else None
    citations = read_json(path / 'citations.json') if (path / 'citations.json').is_file() else None
    number = check.pop('version', 1) if check else 1 if citations else None
    return {'check': check, 'citations': citations, 'warnings': warnings(citations['rules']) if citations else [], 'version': number}


def start(rid: str, config: Config | None = None) -> None:
    """Run the pipeline (`config`, default config/pipeline.yaml) on the run in the background; the run goes to done (or error)."""
    _executor.submit(_run_pipeline, rid, config)


def _run_pipeline(rid: str, config: Config | None) -> None:
    try:
        update_status(rid, state='running')
        status = read_status(rid)
        request = RunRequest(run_dir=run_dir(rid), pack=Path(status['pack_path']), task=status['task'])
        run_pipeline(request, config or load_config())
    except Exception as error:  # noqa: BLE001 - shown to the user
        update_status(rid, state='error', error=f'{type(error).__name__}: {error}'[:2000])
        return
    update_status(rid, state='done', error=None)


def recover_interrupted() -> None:
    for status in list_runs():
        if status.get('state') in ACTIVE:
            update_status(status['id'], state='error', error=INTERRUPTED)
