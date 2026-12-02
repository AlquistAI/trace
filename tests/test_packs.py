"""The bundled norm packs: every task's reference policy passes all of its hidden tests on real OPA."""

import json

import pytest

from alquist_trace import opa

from .conftest import PACKS


def comparable(value):
    """Sets come back from OPA as lists; the order of their elements does not matter."""
    return sorted(value, key=json.dumps) if isinstance(value, list) else value


TASKS = sorted(PACKS.glob('*/tasks/*'))


def test_the_demo_pack_is_bundled():
    assert any(t.parts[-3] == 'demo_equipment_harbourlight' for t in TASKS)


def test_the_demo_pack_has_two_tasks_and_a_glossary():
    demo = [t.name for t in TASKS if t.parts[-3] == 'demo_equipment_harbourlight']
    docs = json.loads((PACKS / 'demo_equipment_harbourlight' / 'pack.json').read_text(encoding='utf-8'))['docs']

    assert len(demo) == 2
    assert 2 <= len(docs) <= 3
    assert any('definitions' in d or 'glossary' in d for d in docs)


@pytest.mark.parametrize('task', TASKS, ids=lambda t: f'{t.parts[-3]}.{t.name}')
def test_the_reference_policy_passes_every_hidden_test(task, opa_binary):
    package = json.loads((task / 'task.json').read_text(encoding='utf-8'))['package']
    policy = (task / 'reference.rego').read_text(encoding='utf-8')
    cases = json.loads((task / 'tests.json').read_text(encoding='utf-8')) + json.loads((task / 'examples.json').read_text(encoding='utf-8'))

    for case in cases:
        got = opa.evaluate(policy, package, case['input'])
        for name, expected in case['expected'].items():
            assert comparable(got.get(name)) == comparable(expected), f'{case.get("name", "example")}: {name}'
