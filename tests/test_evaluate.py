"""Evaluation from the CLI: run folders go in, a report of the solve rate on the hidden tests and the share of cited
rules with a valid citation comes out, per task and overall.

Run folders are made with the single stages (load, a policy written into the folder, verify), so no model is
involved; the hidden tests run on real OPA.
"""

import json
import re
import shutil
from pathlib import Path

import pytest

from alquist_trace import cli
from alquist_trace.api.runs import save_policy

from .conftest import DEMO
from .test_citations import CITED

ORDERS = Path(__file__).parent / 'fixtures' / 'packs' / 'orders'
REFERENCE = (DEMO / 'tasks' / 't1_loan' / 'reference.rego').read_text(encoding='utf-8')


def make_run(run_dir, policy: str | None, pack=DEMO, task='t1_loan'):
    assert cli.main(['load', str(pack), task, str(run_dir)]) == 0
    if policy is not None:
        (run_dir / 'policy.rego').write_text(policy, encoding='utf-8')
    assert cli.main(['verify', str(run_dir)]) == 0
    return run_dir


def evaluate(capsys, *args) -> dict:
    capsys.readouterr()
    assert cli.main(['eval', '--json', *map(str, args)]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_run_whose_policy_passes_every_hidden_test_of_the_demo_pack_is_solved(tmp_path, opa_binary, capsys):
    run = make_run(tmp_path / 'run', REFERENCE)

    report = evaluate(capsys, run)

    assert report['overall']['runs'] == 1
    assert report['overall']['solved'] == 1
    assert report['overall']['solve_rate'] == 1.0
    assert report['runs'][0]['status'] == 'pass'


def test_a_policy_that_gets_one_hidden_test_wrong_leaves_the_run_unsolved_and_names_the_test(tmp_path, opa_binary, capsys):
    # misses the memo: the threshold stays at 2000 after 2026-06-01
    run = make_run(tmp_path / 'run', REFERENCE.replace('high_value_threshold := 1500 if', 'high_value_threshold := 2000 if'))

    report = evaluate(capsys, run)

    assert report['overall']['solve_rate'] == 0.0
    (scored,) = report['runs']
    assert scored['status'] == 'wrong'
    assert 0 < scored['failed'] < scored['tests'] == 15
    assert 'violations' in scored['first_failure']


def test_citation_validity_is_the_share_of_cited_rules_whose_citations_hold(tmp_path, opa_binary, capsys):
    # CITED: permanent (valid), max_days (valid + repaired), 2.1 (valid) hold; the threshold and 2.3 are invalid;
    # default allow, allow and 2.4 are uncited and don't count
    run = make_run(tmp_path / 'run', CITED)

    report = evaluate(capsys, run)

    assert report['runs'][0]['status'] == 'pass'
    assert (report['overall']['valid_cited_rules'], report['overall']['cited_rules']) == (3, 5)
    assert report['overall']['citation_validity'] == 0.6


def test_a_run_without_a_policy_or_with_a_broken_one_is_unsolved(tmp_path, opa_binary, capsys):
    none = make_run(tmp_path / 'none', None)
    broken = make_run(tmp_path / 'broken', REFERENCE.replace('allow if count', 'allow if count('))
    other = make_run(tmp_path / 'other', REFERENCE.replace('package harbourlight.equipment.loan', 'package loans'))

    report = evaluate(capsys, none, broken, other)

    assert [r['status'] for r in report['runs']] == ['no_policy', 'compile_error', 'wrong_package']
    assert report['overall'] == {
        'runs': 3,
        'solved': 0,
        'solve_rate': 0.0,
        'cited_rules': 0,
        'valid_cited_rules': 0,
        'citation_validity': None,
    }


@pytest.fixture
def checkout(tmp_path):
    """A benchmark checkout outside the repository with the tiny pack of tests/fixtures/packs in its dataset."""
    packs = tmp_path / 'checkout' / 'dataset' / 'packs'
    shutil.copytree(ORDERS, packs / 'orders')
    return packs


def reference(pack, task: str) -> str:
    return (pack / 'tasks' / task / 'reference.rego').read_text(encoding='utf-8')


def test_runs_on_a_pack_outside_the_repository_are_scored_with_its_hidden_tests_given_by_path(tmp_path, checkout, opa_binary, capsys):
    # the hidden tests list set rows and array items in another order than OPA gives them
    pack = checkout / 'orders'
    runs = tmp_path / 'runs'
    make_run(runs / 'a', reference(pack, 't1_lines'), pack, 't1_lines')
    make_run(runs / 'b', reference(pack, 't2_total'), pack, 't2_total')

    by_folder_of_packs = evaluate(capsys, runs, '--packs', checkout)
    by_pack = evaluate(capsys, runs, '--packs', pack)

    for report in (by_folder_of_packs, by_pack):
        assert [r['status'] for r in report['runs']] == ['pass', 'pass']
        assert report['overall']['solve_rate'] == 1.0


def test_a_pack_that_is_not_given_is_reported_by_id(tmp_path, checkout, capsys):
    pack = checkout / 'orders'
    run = make_run(tmp_path / 'run', reference(pack, 't1_lines'), pack, 't1_lines')

    assert cli.main(['eval', str(run)]) == 2

    error = capsys.readouterr().err
    assert 'tiny_orders' in error and '--packs' in error


def test_the_report_shows_solve_rate_and_citation_validity_per_task_and_overall(tmp_path, checkout, opa_binary, capsys):
    pack = checkout / 'orders'
    runs = tmp_path / 'runs'
    cited = '# [[01_order_rules.md:3-3]] "The total of an Order Line is its quantity times its unit price."\n'
    make_run(runs / '1', reference(pack, 't1_lines').replace('lines contains', cited + 'lines contains'), pack, 't1_lines')
    make_run(runs / '2', reference(pack, 't2_total'), pack, 't2_total')
    # a conflict on the empty order: a runtime error in one hidden test, not a crash
    conflict = reference(pack, 't2_total') + '\ntotal := 1 if count(input.items) == 0\n'
    make_run(runs / '3', conflict, pack, 't2_total')

    report = evaluate(capsys, runs, '--packs', checkout)

    tasks = {t['task']: t for t in report['tasks']}
    assert (tasks['t1_lines']['solve_rate'], tasks['t1_lines']['citation_validity']) == (1.0, 1.0)
    assert (tasks['t2_total']['runs'], tasks['t2_total']['solved'], tasks['t2_total']['citation_validity']) == (2, 1, None)
    assert report['runs'][2]['status'] == 'wrong'
    assert report['runs'][2]['first_failure'].startswith('empty: error')
    assert (report['overall']['solved'], report['overall']['runs']) == (2, 3)

    assert cli.main(['eval', str(runs), '--packs', str(checkout)]) == 0
    table = capsys.readouterr().out
    assert re.search(r'tiny_orders\s+t1_lines\s+1\s+1\s+100 %\s+1/1\s+100 %', table)
    assert re.search(r'tiny_orders\s+t2_total\s+2\s+1\s+50 %\s+0/0\s+-', table)
    assert re.search(r'overall\s+3\s+2\s+67 %\s+1/1\s+100 %', table)
    assert 'empty: error' in table


def test_citation_validity_is_that_of_the_current_policy_version_after_a_saved_edit(tmp_path, opa_binary, capsys):
    run = make_run(tmp_path / 'run', REFERENCE)  # verified: every rule uncited
    save_policy(run, CITED)  # the reviewer's edit, not re-verified

    report = evaluate(capsys, run)

    assert (report['overall']['valid_cited_rules'], report['overall']['cited_rules']) == (3, 5)


def test_a_pack_without_an_id_in_pack_json_goes_by_its_folder_name(tmp_path, checkout, opa_binary, capsys):
    pack = checkout / 'orders'
    meta = json.loads((pack / 'pack.json').read_text(encoding='utf-8'))
    del meta['id']
    (pack / 'pack.json').write_text(json.dumps(meta), encoding='utf-8')
    run = make_run(tmp_path / 'run', reference(pack, 't1_lines'), pack, 't1_lines')

    report = evaluate(capsys, run, '--packs', checkout)

    assert (report['runs'][0]['pack'], report['runs'][0]['status']) == ('orders', 'pass')
