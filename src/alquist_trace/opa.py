"""The OPA binary: where it is and how a policy is checked and evaluated with it.

OPA is found as $OPA_BIN, else .tools/opa in the repository (scripts/fetch_opa.sh), else `opa` on PATH. Every call
writes its files into a fresh temporary folder and runs OPA once on them (_run).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from . import REPO

TIMEOUT = 60  # seconds for one OPA call
_HARNESS = '__trace_eval'


class OpaMissing(RuntimeError):
    """No OPA binary was found."""


class OpaError(RuntimeError):
    """OPA rejected the policy or failed to evaluate it; the message is OPA's."""


def binary() -> Path:
    for candidate in (os.environ.get('OPA_BIN'), REPO / '.tools' / 'opa', shutil.which('opa')):
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return Path(candidate)
    raise OpaMissing('OPA not found: run scripts/fetch_opa.sh, put opa on PATH or set OPA_BIN')


def _run(files: dict[str, str], args: Callable[[Path], list[str]], stdin: str | None = None) -> tuple[bool, str]:
    """Write `files` (name -> text) into a temporary folder and run OPA with args(folder); (ok, stdout) when it
    succeeds, else (False, OPA's message with the temporary folder left out)."""
    with tempfile.TemporaryDirectory(prefix='trace-opa-') as name:
        folder = Path(name)
        for file, text in files.items():
            (folder / file).write_text(text, encoding='utf-8')
        done = subprocess.run([str(binary()), *args(folder)], input=stdin, capture_output=True, text=True, timeout=TIMEOUT)
    if done.returncode == 0:
        return True, done.stdout
    return False, (done.stderr or done.stdout).strip().replace(name + '/', '')


def _value(stdout: str):
    """The value of the one query of `opa eval --format json`."""
    result = json.loads(stdout).get('result') or [{}]
    return result[0].get('expressions', [{}])[0].get('value') or {}


def check(policy: str) -> str:
    """'' when `policy` compiles (OPA v1 syntax), else OPA's message."""
    ok, out = _run({'policy.rego': policy}, lambda d: ['check', str(d / 'policy.rego')])
    return '' if ok else out


def package_of(policy: str) -> str | None:
    """The package `policy` declares, or None."""
    for line in policy.splitlines():
        if line.strip().startswith('package '):
            return line.split()[1]
    return None


def evaluate(policy: str, package: str, input: dict) -> dict:
    """The values of the rules of `package` in `policy` for `input` (a set comes back as a list)."""
    ok, out = _run(
        {'policy.rego': policy},
        lambda d: ['eval', '--format', 'json', '--stdin-input', '--data', str(d / 'policy.rego'), f'data.{package}'],
        stdin=json.dumps(input),
    )
    if not ok:
        raise OpaError(out)
    return _value(out)


def _harness(package: str, outputs: list[str]) -> str:
    """A module whose rule out_<i> maps a case's index to the value of output i for that case's input."""
    rules = [
        f'out_{i}[k] := v if {{\n\tsome k\n\tc := data.{_HARNESS}_cases[k]\n\tv := data.{package}.{name} with input as c\n}}'
        for i, name in enumerate(outputs)
    ]
    return f'package {_HARNESS}\n\n' + '\n\n'.join(rules) + '\n'


def _batch(policy: str, package: str, outputs: list[str], inputs: list[dict]) -> list[dict] | str:
    """Per input the defined outputs, or OPA's message when the batch fails."""
    files = {'policy.rego': policy, 'harness.rego': _harness(package, outputs), 'cases.json': json.dumps({f'{_HARNESS}_cases': inputs})}
    ok, out = _run(files, lambda d: ['eval', '--format', 'json', *(a for f in files for a in ('-d', str(d / f))), f'data.{_HARNESS}'])
    if not ok:
        return out
    per_output = [_value(out).get(f'out_{i}', {}) for i in range(len(outputs))]
    return [{name: per_output[i][str(k)] for i, name in enumerate(outputs) if str(k) in per_output[i]} for k in range(len(inputs))]


def evaluate_cases(policy: str, package: str, outputs: list[str], inputs: list[dict]) -> list[dict | str]:
    """The `outputs` of `package` in `policy` for every input in one OPA call (an undefined output is left out); a
    case that fails gets OPA's message instead."""
    batch = _batch(policy, package, outputs, inputs)
    if not isinstance(batch, str):
        return batch
    out: list[dict | str] = []
    for case in inputs:  # some case raised an error: find which
        one = _batch(policy, package, outputs, [case])
        out.append(one if isinstance(one, str) else one[0])
    return out
