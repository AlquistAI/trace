"""What the model hears back after an answer: what a developer with `opa` and the task's public examples would see.

The policy is read from the answer and checked in order (check_policy, also how the review web re-verifies an
edited policy): no policy -> ask for one; `opa check` fails -> the
compiler's message; wrong package -> say so; otherwise every public example (already in the prompt) is evaluated
and each wrong or undefined rule value is reported. Hidden tests are never used.
"""

from __future__ import annotations

from .evaluate import check_cases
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
    checked = check_cases(policy, task.package, {o['name']: o for o in task.meta['outputs']}, task.examples)
    if checked.status == 'compile_error':
        return f'`opa check policy.rego` failed:\n\n```\n{checked.error[:MAX_ERROR]}\n```'
    if checked.status == 'wrong_package':
        return f'The policy declares `package {checked.package}`, but the task requires `package {task.package}`.'
    if not checked.failures:
        return None
    problems = [f'- Example {i + 1}: {p[:MAX_ERROR]}' for i, found in checked.failures for p in found]
    return 'The policy compiles, but evaluating it on the examples from the task gives wrong results:\n\n' + '\n'.join(problems)
