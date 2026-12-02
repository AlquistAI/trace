"""What the model hears back after an answer: what a developer with `opa` and the task's public examples would see.

The policy is read from the answer and checked in order: no policy -> ask for one; `opa check` fails -> the
compiler's message; wrong package -> say so; otherwise every public example (already in the prompt) is evaluated
and each wrong or undefined rule value is reported. Hidden tests are never used.
"""

from __future__ import annotations

import json

from . import opa
from .packs import Task
from .prompt import extract_rego

NO_POLICY = 'Your reply did not contain a policy. Reply with the complete policy in a single ```rego code block.'
FOOTER = '\n\nReply with the complete corrected policy in a single ```rego code block.'
MAX_ERROR = 3000  # characters of an OPA message passed on


def feedback(task: Task, answer: str) -> str | None:
    """The next user turn for `answer`, or None when its policy compiles, declares the task's package and gives the
    expected value of every rule on every public example."""
    policy = extract_rego(answer)
    if policy is None:
        return NO_POLICY
    error = opa.check(policy)
    if error:
        return f'`opa check policy.rego` failed:\n\n```\n{error[:MAX_ERROR]}\n```' + FOOTER
    package = opa.package_of(policy)
    if package != task.package:
        return f'The policy declares `package {package}`, but the task requires `package {task.package}`.' + FOOTER
    problems = [f'- Example {i}: {p}' for i, example in enumerate(task.examples, 1) for p in _problems(task, policy, example)]
    if not problems:
        return None
    return 'The policy compiles, but evaluating it on the examples from the task gives wrong results:\n\n' + '\n'.join(problems) + FOOTER


def _problems(task: Task, policy: str, example: dict) -> list[str]:
    try:
        got = opa.evaluate(policy, task.package, example['input'])
    except opa.OpaError as error:
        return [f'evaluation error: {str(error)[:MAX_ERROR]}']
    out = []
    for output in task.meta['outputs']:
        name, expected = output['name'], example['expected'][output['name']]
        if name not in got:
            out.append(f'{name}: undefined, expected {json.dumps(expected)}')
        elif not _same(got[name], expected, output['type']):
            out.append(f'{name}: got {json.dumps(got[name])}, expected {json.dumps(expected)}')
    return out


def _same(got, expected, kind) -> bool:
    """Equal as values of the output type: a set ignores order (OPA returns a set as a list)."""
    if isinstance(kind, str) and kind.startswith('set') and isinstance(got, list) and isinstance(expected, list):
        return sorted(map(_canonical, got)) == sorted(map(_canonical, expected))
    return _canonical(got) == _canonical(expected)


def _canonical(value) -> str:
    return json.dumps(_numbers(value), sort_keys=True)


def _numbers(value):
    """`value` with every whole float as an int, so 1 and 1.0 compare equal (True and 1 stay different)."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, list):
        return [_numbers(v) for v in value]
    if isinstance(value, dict):
        return {k: _numbers(v) for k, v in value.items()}
    return value
