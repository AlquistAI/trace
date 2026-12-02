"""Evaluation of runs: does the policy pass the task's hidden tests, and do its citations hold.

A run is *solved* when its policy.rego compiles, declares the task's package and gives exactly the expected value of
every output on every hidden test (the pack's tasks/<task>/tests.json, run with OPA). The hidden tests and the
output types come from the norm pack, never from the run folder, so a pack outside this repository (e.g. a
benchmark checkout) is found by path.

Citation validity is the share of cited rules whose citation map status (citations.json, from the verify stage) is
valid or repaired; uncited rules don't count. Without citations.json, or when it is the map of another policy version
(an edit saved in the review web but not re-verified), the map is built from the current policy.

Status of a run: pass, wrong (some test gives a wrong value or fails), compile_error, wrong_package, no_policy.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from . import opa, packs
from .citations.rego import citation_map
from .files import current_version, read_json
from .packs import PackError, read_task

VERIFIED = ('valid', 'repaired')


# --- finding the hidden tests -------------------------------------------------------------------------------------


def find_pack(pack_id: str, places: list[Path]) -> Path:
    """The folder of the norm pack `pack_id`: one of `places`, or a folder directly inside one of them."""
    for place in places:
        for candidate in (place, *sorted(p for p in place.glob('*') if p.is_dir())):
            if (candidate / 'pack.json').is_file() and packs.pack_id(candidate) == pack_id:
                return candidate
    raise PackError(f'norm pack {pack_id!r} not found in {", ".join(map(str, places))}; pass its folder with --packs')


@dataclass
class HiddenTask:
    package: str
    outputs: dict[str, dict]  # output name -> its task.json entry
    tests: list[dict]  # [{name, input, expected}]


def hidden_task(pack: Path, task_id: str) -> HiddenTask:
    tests = packs.hidden_tests(pack, task_id)
    meta = packs.task_meta(pack, task_id)
    return HiddenTask(package=meta['package'], outputs={o['name']: o for o in meta['outputs']}, tests=tests)


# --- comparing values -------------------------------------------------------------------------------------------


def _type(entry: dict):
    """The parsed type of an output: a scalar name, or {'set'|'array': item type, 'ordered': bool} or {'object': fields}."""
    t = entry['type'] if isinstance(entry, dict) and 'type' in entry else entry
    if isinstance(t, dict):
        return t
    for kind in ('set', 'array'):
        if t.startswith(f'{kind}<') and t.endswith('>'):
            item = t[len(kind) + 1 : -1]
            if item == 'object' and isinstance(entry, dict) and entry.get('fields'):
                item = {'object': entry['fields']}
            return {kind: item, 'ordered': bool(isinstance(entry, dict) and entry.get('ordered'))}
    return t


def _canon(value) -> str:
    return json.dumps(value, sort_keys=True)


def _normalize(value, t):
    """A canonical form of `value` for type `t`: sets and unordered arrays sorted, numbers as floats."""
    t = _type(t)
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list):
        item = t.get('set', t.get('array', 'any')) if isinstance(t, dict) else 'any'
        items = [_normalize(v, item) for v in value]
        if isinstance(t, dict) and 'set' in t:
            return [json.loads(s) for s in sorted({_canon(v) for v in items})]
        if isinstance(t, dict) and t.get('ordered'):
            return items
        return sorted(items, key=_canon)
    if isinstance(value, dict):
        fields = t.get('object', {}) if isinstance(t, dict) else {}
        return {k: _normalize(v, fields.get(k, 'any')) for k, v in value.items()}
    return value


def _values_equal(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(map(_values_equal, a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_values_equal(a[k], b[k]) for k in a)
    return a == b


def outputs_equal(got, expected, entry: dict) -> bool:
    """`got` equals `expected` as values of the output `entry` of task.json: sets and unordered arrays ignore order,
    numbers compare with a small tolerance."""
    return _values_equal(_normalize(got, entry), _normalize(expected, entry))


def mismatches(got: dict | str, expected: dict, outputs: dict[str, dict]) -> list[str]:
    """How one case's outputs differ from the expected ones (`got` is OPA's message when the case failed); empty when
    the case passes."""
    if isinstance(got, str):
        return [f'error: {got}']
    out = []
    for name, entry in outputs.items():
        if name not in got:
            out.append(f'{name}: undefined, expected {json.dumps(expected.get(name))}')
        elif not outputs_equal(got[name], expected.get(name), entry):
            out.append(f'{name}: got {json.dumps(got[name])}, expected {json.dumps(expected.get(name))}')
    return out


# --- checking a policy on cases ---------------------------------------------------------------------------------


@dataclass
class Checked:
    """A policy run on cases ({input, expected}): the public examples between turns (feedback.py) or the hidden tests
    of a pack (here). Status compile_error, wrong_package, wrong (some case gives a wrong value or fails) or pass."""

    status: str
    error: str = ''  # OPA's message for compile_error
    package: str | None = None  # the package the policy declares
    failures: list[tuple[int, list[str]]] = field(default_factory=list)  # (index of a failing case, its mismatches)


def check_cases(policy: str, package: str, outputs: dict[str, dict], cases: list[dict]) -> Checked:
    """`opa check` the policy, compare its package with `package`, then evaluate every case in one OPA call and
    compare each output (`outputs`: name -> task.json entry) with the expected value."""
    error = opa.check(policy)
    if error:
        return Checked('compile_error', error=error)
    declared = opa.package_of(policy)
    if declared != package:
        return Checked('wrong_package', package=declared)
    got = opa.evaluate_cases(policy, package, list(outputs), [c['input'] for c in cases])
    failures = [(i, problems) for i, (case, g) in enumerate(zip(cases, got, strict=True)) if (problems := mismatches(g, case['expected'], outputs))]
    return Checked('wrong' if failures else 'pass', package=declared, failures=failures)


# --- scoring runs -----------------------------------------------------------------------------------------------


def score_policy(policy: str | None, task: HiddenTask) -> dict:
    if policy is None:
        return {'status': 'no_policy', 'passed': False}
    checked = check_cases(policy, task.package, task.outputs, task.tests)
    if checked.status == 'compile_error':
        return {'status': 'compile_error', 'passed': False, 'error': checked.error[:400]}
    if checked.status == 'wrong_package':
        return {'status': 'wrong_package', 'passed': False, 'error': f'declares {checked.package or "no package"}, expected {task.package}'}
    result = {'status': checked.status, 'passed': not checked.failures, 'tests': len(task.tests), 'failed': len(checked.failures)}
    if checked.failures:
        index, problems = checked.failures[0]
        result['first_failure'] = f'{task.tests[index].get("name", "test")}: {"; ".join(problems)}'[:400]
    return result


def citation_counts(run_dir: Path, policy: str | None) -> dict:
    stored = read_json(run_dir / 'citations.json') if (run_dir / 'citations.json').is_file() else None
    if stored is not None and stored.get('version', 1) == current_version(run_dir):
        rules = stored['rules']
    elif policy is not None:  # no map, or the map of another version (an edit saved but not re-verified)
        rules = citation_map(policy, {d.name: d.lines for d in read_task(run_dir / 'input').documents})
    else:
        rules = []
    cited = [r for r in rules if r['status'] != 'uncited']
    return {'rules': len(rules), 'cited_rules': len(cited), 'valid_cited_rules': sum(r['status'] in VERIFIED for r in cited)}


def score_run(run_dir: Path, places: list[Path]) -> dict:
    task = read_task(run_dir / 'input')
    pack_id, task_id = packs.pack_id(run_dir / 'input'), task.meta.get('id')
    hidden = hidden_task(find_pack(pack_id, places), task_id)
    policy_file = run_dir / 'policy.rego'
    policy = policy_file.read_text(encoding='utf-8') if policy_file.is_file() else None
    return {'run': str(run_dir), 'pack': pack_id, 'task': task_id, **score_policy(policy, hidden), **citation_counts(run_dir, policy)}


def _rate(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _summary(runs: list[dict]) -> dict:
    solved = sum(r['passed'] for r in runs)
    cited = sum(r['cited_rules'] for r in runs)
    valid = sum(r['valid_cited_rules'] for r in runs)
    return {
        'runs': len(runs),
        'solved': solved,
        'solve_rate': _rate(solved, len(runs)),
        'cited_rules': cited,
        'valid_cited_rules': valid,
        'citation_validity': _rate(valid, cited),
    }


def run_folders(paths: list[Path]) -> list[Path]:
    """The run folders among `paths`; a folder that is not a run itself stands for the runs directly inside it."""
    found = []
    for path in paths:
        if (path / 'input').is_dir():
            found.append(path)
        else:
            found += sorted(p for p in path.glob('*') if (p / 'input').is_dir())
    if not found:
        raise PackError(f'no run folders in {", ".join(map(str, paths))}')
    return found


def evaluate_runs(paths: list[Path], places: list[Path] | None = None) -> dict:
    """The report: every run scored, then the solve rate and citation validity per task and overall."""
    places = places or [packs.bundled_root()]
    runs = [score_run(run_dir, places) for run_dir in run_folders(paths)]
    by_task = defaultdict(list)
    for r in runs:
        by_task[(r['pack'], r['task'])].append(r)
    return {
        'runs': runs,
        'tasks': [{'pack': pack, 'task': task, **_summary(rs)} for (pack, task), rs in sorted(by_task.items())],
        'overall': _summary(runs),
    }


def _percent(rate: float | None) -> str:
    return '-' if rate is None else f'{100 * rate:.0f} %'


def render(report: dict) -> str:
    """The report as a plain-text table."""
    rows = [('pack', 'task', 'runs', 'solved', 'solve rate', 'valid/cited rules', 'citation validity')]
    for t in [*report['tasks'], {'pack': 'overall', 'task': '', **report['overall']}]:
        rows.append(
            (
                t['pack'],
                t['task'],
                str(t['runs']),
                str(t['solved']),
                _percent(t['solve_rate']),
                f'{t["valid_cited_rules"]}/{t["cited_rules"]}',
                _percent(t['citation_validity']),
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ['  '.join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)).rstrip() for row in rows]
    lines.insert(1, '  '.join('-' * w for w in widths))
    lines.insert(-1, lines[1])
    failures = [f'{r["run"]}: {r["status"]}: {r.get("first_failure") or r.get("error", "")}'.rstrip(': ') for r in report['runs'] if not r['passed']]
    if failures:
        lines += ['', 'Unsolved runs:', *failures]
    return '\n'.join(lines)
