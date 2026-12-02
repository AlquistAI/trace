"""The HTTP API: list and upload norm packs, start a run on a task, poll it, read the policy and the norm documents.

The model is the file provider (a prepared answer on disk), so no network and no API key.
"""

import shutil
import time

import pytest
from fastapi.testclient import TestClient

from alquist_trace.api import create_app
from alquist_trace.api import jobs as jobs_module

from .conftest import DEMO

POLICY = (DEMO / 'tasks' / 't1_loan' / 'reference.rego').read_text(encoding='utf-8')


@pytest.fixture
def storage(tmp_path, monkeypatch):
    """Runs in a temporary storage, the demo pack as the only bundled pack, a prepared answer as the model."""
    bundled = tmp_path / 'packs'
    shutil.copytree(DEMO, bundled / DEMO.name)
    answer = tmp_path / 'answer.md'
    answer.write_text(f'The policy:\n\n```rego\n{POLICY}```\n', encoding='utf-8')
    monkeypatch.setenv('TRACE_STORAGE', str(tmp_path / 'storage'))
    monkeypatch.setenv('TRACE_PACKS', str(bundled))
    monkeypatch.setenv('LLM_PROVIDER', 'file')
    monkeypatch.setenv('LLM_ANSWER_FILE', str(answer))
    return tmp_path / 'storage'


@pytest.fixture
def api(storage):
    with TestClient(create_app()) as client:
        yield client


def finished(api, rid, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = api.get(f'/api/runs/{rid}').json()
        if run['state'] in ('done', 'error'):
            return run
        time.sleep(0.02)
    raise AssertionError(f'run {rid} did not finish')


def test_bundled_norm_packs_are_listed_with_their_tasks(api):
    packs = api.get('/api/packs').json()

    assert packs == [
        {
            'id': 'demo_equipment_harbourlight',
            'title': 'Equipment loan and return norms',
            'organisation': 'Harbourlight Studios (fictional)',
            'source': 'bundled',
            'tasks': [{'id': 't1_loan', 'title': 'Equipment loan check'}, {'id': 't2_return', 'title': 'Equipment return check'}],
        }
    ]


def test_a_run_on_a_task_finishes_with_the_policy_and_the_numbered_norm_documents(api, opa_binary):
    created = api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan'})
    assert created.status_code == 200
    assert (created.json()['pack'], created.json()['task']) == ('demo_equipment_harbourlight', 't1_loan')

    run = finished(api, created.json()['id'])

    assert (run['state'], run['error'], run['name']) == ('done', None, 'Equipment loan check')
    assert run['policy'] == POLICY
    assert [d['name'] for d in run['documents']] == ['01_equipment_policy.md', '02_definitions.md', '03_memo_2026_05.md']
    glossary = (DEMO / 'docs' / '02_definitions.md').read_text(encoding='utf-8')
    assert run['documents'][1]['lines'] == len(glossary.splitlines())
    text = api.get(f'/api/runs/{run["id"]}/documents/02_definitions.md')
    assert text.headers['content-type'].startswith('text/plain') and text.text == glossary

    assert run['verification']['check'] == {'passed': True, 'feedback': None}  # the reference policy passes the public examples
    assert run['verification']['citations']['rules']  # the citation map: here every rule is uncited
    assert {r['status'] for r in run['verification']['citations']['rules']} == {'uncited'}


def test_a_run_on_an_unknown_pack_or_task_is_refused_and_leaves_no_run(api):
    assert api.post('/api/runs', json={'pack': 'nope', 'task': 't1_loan'}).status_code == 404
    refused = api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 'nope'})
    assert refused.status_code == 422 and 't1_loan' in refused.json()['detail']  # names the tasks there are
    assert api.get('/api/runs').json() == []


