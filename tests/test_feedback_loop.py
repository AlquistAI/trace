"""The feedback loop through the whole pipeline: a scripted fake model answers turn by turn, each answer is checked
with real OPA (compile check, package, public examples) and any failure goes back to the model as the next turn,
up to four turns. Hidden tests never reach a prompt.
"""

import json
import shutil
from pathlib import Path

import pytest

from alquist_trace import cli, providers
from alquist_trace.files import read_json
from alquist_trace.providers import Reply
from alquist_trace.steps import generate as generate_step

from .conftest import DEMO

TASK = DEMO / 'tasks' / 't1_loan'
GOOD = (TASK / 'reference.rego').read_text(encoding='utf-8')
BROKEN = GOOD.replace('allow if count(violations) == 0', 'allow if count(violations) == 0 {')
# example 2 expects violations ["2.3"] (item_value 2500, no approval); a threshold of 3000 lets it through
WRONG = GOOD.replace('else := 2000', 'else := 3000')


class Scripted:
    """Answers each turn with the next of `answers` and records the messages it was sent."""

    answers: list[str] = []
    calls: list[list[dict]] = []

    def __init__(self, **options):
        pass

    def complete(self, messages):
        Scripted.calls.append(messages)
        return Reply(text=f'Here you go.\n\n```rego\n{Scripted.answers.pop(0)}```', model='fake', stop='stop')


@pytest.fixture(autouse=True)
def scripted_model(monkeypatch, opa_binary):
    monkeypatch.setattr(providers, 'PROVIDERS', dict(providers.PROVIDERS))
    providers.register('scripted', Scripted)
    monkeypatch.setenv('LLM_PROVIDER', 'scripted')
    Scripted.calls = []


def run(tmp_path, *answers: str):
    Scripted.answers = list(answers)
    run_dir = tmp_path / 'run'
    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir)]) == 0
    return run_dir


def generated(run_dir) -> dict:
    record = next((run_dir / 'stages').glob('*-generate.json'))
    return json.loads(record.read_text(encoding='utf-8'))['data']


def test_an_answer_that_fails_opa_check_gets_the_compile_error_as_feedback(tmp_path):
    run_dir = run(tmp_path, BROKEN, GOOD)

    assert len(Scripted.calls) == 2
    second = Scripted.calls[1]
    assert second[-2] == {'role': 'assistant', 'content': f'Here you go.\n\n```rego\n{BROKEN}```'}
    assert second[-1]['role'] == 'user'
    assert 'opa check' in second[-1]['content'] and 'rego_parse_error' in second[-1]['content']
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == GOOD
    assert generated(run_dir)['turns'] == 2
    assert generated(run_dir)['passed'] is True


def test_a_wrong_result_on_a_public_example_gets_feedback_naming_the_example(tmp_path):
    run_dir = run(tmp_path, WRONG, GOOD)

    message = Scripted.calls[1][-1]['content']
    assert '- Example 2: violations: got [], expected ["2.3"]' in message
    assert '- Example 2: allow: got true, expected false' in message
    assert 'Example 1' not in message
    assert generated(run_dir)['turns'] == 2 and generated(run_dir)['passed'] is True


def test_public_examples_compare_as_the_hidden_tests_do_unordered_arrays_and_close_numbers_pass(tmp_path):
    pack = tmp_path / 'orders'
    shutil.copytree(Path(__file__).parent / 'fixtures' / 'packs' / 'orders', pack)
    examples = pack / 'tasks' / 't2_total' / 'examples.json'
    two_items = {'items': [{'sku': 'a', 'qty': 1, 'price': 3}, {'sku': 'b', 'qty': 2, 'price': 1}]}
    examples.write_text(json.dumps([{'input': two_items, 'expected': {'total': 5, 'skus': ['a', 'b']}}]), encoding='utf-8')
    # skus is an array<string> "in any order"; the total is off by far less than evaluation tolerates
    Scripted.answers = [
        'package tiny.orders.total\n\ntotal := sum([t | some item in input.items; t := item.qty * item.price]) + 0.0000001\n\nskus := ["b", "a"]\n'
    ]

    assert cli.main(['run', str(pack), 't2_total', '--run-dir', str(tmp_path / 'run')]) == 0

    assert len(Scripted.calls) == 1
    assert generated(tmp_path / 'run')['passed'] is True


