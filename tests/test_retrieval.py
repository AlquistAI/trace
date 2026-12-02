"""Retrieval from the CLI: the prompt holds the clauses retrieved for the task, with their original line numbers,
and the definitions in full; the queries and results are kept in the run folder.

Embeddings come from the offline 'hash' embedder (set for every test in conftest.py); no network.
"""

import json
import shutil

from alquist_trace import cli
from alquist_trace import retrieval as retrieval_module

from .conftest import DEMO
from .test_cli_run import prompt_text


def test_a_run_saves_the_queries_from_the_statement_and_every_schema_field(tmp_path):
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--dry-run']) == 0

    retrieval = json.loads((run_dir / 'retrieval.json').read_text(encoding='utf-8'))
    queries = [q['text'] for q in retrieval['queries']]
    assert any('equipment desk asks the policy' in q for q in queries)  # the task statement
    for field in ('contract', 'months_employed', 'item_value', 'days', 'manager_approved', 'items_held', 'today', 'allow', 'violations'):
        assert any(field in q for q in queries), field
    assert all(isinstance(q['chunks'], list) for q in retrieval['queries'])


def test_the_prompt_holds_the_full_definitions_and_only_the_retrieved_clauses_with_their_line_numbers(tmp_path, monkeypatch):
    run_dir = tmp_path / 'run'
    pack = pack_with_unrelated_annex(tmp_path)
    monkeypatch.setenv('TRACE_RETRIEVAL_TOKENS', '300')

    assert cli.main(['run', str(pack), 't1_loan', '--run-dir', str(run_dir), '--dry-run']) == 0

    prompt = prompt_text(run_dir)
    for n, line in enumerate((DEMO / 'docs' / '02_definitions.md').read_text(encoding='utf-8').splitlines(), 1):
        assert f'{n}│ {line}' in prompt
    policy = (DEMO / 'docs' / '01_equipment_policy.md').read_text(encoding='utf-8').splitlines()
    clause = next(n for n, line in enumerate(policy, 1) if line.startswith('2.2 '))
    assert f'{clause}│ 2.2 As an exception to 2.1' in prompt
    assert 'canteen' not in prompt  # the unrelated annex
    assert 'not shown]' in prompt


def pack_with_unrelated_annex(tmp_path):
    """The demo pack with one more document about something else entirely."""
    pack = tmp_path / 'pack'
    shutil.copytree(DEMO, pack)
    meta = json.loads((pack / 'pack.json').read_text(encoding='utf-8'))
    meta['docs'].append('04_canteen.md')
    (pack / 'pack.json').write_text(json.dumps(meta), encoding='utf-8')
    canteen = ['# Canteen rules', ''] + [f'{i}. The canteen serves soup {i} on weekday {i} at noon.' for i in range(1, 40)]
    (pack / 'docs' / '04_canteen.md').write_text('\n'.join(canteen) + '\n', encoding='utf-8')
    return pack


def test_a_pack_can_name_the_documents_that_always_go_into_the_prompt_in_full(tmp_path, monkeypatch):
    run_dir = tmp_path / 'run'
    pack = pack_with_unrelated_annex(tmp_path)
    meta = json.loads((pack / 'pack.json').read_text(encoding='utf-8'))
    meta['always_include'] = ['04_canteen.md']
    (pack / 'pack.json').write_text(json.dumps(meta), encoding='utf-8')
    monkeypatch.setenv('TRACE_RETRIEVAL_TOKENS', '300')

    cli.main(['run', str(pack), 't1_loan', '--run-dir', str(run_dir), '--dry-run'])

    prompt = prompt_text(run_dir)
    assert '41│ 39. The canteen serves soup 39 on weekday 39 at noon.' in prompt
    assert '<document id="04" file="04_canteen.md" lines="41" shown="all">' in prompt
    assert 'shown="all">\n1│ # Harbourlight Studios — Definitions' not in prompt


def test_without_a_reachable_embedding_model_retrieval_falls_back_to_bm25_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv('TRACE_EMBEDDINGS', 'text-embedding-3-small')
    for key in ('EMBED_API_KEY', 'LLM_API_KEY', 'OPENAI_API_KEY'):
        monkeypatch.setenv(key, '')
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--dry-run']) == 0

    retrieval = json.loads((run_dir / 'retrieval.json').read_text(encoding='utf-8'))
    assert retrieval['embeddings'] == 'none'
    assert 'BM25 only' in retrieval['note']
    assert '2.2 As an exception to 2.1' in prompt_text(run_dir)


def test_retrieval_runs_on_its_own_after_load(tmp_path):
    run_dir = tmp_path / 'run'
    cli.main(['load', str(DEMO), 't1_loan', str(run_dir)])

    assert cli.main(['retrieve', str(run_dir)]) == 0

    assert (run_dir / 'retrieval.json').is_file()
    assert (run_dir / 'stages' / '02-retrieve.json').is_file()
    assert not (run_dir / 'prompt.json').exists()


def test_a_dry_run_calls_no_embedding_model_and_says_so(tmp_path, monkeypatch):
    calls = []

    def remote(texts):
        calls.append(texts)
        return [[1.0] for _ in texts]

    monkeypatch.setitem(retrieval_module.EMBEDDERS, 'remote-model', lambda: remote)
    monkeypatch.setenv('TRACE_EMBEDDINGS', 'remote-model')
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--dry-run']) == 0

    assert calls == []
    retrieval = json.loads((run_dir / 'retrieval.json').read_text(encoding='utf-8'))
    assert retrieval['embeddings'] == 'none' and 'dry run' in retrieval['note']
