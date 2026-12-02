"""The HTTP API: create a run from uploaded Markdown documents, poll its background job, read the documents."""

import time

import pytest
from fastapi.testclient import TestClient

from alquist_trace.api import create_app
from alquist_trace.api import jobs as jobs_module
from alquist_trace.pipeline import load_config

from .test_pipeline import TWO_STAGES

TRAVEL = '# Travel policy\n\nEconomy class is required\nfor flights under 6 hours.\n'


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv('TRACE_STORAGE', str(tmp_path / 'storage'))
    return tmp_path / 'storage'


def client(tmp_path, stages='stages: {}\n') -> TestClient:
    path = tmp_path / 'pipeline.yaml'
    path.write_text(stages, encoding='utf-8')
    return TestClient(create_app(config=load_config(path)))


def upload(api, *files, name=None):
    data = {'name': name} if name else {}
    return api.post('/api/runs', files=[('files', (n, text.encode(), 'text/markdown')) for n, text in files], data=data)


def finished(api, rid, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = api.get(f'/api/runs/{rid}').json()
        if run['state'] in ('done', 'error'):
            return run
        time.sleep(0.02)
    raise AssertionError(f'run {rid} did not finish')


def test_a_run_from_uploaded_documents_finishes_and_shows_them_with_line_numbers(storage, tmp_path):
    with client(tmp_path) as api:
        created = upload(api, ('travel.md', TRAVEL), ('glossary.md', 'Manager: a person with reports.\n'), name='Travel')
        assert created.status_code == 200
        run = finished(api, created.json()['id'])

        assert (run['name'], run['state'], run['error']) == ('Travel', 'done', None)
        assert api.get(f'/api/runs/{run["id"]}/documents').json() == [{'name': 'glossary.md', 'lines': 1}, {'name': 'travel.md', 'lines': 4}]
        text = api.get(f'/api/runs/{run["id"]}/documents/travel.md')
        assert text.headers['content-type'].startswith('text/plain') and text.text == TRAVEL


def test_the_run_executes_the_configured_pipeline_in_its_folder(storage, tmp_path):
    with client(tmp_path, TWO_STAGES) as api:
        rid = upload(api, ('input.md', 'a\nb\n')).json()['id']
        assert finished(api, rid)['state'] == 'done'
    assert (storage / rid / 'doubled.txt').read_text(encoding='utf-8') == '4'


def test_a_failing_stage_ends_the_run_in_error_with_the_reason(storage, tmp_path):
    with client(tmp_path, TWO_STAGES) as api:  # stage count needs input.md
        rid = upload(api, ('other.md', 'x\n')).json()['id']
        run = finished(api, rid)
    assert run['state'] == 'error' and 'FileNotFoundError' in run['error']


def test_only_markdown_documents_are_accepted(storage, tmp_path):
    with client(tmp_path) as api:
        mixed = upload(api, ('travel.md', TRAVEL), ('scan.pdf', '%PDF'), ('../../escape.md', 'x'))
        assert mixed.status_code == 200 and mixed.json()['warnings'] == ['scan.pdf: not a Markdown document']
        names = [d['name'] for d in api.get(f'/api/runs/{mixed.json()["id"]}/documents').json()]
        assert names == ['escape.md', 'travel.md']  # folders in an upload name are dropped

        none = upload(api, ('scan.pdf', '%PDF'))
        assert none.status_code == 422


def test_runs_are_listed_newest_first(storage, tmp_path):
    with client(tmp_path) as api:
        first = upload(api, ('a.md', 'a'), name='first').json()['id']
        second = upload(api, ('b.md', 'b'), name='second').json()['id']
        finished(api, first), finished(api, second)
        assert [r['id'] for r in api.get('/api/runs').json()] == [second, first]


def test_unknown_runs_and_documents_are_not_found(storage, tmp_path):
    with client(tmp_path) as api:
        rid = upload(api, ('a.md', 'a')).json()['id']
        finished(api, rid)
        assert api.get('/api/runs/nope').status_code == 404
        assert api.get('/api/runs/..').status_code == 404
        assert api.get(f'/api/runs/{rid}/documents/missing.md').status_code == 404
        assert api.get(f'/api/runs/{rid}/documents/..%2Fstatus.json').status_code == 404


def test_runs_left_running_by_a_previous_server_are_marked_interrupted(storage, tmp_path):
    rid, _ = jobs_module.create_run('left behind')
    jobs_module.update_status(rid, state='running')
    with client(tmp_path) as api:
        run = api.get(f'/api/runs/{rid}').json()
    assert run['state'] == 'error' and run['error'] == jobs_module.INTERRUPTED


def test_health_and_openapi(storage, tmp_path):
    with client(tmp_path) as api:
        assert api.get('/api/health').json() == {'ok': True}
        assert '/api/runs' in api.get('/openapi.json').json()['paths']


def test_an_upload_without_a_task_finishes_with_the_default_pipeline(storage):
    with TestClient(create_app()) as api:
        run = finished(api, upload(api, ('travel.md', TRAVEL)).json()['id'])

    assert (run['state'], run['error']) == ('done', None)
