"""The HTTP API: list and upload norm packs, start a run on a task, poll it, read the policy and the norm documents.

The model is the file provider (a prepared answer on disk), so no network and no API key.
"""

import shutil
import time

import pytest
from fastapi.testclient import TestClient

from alquist_trace.api import create_app
from alquist_trace.api import runs as runs_module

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
            'origin': 'bundled',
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
    assert (uploaded.json()['id'], uploaded.json()['origin']) == ('my_pack', 'uploaded')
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
    rid, _ = runs_module.create_run('left behind', DEMO, 't1_loan', DEMO.name)
    runs_module.update_status(rid, state='running')
    with TestClient(create_app()) as api:
        run = api.get(f'/api/runs/{rid}').json()
    assert run['state'] == 'error' and run['error'] == runs_module.INTERRUPTED


def done_run(api):
    return finished(api, api.post('/api/runs', json={'pack': 'demo_equipment_harbourlight', 'task': 't1_loan'}).json()['id'])


def test_a_saved_edit_is_a_new_version_and_the_current_policy_from_then_on(api, opa_binary):
    run = done_run(api)
    assert run['version'] == 1  # the generated policy
    edited = POLICY.replace('else := 2000', 'else := 2500')

    saved = api.post(f'/api/runs/{run["id"]}/versions', json={'policy': edited})

    assert saved.status_code == 200
    assert (saved.json()['version'], saved.json()['policy']) == (2, edited)
    again = api.get(f'/api/runs/{run["id"]}').json()  # what a reload of the page reads
    assert (again['version'], again['policy']) == (2, edited)
    third = api.post(f'/api/runs/{run["id"]}/versions', json={'policy': POLICY}).json()
    assert (third['version'], third['policy']) == (3, POLICY)


def test_re_verify_checks_the_latest_version_and_reports_failing_examples_and_citation_warnings(api, opa_binary):
    run = done_run(api)
    edited = POLICY.replace('else := 2000', 'else := 3000').replace(
        'violations contains "2.1" if input.days > max_days',
        '# [[01_equipment_policy.md:15-15]] "A loan of Equipment shall not exceed 14 calendar days."\n'
        'violations contains "2.1" if input.days > max_days\n\n'
        '# [[01_equipment_policy.md:19-19]] "Loans are free of charge on weekends."\n'
        'free_weekend if input.weekend',
    )
    api.post(f'/api/runs/{run["id"]}/versions', json={'policy': edited})
    assert api.get(f'/api/runs/{run["id"]}').json()['verification']['version'] == 1  # still the generated policy's results

    verified = api.post(f'/api/runs/{run["id"]}/verify')

    assert verified.status_code == 200
    verification = verified.json()['verification']
    assert verification['version'] == 2
    assert verification['check']['passed'] is False
    assert '- Example 2: violations: got [], expected ["2.3"]' in verification['check']['feedback']
    statuses = {r['head']: [c['status'] for c in r['citations']] for r in verification['citations']['rules']}
    assert statuses['violations contains "2.1" if input.days > max_days'] == ['valid'] and statuses['free_weekend if input.weekend'] == ['invalid']
    assert len(verification['warnings']) == 1 and 'free_weekend' in verification['warnings'][0]
    assert api.get(f'/api/runs/{run["id"]}').json()['verification'] == verification  # kept for a reload


def test_re_verify_reports_a_compile_error_and_a_passing_edit_clears_it(api, opa_binary):
    run = done_run(api)
    api.post(f'/api/runs/{run["id"]}/versions', json={'policy': POLICY.replace('allow if count(violations) == 0', 'allow if {')})

    broken = api.post(f'/api/runs/{run["id"]}/verify').json()['verification']
    assert broken['check']['passed'] is False and 'rego_parse_error' in broken['check']['feedback']
    assert broken['warnings'] == []

    api.post(f'/api/runs/{run["id"]}/versions', json={'policy': POLICY})
    fixed = api.post(f'/api/runs/{run["id"]}/verify').json()['verification']
    assert (fixed['version'], fixed['check']) == (3, {'passed': True, 'feedback': None})


