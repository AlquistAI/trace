"""HTTP API of the review web (FastAPI): routes, request validation and the mapping of errors to status codes.

  uv run uvicorn alquist_trace.api:app --port 8000      # interactive docs at /docs, schema at /openapi.json

Runs live on disk (jobs.py). When the built client exists (web/dist, or $TRACE_WEB_DIST), it is served from the
same origin; in development Vite serves the client and proxies /api here.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from ..pipeline import Config
from . import jobs

REPO = Path(__file__).resolve().parents[3]


class Run(BaseModel):
    id: str
    name: str
    created: str
    state: jobs.RunState
    state_since: str
    error: str | None = None
    warnings: list[str] = []


class Document(BaseModel):
    name: str
    lines: int


def load_env(path: Path) -> None:
    """KEY=VALUE lines of a .env file into the environment; variables already set win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key and not key.startswith('#'):
            os.environ.setdefault(key.strip(), value.strip().strip('"\''))


def found(rid: str) -> Path:
    try:
        return jobs.run_dir(rid)
    except KeyError:
        raise HTTPException(404, f'run not found: {rid}') from None


def web_dist() -> Path:
    return Path(os.environ.get('TRACE_WEB_DIST') or REPO / 'web' / 'dist')


def create_app(config: Config | None = None) -> FastAPI:
    """The application; `config` replaces config/pipeline.yaml (tests)."""

    @asynccontextmanager
    async def lifespan(app):
        load_env(Path('.env'))
        jobs.recover_interrupted()
        yield

    app = FastAPI(title='Alquist Trace', lifespan=lifespan)

    @app.get('/api/health')
    def health() -> dict:
        return {'ok': True}

    @app.get('/api/runs')
    def list_runs() -> list[Run]:
        """All runs, newest first."""
        return [Run(**s) for s in jobs.list_runs()]

    @app.post('/api/runs')
    def create_run(files: Annotated[list[UploadFile], File()], name: Annotated[str | None, Form()] = None) -> Run:
        """Upload norm documents (Markdown) and start a run on them. Other files become warnings; 422 when none is Markdown."""
        accepted, warnings = [], []
        for upload in files:
            base, ok = jobs.document_name(upload.filename)
            if ok:
                accepted.append((base, upload))
            elif base:
                warnings.append(f'{base}: not a Markdown document')
        if not accepted:
            raise HTTPException(422, 'no Markdown document (.md) in the upload')
        title = (name or '').strip() or accepted[0][0]
        rid, path = jobs.create_run(title, warnings)
        for base, upload in accepted:
            jobs.save_document(path, base, upload.file)
        jobs.start(rid, config)
        return Run(**jobs.read_status(rid))

    @app.get('/api/runs/{rid}')
    def get_run(rid: str) -> Run:
        """Status of a run, polled by the client while it runs."""
        try:
            return Run(**jobs.read_status(rid))
        except KeyError:
            raise HTTPException(404, f'run not found: {rid}') from None

    @app.get('/api/runs/{rid}/documents')
    def list_documents(rid: str) -> list[Document]:
        """The norm documents of a run with their number of lines."""
        return [Document(name=p.name, lines=len(p.read_text(encoding='utf-8').splitlines())) for p in jobs.documents(found(rid))]

    @app.get('/api/runs/{rid}/documents/{name}', response_class=PlainTextResponse)
    def get_document(rid: str, name: str):
        """Text of a norm document: the lines citations point to (1-based)."""
        try:
            path = jobs.document(found(rid), name)
        except KeyError:
            raise HTTPException(404, f'no document {name}') from None
        return PlainTextResponse(path.read_text(encoding='utf-8'), media_type='text/plain; charset=utf-8')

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