def test_a_policy_in_the_wrong_package_gets_feedback_naming_both_packages(tmp_path):
    run(tmp_path, GOOD.replace('package harbourlight.equipment.loan', 'package loan'), GOOD)

    message = Scripted.calls[1][-1]['content']
    assert '`package loan`' in message and '`package harbourlight.equipment.loan`' in message


def test_an_answer_without_a_policy_is_asked_for_one(tmp_path):
    class Chatty(Scripted):
        def complete(self, messages):
            Scripted.calls.append(messages)
            if len(Scripted.calls) == 1:
                return Reply(text='Which clauses matter here?', model='fake', stop='stop')
            return Reply(text=f'```rego\n{GOOD}```', model='fake', stop='stop')

    providers.register('chatty', Chatty)
    run_dir = tmp_path / 'run'
    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--provider', 'chatty']) == 0

    assert 'did not contain a policy' in Scripted.calls[1][-1]['content']
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == GOOD


def test_a_passing_first_answer_ends_the_loop_after_one_turn(tmp_path):
    run_dir = run(tmp_path, GOOD)

    assert len(Scripted.calls) == 1
    assert generated(run_dir)['turns'] == 1 and generated(run_dir)['feedback'] == []


def test_the_loop_stops_after_four_turns_and_keeps_the_last_policy(tmp_path):
    run_dir = run(tmp_path, BROKEN, WRONG, BROKEN, WRONG, GOOD)

    assert len(Scripted.calls) == 4
    assert Scripted.answers == [GOOD]  # the fifth answer was never asked for
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == WRONG
    data = generated(run_dir)
    assert (data['turns'], data['passed'], len(data['feedback'])) == (4, False, 4)
    assert list((run_dir / 'stages').glob('*-verify.json'))  # a failed loop still completes the run


def test_each_turn_keeps_its_prompt_answer_and_check_in_the_run_folder(tmp_path):
    run_dir = run(tmp_path, BROKEN, GOOD)

    first, second = run_dir / 'turns' / '01', run_dir / 'turns' / '02'
    assert json.loads((first / 'prompt.json').read_text(encoding='utf-8')) == Scripted.calls[0]
    assert json.loads((second / 'prompt.json').read_text(encoding='utf-8')) == Scripted.calls[1]
    assert BROKEN in (first / 'answer.md').read_text(encoding='utf-8')
    check = json.loads((first / 'check.json').read_text(encoding='utf-8'))
    assert check['passed'] is False and 'rego_parse_error' in check['feedback']
    assert json.loads((second / 'check.json').read_text(encoding='utf-8')) == {'passed': True, 'feedback': None}
    assert not (run_dir / 'turns' / '03').exists()


def test_hidden_tests_never_appear_in_any_prompt(tmp_path):
    run(tmp_path, BROKEN, WRONG, WRONG, WRONG)

    hidden = json.loads((TASK / 'tests.json').read_text(encoding='utf-8'))
    cases = hidden['cases'] if isinstance(hidden, dict) else hidden
    public = [e['input'] for e in json.loads((TASK / 'examples.json').read_text(encoding='utf-8'))]
    names = [c['name'] for c in cases]
    inputs = [json.dumps(c['input'], indent=1) for c in cases if c['input'] not in public]
    assert names and inputs
    for messages in Scripted.calls:
        text = '\n'.join(m['content'] for m in messages)
        assert not [n for n in names if n in text]
        assert not [i for i in inputs if i in text]


