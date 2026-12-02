"""HTTP API of the review web (FastAPI): routes, request validation and the mapping of errors to status codes.

  uv run uvicorn alquist_trace.api:app --port 8000      # interactive docs at /docs, schema at /openapi.json

Runs live on disk (runs.py). When the built client exists (web/dist, or $TRACE_WEB_DIST), it is served from the
same origin; in development Vite serves the client and proxies /api here.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .. import REPO
from ..citations.rego import Status
from ..env import load_env
from ..files import current_version
from ..packs import PackError, task_ids, task_meta
from ..pipeline import Config, load_config
from . import catalogue, runs


class Run(BaseModel):
    id: str
    name: str
    created: str
    state: runs.RunState
    state_since: str
    error: str | None = None
    warnings: list[str] = []
    pack: str | None = Field(default=None, description='The id of the norm pack.')
    task: str | None = Field(default=None, description='The id of the task.')


class StartRun(BaseModel):
    pack: str = Field(description='The id of a norm pack (GET /api/packs).')
    task: str = Field(description='The id of a task of that pack.')
    name: str | None = Field(default=None, description='A name for the run; default the title of the task.')


class TaskInfo(BaseModel):
    id: str
    title: str


class Pack(BaseModel):
    id: str
    title: str
    organisation: str = ''
    origin: catalogue.Origin = Field(description='Where the pack comes from: bundled with the app or uploaded.')
    tasks: list[TaskInfo]


class Edit(BaseModel):
    policy: str = Field(description='The full text of the edited policy.')


class Document(BaseModel):
    name: str
    lines: int


class Check(BaseModel):
    passed: bool = Field(description='The answer had a policy that compiles, declares the package and passes the public examples.')
    feedback: str | None = Field(default=None, description='What failed, as sent back to the model; null when it passed.')


class Citation(BaseModel):
    document: str = Field(description='The cited norm document; empty for a malformed citation.')
    from_: int = Field(alias='from', description='First line (1-based) where the quote is; repaired when needed.')
    to: int = Field(description='Last line (1-based) where the quote is.')
    cited_from: int = Field(description='First line as the policy cites it.')
    cited_to: int = Field(description='Last line as the policy cites it.')
    quote: str = Field(description='The quoted text; for a valid or repaired citation the exact text of those lines.')
    status: Literal[Status.VALID, Status.REPAIRED, Status.INVALID]
    reason: str = Field(default='', description='Why the citation is invalid or how it was repaired.')


class RuleCitations(BaseModel):
    rule: str = Field(description='The name of the rule.')
    head: str = Field(description='The first line of the rule.')
    line: int = Field(description='The 1-based line of the policy where the rule starts.')
    status: Status = Field(description='The worst status of its citations; uncited without any.')
    citations: list[Citation]


class CitationMap(BaseModel):
    rules: list[RuleCitations] = Field(description='Every rule of the policy, in order.')


class Verification(BaseModel):
    check: Check | None = Field(
        default=None, description='The check of the policy: of the last answer, or of the version re-verified last; null before any.'
    )
    citations: CitationMap | None = Field(default=None, description='The citation map; null without a policy.')
    warnings: list[str] = Field(default_factory=list, description='One line per invalid citation, in policy order.')
    version: int | None = Field(default=None, description='The policy version these results are for; null before any.')


class Progress(BaseModel):
    stage: str | None = Field(description='The stage going on; null between the last stage and the end of the run.')
    stages: list[str] = Field(description='The stages of the pipeline in run order.')
    turn: int | None = Field(default=None, description='The model turn going on (1-based) while the stage is generate.')
    max_turns: int | None = Field(default=None, description='The most model turns the generate stage takes; null in other stages.')
    answer: str | None = Field(default=None, description="The current turn's answer so far, while the model writes it; null before it starts.")
    reasoning: int | None = Field(
        default=None, description='Characters of reasoning the model sent in the current turn, when the server sends reasoning apart; else null.'
    )


class RunDetail(Run):
    documents: list[Document] = Field(description='The norm documents in reading order; their text: GET /api/runs/{id}/documents/{name}.')
    policy: str | None = Field(description='The current policy; null while there is none.')
    version: int | None = Field(description='The number of the current policy version (1: as generated); null without a policy.')
    verification: Verification = Field(description='The verification results of the current policy.')
    progress: Progress | None = Field(default=None, description='Where the run is while it is running; null otherwise.')


def found(rid: str) -> Path:
    try:
        return runs.run_dir(rid)
    except KeyError:
        raise HTTPException(404, f'run not found: {rid}') from None


def finished_run(rid: str) -> tuple[Path, dict]:
    """Folder and status of a run that is no longer going: 404 unknown, 409 queued or running."""
    path = found(rid)
    status = runs.read_status(rid)
    if status['state'] in runs.ACTIVE:
        raise HTTPException(409, f'run {rid} is still {status["state"]}')
    return path, status


def detail(status: dict, path: Path, stages: list[str] | None = None) -> RunDetail:
    """The run as the client sees it; `stages`, the stages of the pipeline, for the progress of a running run."""
    return RunDetail(
        **status,
        progress=runs.progress(path, status, stages or []),
        documents=[Document(name=p.name, lines=len(p.read_text(encoding='utf-8').splitlines())) for p in runs.documents(path)],
        policy=runs.policy(path),
        version=current_version(path),
        verification=runs.verification(path),
    )


def web_dist() -> Path:
    return Path(os.environ.get('TRACE_WEB_DIST') or REPO / 'web' / 'dist')


def create_app(config: Config | None = None) -> FastAPI:
    """The application; `config` replaces config/pipeline.yaml (tests)."""

    @asynccontextmanager
    async def lifespan(app):
        load_env()
        runs.recover_interrupted()
        yield

    app = FastAPI(title='Alquist Trace', lifespan=lifespan)
    stages = list((config or load_config()).stages)

    @app.get('/api/health')
    def health() -> dict:
        return {'ok': True}

    @app.get('/api/packs')
    def list_packs() -> list[Pack]:
        """The norm packs a run can start from with their tasks: bundled ones first, then uploaded ones."""
        return [Pack(**p) for p in catalogue.list_packs()]

    @app.post('/api/packs')
    def upload_pack(files: Annotated[list[UploadFile], File(description='The files of a pack folder, named by their path in it.')]) -> Pack:
        """Upload a norm pack (pack.json, docs/, tasks/<task>/). 422 when it is not a pack,
        409 when a pack with its id exists already."""
        try:
            return Pack(**catalogue.save_upload([(f.filename or '', f.file) for f in files]))
        except FileExistsError as error:
            raise HTTPException(409, str(error)) from None
        except (PackError, ValueError) as error:
            raise HTTPException(422, str(error)) from None

    @app.get('/api/runs')
    def list_runs() -> list[Run]:
        """All runs, newest first."""
        return [Run(**s) for s in runs.list_runs()]

    @app.post('/api/runs')
    def create_run(body: StartRun) -> Run:
        """Start a run on a task of a norm pack in the background; poll GET /api/runs/{id} until it is done or error.
        404 for an unknown pack, 422 for an unknown or incomplete task."""
        try:
            pack = catalogue.find(body.pack)
        except KeyError:
            raise HTTPException(404, f'norm pack not found: {body.pack}') from None
        title = (body.name or '').strip() or (body.task in task_ids(pack) and task_meta(pack, body.task).get('title')) or body.task
        try:
            rid, _ = runs.create_run(title, pack, body.task, body.pack)
        except PackError as error:
            raise HTTPException(422, str(error)) from None
        runs.start(rid, config)
        return Run(**runs.read_status(rid))

    @app.get('/api/runs/{rid}')
    def get_run(rid: str) -> RunDetail:
        """A run: its status (polled by the client while it runs), norm documents, current policy and verification results."""
        try:
            status = runs.read_status(rid)
        except KeyError:
            raise HTTPException(404, f'run not found: {rid}') from None
        return detail(status, found(rid), stages)

    @app.post('/api/runs/{rid}/versions')
    def save_version(rid: str, body: Edit) -> RunDetail:
        """Save an edited policy as a new version of the run; it becomes the current policy. The verification
        results stay those of the version they were made for until POST /api/runs/{id}/verify. 409 while the run is
        still going."""
        path, status = finished_run(rid)
        runs.save_policy(path, body.policy)
        return detail(status, path)

    @app.get('/api/runs/{rid}/documents/{name}', response_class=PlainTextResponse)
    def get_document(rid: str, name: str):
        """Text of a norm document: the lines citations point to (1-based)."""
        try:
            path = runs.document(found(rid), name)
        except KeyError:
            raise HTTPException(404, f'no document {name}') from None
        return PlainTextResponse(path.read_text(encoding='utf-8'), media_type='text/plain; charset=utf-8')

    @app.post('/api/runs/{rid}/verify')
    def verify(rid: str) -> RunDetail:
        """Verify the current policy version again: compile check, package, public examples and the citations.
        409 while the run is still going or when it has no policy."""
        path, status = finished_run(rid)
        try:
            runs.reverify(path)
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        return detail(status, path)

    @app.get('/api/runs/{rid}/policy.rego', response_class=PlainTextResponse)
    def download_policy(rid: str):
        """The current policy version as a file to save, named after the task. 404 while there is no policy."""
        text = runs.policy(found(rid))
        if text is None:
            raise HTTPException(404, f'run {rid} has no policy')
        name = f'{runs.read_status(rid).get("task") or "policy"}.rego'
        return PlainTextResponse(text, media_type='text/plain; charset=utf-8', headers={'Content-Disposition': f'attachment; filename="{name}"'})

    dist = web_dist()
    if (dist / 'index.html').is_file():

        @app.get('/{path:path}', include_in_schema=False)
        def client(path: str):
            """The built client: its files as they are, index.html for every other path (routes of the React app)."""
            if path == 'api' or path.startswith('api/'):
                raise HTTPException(404, 'not found')
            file = (dist / path).resolve()
            if path and file.is_file() and dist.resolve() in file.parents:
                return FileResponse(file)
            return FileResponse(dist / 'index.html', headers={'Cache-Control': 'no-cache'})

    return app