def test_a_failing_model_ends_the_run_in_error_with_the_reason(api, monkeypatch, tmp_path):
    monkeypatch.setenv('LLM_ANSWER_FILE', str(tmp_path / 'missing.md'))
    run = finished(api, api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan'}).json()['id'])
    assert run['state'] == 'error' and 'missing.md' in run['error'] and run['policy'] is None


def pack_files(root, prefix):
    """The files of a pack folder as a browser sends a chosen folder: names relative to the folder's parent."""
    return [
        ('files', (f'{prefix}/{p.relative_to(root).as_posix()}', p.read_bytes(), 'application/octet-stream'))
        for p in sorted(root.rglob('*'))
        if p.is_file()
    ]


def test_an_uploaded_norm_pack_is_listed_and_a_run_on_its_task_finishes(api, tmp_path):
    pack = tmp_path / 'upload'
    shutil.copytree(DEMO, pack)
    meta = (pack / 'pack.json').read_text(encoding='utf-8').replace('"demo_equipment_harbourlight"', '"my_pack"')
    (pack / 'pack.json').write_text(meta, encoding='utf-8')

    uploaded = api.post('/api/packs', files=pack_files(pack, 'my-folder'))

    assert uploaded.status_code == 200
    assert (uploaded.json()['id'], uploaded.json()['source']) == ('my_pack', 'uploaded')
    assert [p['id'] for p in api.get('/api/packs').json()] == ['demo_equipment_harbourlight', 'my_pack']
    run = finished(api, api.post('/api/runs', json={'pack': 'my_pack', 'task': 't1_loan'}).json()['id'])
    assert (run['state'], run['policy']) == ('done', POLICY)


def test_an_upload_that_is_not_a_norm_pack_is_refused(api, tmp_path):
    assert api.post('/api/packs', files=[('files', ('notes/readme.md', b'# hi', 'text/markdown'))]).status_code == 422
    escape = [('files', ('p/pack.json', b'{"id": "x", "docs": ["a.md"]}', 'application/json')), ('files', ('p/../../a.md', b'x', 'text/markdown'))]
    assert api.post('/api/packs', files=escape).status_code == 422
    assert [p['id'] for p in api.get('/api/packs').json()] == ['demo_equipment_harbourlight']


def test_an_upload_whose_id_is_taken_is_refused(api, tmp_path):
    assert api.post('/api/packs', files=pack_files(DEMO, 'again')).status_code == 409


def test_runs_are_listed_newest_first(api):
    first = api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan', 'name': 'first'}).json()['id']
    second = api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan', 'name': 'second'}).json()['id']
    finished(api, first), finished(api, second)
    assert [(r['id'], r['name']) for r in api.get('/api/runs').json()] == [(second, 'second'), (first, 'first')]


def test_unknown_runs_and_documents_are_not_found(api):
    rid = finished(api, api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan'}).json()['id'])['id']
    assert api.get('/api/runs/nope').status_code == 404
    assert api.get('/api/runs/..').status_code == 404
    assert api.get('/api/runs/packs').status_code == 404  # the folder of uploaded packs is not a run
    assert api.get(f'/api/runs/{rid}/documents/missing.md').status_code == 404
    assert api.get(f'/api/runs/{rid}/documents/..%2Fstatus.json').status_code == 404


def test_runs_left_running_by_a_previous_server_are_marked_interrupted(storage):
    rid, _ = jobs_module.create_run('left behind', DEMO, 't1_loan', DEMO.name)
    jobs_module.update_status(rid, state='running')
    with TestClient(create_app()) as api:
        run = api.get(f'/api/runs/{rid}').json()
    assert run['state'] == 'error' and run['error'] == jobs_module.INTERRUPTED


def test_the_api_is_described_by_its_openapi_schema(api):
    assert api.get('/api/health').json() == {'ok': True}
    paths = api.get('/openapi.json').json()['paths']
    assert {'/api/packs', '/api/runs', '/api/runs/{rid}', '/api/runs/{rid}/documents/{name}'} <= set(paths)
    assert set(paths['/api/packs']) == {'get', 'post'} and set(paths['/api/runs']) == {'get', 'post'}


def test_a_run_gives_the_citation_map_of_its_policy_rule_by_rule(api, storage, opa_binary):
    cited = POLICY.replace(
        '# Policy 2.1 and its exception 2.2\n',
        '# [[01_equipment_policy.md:15-15]] "A loan of Equipment shall not exceed 14 calendar days."\n'
        '# [[01_equipment_policy.md:90-91]] "Loans are free of charge."\n',
    )
    (storage.parent / 'answer.md').write_text(f'```rego\n{cited}```\n', encoding='utf-8')

    run = finished(api, api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan'}).json()['id'])

    rule = next(r for r in run['verification']['citations']['rules'] if r['rule'] == 'max_days')
    assert (rule['status'], rule['line']) == ('invalid', cited.splitlines().index('max_days := 30 if permanent') + 1)
    valid, invalid = rule['citations']
    assert (valid['document'], valid['from'], valid['to'], valid['status']) == ('01_equipment_policy.md', 15, 15, 'valid')
    assert (invalid['cited_from'], invalid['cited_to'], invalid['status']) == (90, 91, 'invalid') and invalid['reason']
    schemas = api.get('/openapi.json').json()['components']['schemas']
    assert schemas['Citation']['properties']['status']['enum'] == ['valid', 'repaired', 'invalid']  # typed for clients