def test_a_whole_run_from_a_compile_error_to_an_evaluated_policy_with_a_repaired_and_an_invalid_citation(tmp_path, capsys):
    # 2.2 is on line 17 of the policy document, not 16 (repaired); nothing says loans are free on weekends (invalid)
    cited = GOOD.replace(
        '# Policy 2.1 and its exception 2.2\n',
        '# [[01_equipment_policy.md:16-16]] "As an exception to 2.1, a Permanent Employee may borrow Equipment for up to 30 calendar days."\n',
    ).replace(
        'violations contains "2.3" if {',
        '# [[01_equipment_policy.md:19-19]] "Loans are free of charge on weekends."\nviolations contains "2.3" if {',
    )

    run_dir = run(tmp_path, BROKEN, cited)

    files = {p.relative_to(run_dir).as_posix() for p in run_dir.rglob('*') if p.is_file()}
    inputs = {f'input/{name}' for name in ('pack.json', 'docs/01_equipment_policy.md', 'docs/02_definitions.md', 'docs/03_memo_2026_05.md')}
    inputs |= {f'input/task/{name}' for name in ('task.md', 'task.json', 'input_schema.json', 'examples.json')}
    turns = {f'turns/{n}/{name}' for n in ('01', '02') for name in ('prompt.json', 'answer.md', 'check.json')}
    stages = {'stages/01-load.json', 'stages/02-retrieve.json', 'stages/03-generate.json', 'stages/04-verify.json'}
    results = {'retrieval.json', 'prompt.json', 'prompt.md', 'answer.md', 'policy.rego', 'check.json', 'citations.json'}
    assert files == inputs | turns | stages | results

    def read(name):
        return json.loads((run_dir / name).read_text(encoding='utf-8'))

    assert 'rego_parse_error' in read('turns/01/check.json')['feedback']
    assert 'rego_parse_error' in read('turns/02/prompt.json')[-1]['content']
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == cited
    assert read('check.json') == {'passed': True, 'feedback': None, 'version': 1}
    by_rule = {r['rule']: r for r in read('citations.json')['rules']}
    repaired = by_rule['max_days']['citations'][0]
    assert (repaired['status'], repaired['cited_from'], repaired['from']) == ('repaired', 16, 17)
    invalid = next(r for r in read('citations.json')['rules'] if r['citations'] and r['rule'] == 'violations')
    assert invalid['citations'][0]['status'] == 'invalid'
    verified = read('stages/04-verify.json')['data']
    assert (verified['passed'], verified['repaired'], verified['invalid']) == (True, 1, 1)
    assert len(verified['warnings']) == 1 and 'violations contains "2.3"' in verified['warnings'][0]

    capsys.readouterr()
    assert cli.main(['eval', '--json', str(run_dir)]) == 0
    (scored,) = json.loads(capsys.readouterr().out)['runs']
    assert (scored['pack'], scored['task'], scored['status']) == ('demo_equipment_harbourlight', 't1_loan', 'pass')
    assert (scored['cited_rules'], scored['valid_cited_rules']) == (2, 1)


class Streaming(Scripted):
    """Streams each answer in two chunks after some reasoning, and notes what the run folder shows in between."""

    run_dir: Path
    seen: list[tuple[str, dict | None]] = []

    def stream(self, messages, on_delta):
        Scripted.calls.append(messages)
        text = f'Here you go.\n\n```rego\n{Scripted.answers.pop(0)}```'
        half = len(text) // 2
        on_delta('', 'Let me think.')
        on_delta(text[:half], '')
        turn = sorted((Streaming.run_dir / 'turns').glob('*'))[-1]
        reasoning = turn / 'reasoning.partial.json'
        Streaming.seen.append(((turn / 'answer.partial.md').read_text(encoding='utf-8'), read_json(reasoning) if reasoning.is_file() else None))
        on_delta(text[half:], '')
        return Reply(text=text, model='fake', stop='stop', usage={'input_tokens': 10, 'output_tokens': 20})


def test_a_streaming_model_shows_its_answer_in_the_run_folder_while_it_writes_and_the_final_files_are_as_before(tmp_path, monkeypatch):
    monkeypatch.setattr(generate_step, 'PARTIAL_EVERY', 0)  # every chunk at once, not at most twice a second
    providers.register('streaming', Streaming)
    run_dir = Streaming.run_dir = tmp_path / 'run'
    Streaming.seen, Scripted.answers = [], [BROKEN, GOOD]

    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir), '--provider', 'streaming']) == 0

    first = f'Here you go.\n\n```rego\n{BROKEN}```'
    assert Streaming.seen[0] == (first[: len(first) // 2], {'characters': len('Let me think.')})
    assert len(Streaming.seen) == 2
    assert not list(run_dir.rglob('*.partial.*'))
    assert (run_dir / 'turns' / '01' / 'answer.md').read_text(encoding='utf-8') == first
    assert (run_dir / 'policy.rego').read_text(encoding='utf-8') == GOOD
    assert generated(run_dir)['usage'] == {'input_tokens': 20, 'output_tokens': 40}
