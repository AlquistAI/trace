"""The OPA binary: where it is and how a policy is evaluated with it.

OPA is found as $OPA_BIN, else .tools/opa in the repository (scripts/fetch_opa.sh), else `opa` on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TIMEOUT = 60  # seconds for one OPA call


class OpaMissing(RuntimeError):
    """No OPA binary was found."""


class OpaError(RuntimeError):
    """OPA rejected the policy or failed to evaluate it; the message is OPA's."""


def binary() -> Path:
    for candidate in (os.environ.get('OPA_BIN'), REPO / '.tools' / 'opa', shutil.which('opa')):
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return Path(candidate)
    raise OpaMissing('OPA not found: run scripts/fetch_opa.sh, put opa on PATH or set OPA_BIN')


def check(policy: str) -> str:
    """'' when `policy` compiles (OPA v1 syntax), else OPA's message with the temporary path left out."""
    with tempfile.TemporaryDirectory(prefix='trace-opa-') as tmp:
        path = Path(tmp) / 'policy.rego'
        path.write_text(policy, encoding='utf-8')
        done = subprocess.run([str(binary()), 'check', str(path)], capture_output=True, text=True, timeout=TIMEOUT)
    if done.returncode == 0:
        return ''
    return (done.stderr or done.stdout).strip().replace(tmp + '/', '')


def package_of(policy: str) -> str | None:
    """The package `policy` declares, or None."""
    for line in policy.splitlines():
        if line.strip().startswith('package '):
            return line.split()[1]
    return None


def evaluate(policy: str, package: str, input: dict) -> dict:
    """The values of the rules of `package` in `policy` for `input` (a set comes back as a list)."""
    with tempfile.TemporaryDirectory(prefix='trace-opa-') as tmp:
        path = Path(tmp) / 'policy.rego'
        path.write_text(policy, encoding='utf-8')
        done = subprocess.run(
            [str(binary()), 'eval', '--format', 'json', '--stdin-input', '--data', str(path), f'data.{package}'],
            input=json.dumps(input),
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    if done.returncode != 0:
        raise OpaError((done.stderr or done.stdout).strip())
    result = json.loads(done.stdout).get('result') or [{}]
    return result[0].get('expressions', [{}])[0].get('value') or {}
