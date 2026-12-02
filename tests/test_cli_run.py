"""The whole pipeline from the CLI: a norm pack and a task go in, a run folder with the policy comes out.

The model is a scripted fake registered as a provider; the policy it answers with is evaluated on real OPA.
No network, no API key.
"""

import json

import pytest

from alquist_trace import cli, opa, providers
from alquist_trace.providers import Reply

from .conftest import DEMO, REPO

TASK = DEMO / 'tasks' / 't1_loan'
POLICY = (TASK / 'reference.rego').read_text(encoding='utf-8')


class FakeModel:
    """Answers every prompt with the demo task's reference policy inside some prose."""

    calls: list[list[dict]] = []

    def __init__(self, **options):
        pass

    def complete(self, messages):
        FakeModel.calls.append(messages)
        return Reply(text=f'Here is the policy.\n\n```rego\n{POLICY}```\n\nIt implements 2.1-2.4.', model='fake', stop='stop')


class NoModel:
    def __init__(self, **options):
        pass

    def complete(self, messages):
        raise AssertionError('the model must not be called')


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    monkeypatch.setattr(providers, 'PROVIDERS', dict(providers.PROVIDERS))
    providers.register('fake', FakeModel)
    providers.register('none', NoModel)
    FakeModel.calls = []
    monkeypatch.setenv('LLM_PROVIDER', 'fake')


def prompt_text(run_dir) -> str:
    return '\n'.join(m['content'] for m in json.loads((run_dir / 'prompt.json').read_text(encoding='utf-8')))


def test_a_run_on_the_demo_pack_writes_a_policy_that_opa_evaluates(tmp_path, opa_binary, capsys):
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir)]) == 0

    policy = (run_dir / 'policy.rego').read_text(encoding='utf-8')
    assert policy == POLICY
    examples = json.loads((TASK / 'examples.json').read_text(encoding='utf-8'))
    got = opa.evaluate(policy, 'harbourlight.equipment.loan', examples[1]['input'])
    assert (got['allow'], got['violations']) == (False, ['2.3'])
    assert 'Here is the policy.' in (run_dir / 'answer.md').read_text(encoding='utf-8')
    assert len(FakeModel.calls) == 1
    assert str(run_dir) in capsys.readouterr().out


def test_the_run_folder_keeps_the_inputs_the_model_saw_and_never_the_hidden_tests(tmp_path):
    run_dir = tmp_path / 'run'
    cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir)])

    names = {p.relative_to(run_dir / 'input').as_posix() for p in (run_dir / 'input').rglob('*') if p.is_file()}
    assert names == {
        'pack.json',
        'docs/01_equipment_policy.md',
        'docs/02_definitions.md',
        'docs/03_memo_2026_05.md',
        'task/task.md',
        'task/task.json',
        'task/input_schema.json',
        'task/examples.json',
    }
    prompt = prompt_text(run_dir)
    assert 'fifteen_days_fixed_term' not in prompt  # a hidden test name
    assert 'violations contains' not in prompt  # nothing of the reference policy


def test_the_prompt_numbers_the_lines_of_every_norm_document_and_states_the_task(tmp_path):
    run_dir = tmp_path / 'run'
    cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir)])

    prompt = prompt_text(run_dir)
    policy_lines = (DEMO / 'docs' / '01_equipment_policy.md').read_text(encoding='utf-8').splitlines()
    clause = next(i for i, line in enumerate(policy_lines, 1) if line.startswith('2.2 '))
    assert f'{clause}│ 2.2 As an exception to 2.1' in prompt
    for name in ('01_equipment_policy.md', '02_definitions.md', '03_memo_2026_05.md'):
        assert f'file="{name}"' in prompt
    assert 'package harbourlight.equipment.loan' in prompt
    assert '"manager_approved"' in prompt  # the input schema
    assert '"item_value": 2500' in prompt  # a public example
    assert '`violations`' in prompt  # the output contract


def test_the_prompt_contains_the_rego_reference_card(tmp_path):
    run_dir = tmp_path / 'run'
    cli.main(['run', str(DEMO), 't2_return', '--run-dir', str(run_dir), '--dry-run'])

    prompt = prompt_text(run_dir)
    card = (REPO / 'src' / 'alquist_trace' / 'rego_reference.md').read_text(encoding='utf-8').strip()
    assert card.startswith('# Rego v1 reference card')
    assert card in prompt
    assert prompt.index('# Rego v1 reference card') < prompt.index('# Output contract')


def test_a_dry_run_writes_the_prompt_and_calls_no_model(tmp_path, monkeypatch):
    monkeypatch.setenv('LLM_PROVIDER', 'none')
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--dry-run']) == 0

    assert 'Harbourlight' in prompt_text(run_dir)
    assert (run_dir / 'prompt.md').is_file()
    assert not (run_dir / 'answer.md').exists() and not (run_dir / 'policy.rego').exists()


def test_single_steps_run_on_their_own(tmp_path):
    run_dir = tmp_path / 'run'

    assert cli.main(['load', str(DEMO), 't1_loan', str(run_dir)]) == 0
    assert (run_dir / 'input' / 'task' / 'task.json').is_file()
    assert not (run_dir / 'prompt.json').exists()

    assert cli.main(['generate', str(run_dir)]) == 0
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == POLICY
    assert (run_dir / 'stages' / '03-generate.json').is_file()


def test_an_answer_without_a_policy_leaves_no_policy_file(tmp_path, monkeypatch):
    class Chatty(FakeModel):
        def complete(self, messages):
            return Reply(text='I would need more information.', model='fake', stop='stop')

    providers.register('chatty', Chatty)
    run_dir = tmp_path / 'run'

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--provider', 'chatty']) == 0

    assert (run_dir / 'answer.md').read_text(encoding='utf-8') == 'I would need more information.'
    assert not (run_dir / 'policy.rego').exists()
    record = json.loads((run_dir / 'stages' / '03-generate.json').read_text(encoding='utf-8'))
    assert record['data']['has_policy'] is False


def test_an_unknown_task_is_reported_with_the_tasks_of_the_pack(tmp_path, capsys):
    assert cli.main(['run', str(DEMO), 'nope', '--run-dir', str(tmp_path / 'run')]) == 2
    assert 't1_loan' in capsys.readouterr().err


def test_verify_checks_the_policy_like_the_feedback_loop_and_its_citations(tmp_path, opa_binary, capsys):
    run_dir = tmp_path / 'run'
    assert cli.main(['load', str(DEMO), 't1_loan', str(run_dir)]) == 0
    # example 2 expects violations ["2.3"] (item_value 2500, no approval); a threshold of 3000 lets it through
    wrong = POLICY.replace('else := 2000', 'else := 3000')
    (run_dir / 'policy.rego').write_text(wrong, encoding='utf-8')
    capsys.readouterr()

    assert cli.main(['verify', str(run_dir)]) == 0

    check = json.loads((run_dir / 'check.json').read_text(encoding='utf-8'))
    assert check['passed'] is False and '- Example 2: violations: got [], expected ["2.3"]' in check['feedback']
    assert check['version'] == 1
    assert (run_dir / 'citations.json').is_file()
    verified = json.loads(capsys.readouterr().out)['stages']['verify']
    assert verified['passed'] is False and 'Example 2' in verified['feedback']

    (run_dir / 'policy.rego').write_text(POLICY.replace('allow if count', 'allow if count('), encoding='utf-8')
    assert cli.main(['verify', str(run_dir)]) == 0
    check = json.loads((run_dir / 'check.json').read_text(encoding='utf-8'))
    assert check['passed'] is False and 'opa check' in check['feedback']
