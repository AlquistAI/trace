"""Citations through the whole pipeline: the model answers with a cited policy (scripted fake), the run folder gets a
citation map that says per rule whether each citation is valid, repaired or invalid, and the policy stays valid Rego
for real OPA.
"""

import json
import subprocess

import pytest

from alquist_trace import cli, opa, providers
from alquist_trace.providers import Reply

from .conftest import DEMO

# Line numbers of the demo pack's norm documents (packs/demo_equipment_harbourlight/docs):
#   01_equipment_policy.md  15: "2.1 A loan ... 14 calendar days."   17: "2.2 As an exception to 2.1 ..."
#   02_definitions.md        7-8: "**Permanent Employee** means ..."
CITED = '''package harbourlight.equipment.loan

default allow := false

allow if count(violations) == 0

# Whether the borrower counts as permanent.
# [[02_definitions.md:7-8]] "Permanent Employee** means an Employee on an indefinite contract who has completed at least 3 months of
# employment."
permanent if {
	input.contract == "indefinite"
	input.months_employed >= 3
}

# [[01_equipment_policy.md:15-15]] "A loan of Equipment shall not exceed 14 calendar days."
# [[01_equipment_policy.md:19-19]] "a Permanent Employee may borrow Equipment for up to 30 calendar days"
max_days := 30 if permanent

else := 14

# [[02_definitions.md:12-12]] "whose replacement value is 2,500 EUR or more"
high_value_threshold := 1500 if input.today >= "2026-06-01"

else := 2000

# [[01_equipment_policy.md:15-15]] "shall not exceed 14 calendar days"
violations contains "2.1" if input.days > max_days

# [[01_equipment_policy.md:19-19]] "requires the written consent of the head of the studio"
violations contains "2.3" if {
	input.item_value >= high_value_threshold
	not input.manager_approved
}

violations contains "2.4" if input.items_held + 1 > 3
'''


class Scripted:
    """Answers with the next of `answers`."""

    answers: list[str] = []

    def __init__(self, **options):
        pass

    def complete(self, messages):
        return Reply(text=f'```rego\n{Scripted.answers.pop(0)}```', model='fake', stop='stop')


@pytest.fixture(autouse=True)
def scripted_model(monkeypatch):
    monkeypatch.setattr(providers, 'PROVIDERS', dict(providers.PROVIDERS))
    providers.register('scripted', Scripted)
    monkeypatch.setenv('LLM_PROVIDER', 'scripted')


def run(tmp_path, answer: str) -> dict:
    Scripted.answers = [answer]
    run_dir = tmp_path / 'run'
    assert cli.main(['run', str(DEMO), 't1_loan', '--run-dir', str(run_dir)]) == 0
    return json.loads((run_dir / 'citations.json').read_text(encoding='utf-8'))


def rule(citation_map: dict, head: str) -> dict:
    return next(r for r in citation_map['rules'] if r['head'] == head)


def test_a_citation_with_shifted_line_numbers_but_a_correct_quote_is_repaired(tmp_path):
    cited = run(tmp_path, CITED)

    second = rule(cited, 'max_days := 30 if permanent')['citations'][1]
    assert (second['document'], second['from'], second['to']) == ('01_equipment_policy.md', 17, 17)
    assert (second['cited_from'], second['cited_to']) == (19, 19)
    assert second['status'] == 'repaired'


def test_a_citation_whose_quote_is_not_in_the_norm_document_is_invalid_with_a_reason(tmp_path):
    cited = run(tmp_path, CITED)

    manager = rule(cited, 'violations contains "2.3" if')
    assert manager['status'] == 'invalid'
    assert manager['citations'][0]['status'] == 'invalid'
    assert 'not found' in manager['citations'][0]['reason']


def test_a_near_verbatim_quote_with_a_wrong_number_is_invalid(tmp_path):
    cited = run(tmp_path, CITED)

    threshold = rule(cited, 'high_value_threshold := 1500 if input.today >= "2026-06-01"')['citations'][0]
    assert threshold['status'] == 'invalid'
    assert '2,500' in threshold['reason']


def test_a_quote_over_several_comment_lines_is_valid_and_rules_without_citations_are_uncited(tmp_path):
    cited = run(tmp_path, CITED)

    permanent = rule(cited, 'permanent if')
    assert permanent['status'] == 'valid'
    assert (permanent['citations'][0]['from'], permanent['citations'][0]['to']) == (7, 8)
    assert rule(cited, 'default allow := false')['status'] == 'uncited'
    assert rule(cited, 'violations contains "2.4" if input.items_held + 1 > 3')['status'] == 'uncited'
    assert 'else := 14' not in [r['head'] for r in cited['rules']]  # an else belongs to the rule above it


def test_invalid_citations_are_warnings_and_the_cited_policy_stays_valid_rego(tmp_path, opa_binary):
    run(tmp_path, CITED)
    run_dir = tmp_path / 'run'

    record = json.loads((run_dir / 'stages' / '03-verify.json').read_text(encoding='utf-8'))
    assert len(record['data']['warnings']) == 2
    checked = subprocess.run([str(opa_binary), 'check', str(run_dir / 'policy.rego')], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
    example = json.loads((DEMO / 'tasks' / 't1_loan' / 'examples.json').read_text(encoding='utf-8'))[1]
    got = opa.evaluate((run_dir / 'policy.rego').read_text(encoding='utf-8'), 'harbourlight.equipment.loan', example['input'])
    assert got['violations'] == example['expected']['violations']


def test_a_policy_with_no_citations_still_completes_the_run(tmp_path):
    cited = run(tmp_path, (DEMO / 'tasks' / 't1_loan' / 'reference.rego').read_text(encoding='utf-8'))

    assert cited['rules'] and {r['status'] for r in cited['rules']} == {'uncited'}


def test_verify_runs_alone_on_a_policy_edited_in_the_run_folder(tmp_path):
    run(tmp_path, CITED)
    run_dir = tmp_path / 'run'
    policy = (run_dir / 'policy.rego').read_text(encoding='utf-8')
    (run_dir / 'policy.rego').write_text(
        policy.replace('"requires the written consent of the head of the studio"', '"requires the prior approval"'), encoding='utf-8'
    )

    assert cli.main(['verify', str(run_dir)]) == 0

    cited = json.loads((run_dir / 'citations.json').read_text(encoding='utf-8'))
    assert rule(cited, 'violations contains "2.3" if')['status'] == 'valid'


def test_the_prompt_asks_for_a_citation_comment_above_each_rule(tmp_path):
    run(tmp_path, CITED)

    prompt = (tmp_path / 'run' / 'prompt.md').read_text(encoding='utf-8')
    assert '# [[<document file name>:<from>-<to>]] "<quoted text>"' in prompt
