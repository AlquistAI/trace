"""What the model hears back after an answer: what a developer with `opa` and the task's public examples would see.

The policy is read from the answer and checked in order (check_policy, also how the review web re-verifies an
edited policy): no policy -> ask for one; `opa check` fails -> the
compiler's message; wrong package -> say so; otherwise every public example (already in the prompt) is evaluated
and each wrong or undefined rule value is reported. Hidden tests are never used.
"""

from __future__ import annotations

import json

from . import opa
from .evaluate import same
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
    problem = check_policy(task, policy)
    return None if problem is None else problem + FOOTER


def check_policy(task: Task, policy: str) -> str | None:
    """What is wrong with `policy` (the compiler's message, a wrong package or the public examples it gets wrong),
    or None when there is nothing."""
    error = opa.check(policy)
    if error:
        return f'`opa check policy.rego` failed:\n\n```\n{error[:MAX_ERROR]}\n```'
    package = opa.package_of(policy)
    if package != task.package:
        return f'The policy declares `package {package}`, but the task requires `package {task.package}`.'
    problems = [f'- Example {i}: {p}' for i, example in enumerate(task.examples, 1) for p in _problems(task, policy, example)]
    if not problems:
        return None
    return 'The policy compiles, but evaluating it on the examples from the task gives wrong results:\n\n' + '\n'.join(problems)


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
        elif not same(got[name], expected, output):
            out.append(f'{name}: got {json.dumps(got[name])}, expected {json.dumps(expected)}')
    return out