def test_download_returns_the_latest_policy_version_as_a_rego_file(api, opa_binary):
    run = done_run(api)
    assert api.get(f'/api/runs/{run["id"]}/policy.rego').text == POLICY
    edited = POLICY + '\n# reviewed\n'
    api.post(f'/api/runs/{run["id"]}/versions', json={'policy': edited})

    download = api.get(f'/api/runs/{run["id"]}/policy.rego')

    assert download.status_code == 200 and download.text == edited
    assert 'attachment' in download.headers['content-disposition'] and 't1_loan.rego' in download.headers['content-disposition']


def test_a_run_without_a_policy_or_still_going_cannot_be_edited_verified_or_downloaded(api, monkeypatch, tmp_path):
    monkeypatch.setenv('LLM_ANSWER_FILE', str(tmp_path / 'missing.md'))
    failed = done_run(api)['id']
    assert api.get(f'/api/runs/{failed}/policy.rego').status_code == 404
    assert api.post(f'/api/runs/{failed}/verify').status_code == 409
    rid, _ = runs_module.create_run('waiting', DEMO, 't1_loan', DEMO.name)  # queued, never started
    assert api.post(f'/api/runs/{rid}/versions', json={'policy': POLICY}).status_code == 409
    assert api.post(f'/api/runs/{rid}/verify').status_code == 409
    assert api.post('/api/runs/nope/versions', json={'policy': POLICY}).status_code == 404


def test_the_api_is_described_by_its_openapi_schema(api):
    assert api.get('/api/health').json() == {'ok': True}
    paths = api.get('/openapi.json').json()['paths']
    assert {'/api/packs', '/api/runs', '/api/runs/{rid}', '/api/runs/{rid}/documents/{name}'} <= set(paths)
    assert {'/api/runs/{rid}/versions', '/api/runs/{rid}/verify', '/api/runs/{rid}/policy.rego'} <= set(paths)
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


def test_a_running_run_says_which_stage_it_is_in_and_which_model_turn(api):
    stages = ['load', 'retrieve', 'generate', 'verify']
    rid, path = runs_module.create_run('going', DEMO, 't1_loan', DEMO.name)
    runs_module.update_status(rid, state='running')
    expected = {'stage': 'load', 'stages': stages, 'turn': None, 'max_turns': None, 'answer': None, 'reasoning': None}
    assert api.get(f'/api/runs/{rid}').json()['progress'] == expected

    (path / 'stages').mkdir()
    for record in ('01-load.json', '02-retrieve.json'):  # what the stages that finished leave behind
        (path / 'stages' / record).write_text('{}', encoding='utf-8')
    (path / 'turns' / '01').mkdir(parents=True)
    (path / 'turns' / '02').mkdir()

    expected = {'stage': 'generate', 'stages': stages, 'turn': 2, 'max_turns': 4, 'answer': None, 'reasoning': None}
    assert api.get(f'/api/runs/{rid}').json()['progress'] == expected
    runs_module.update_status(rid, state='done')
    assert api.get(f'/api/runs/{rid}').json()['progress'] is None


def test_a_running_run_gives_the_answer_of_the_current_turn_so_far_and_how_much_the_model_reasoned(api):
    rid, path = runs_module.create_run('going', DEMO, 't1_loan', DEMO.name)
    runs_module.update_status(rid, state='running')
    (path / 'stages').mkdir()
    for record in ('01-load.json', '02-retrieve.json'):
        (path / 'stages' / record).write_text('{}', encoding='utf-8')
    first, second = path / 'turns' / '01', path / 'turns' / '02'
    first.mkdir(parents=True)
    (first / 'answer.md').write_text('The first answer', encoding='utf-8')
    second.mkdir()
    (second / 'reasoning.partial.json').write_text('{"characters": 1200}', encoding='utf-8')

    progress = api.get(f'/api/runs/{rid}').json()['progress']
    assert (progress['turn'], progress['answer'], progress['reasoning']) == (2, None, 1200)  # still thinking

    (second / 'answer.partial.md').write_text('Here you go.\n\n```rego\npackage harbour', encoding='utf-8')
    progress = api.get(f'/api/runs/{rid}').json()['progress']
    assert (progress['answer'], progress['reasoning']) == ('Here you go.\n\n```rego\npackage harbour', 1200)

    runs_module.update_status(rid, state='done')
    assert api.get(f'/api/runs/{rid}').json()['progress'] is None
