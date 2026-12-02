"""Stage verify: check the current policy as the feedback loop does (opa check, package, public examples) and check
its citations against the norm documents. The review web re-verifies an edited policy with the same function.

RUN_DIR/check.json       {passed, feedback, version}: the check of the policy (see feedback.check_policy); feedback
                         says what failed, null when it passed; version is the policy version checked
RUN_DIR/citations.json   the citation map: {version, rules: [{rule, head, line, status, citations: [{document, from,
                         to, cited_from, cited_to, quote, status, reason}]}]}; status is valid, repaired, invalid or
                         (for a rule) uncited
Both are absent when there is no policy.

A failed check or an invalid citation is a warning, never a failed run.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from ..citations.rego import Status, citation_map
from ..feedback import check_policy
from ..files import current_version, write_json
from ..packs import read_task


class Verified(BaseModel):
    has_policy: bool = Field(default=False, description='There was a policy (policy.rego) to verify.')
    passed: bool = Field(default=False, description='The policy compiles, declares the package and passes the public examples.')
    feedback: str | None = Field(default=None, description='What failed in that check; null when it passed or without a policy.')
    rules: int = Field(default=0, description='Rules in the policy.')
    cited: int = Field(default=0, description='Rules with at least one citation.')
    valid: int = Field(default=0, description='Citations that hold as cited.')
    repaired: int = Field(default=0, description='Citations whose line numbers were repaired from the quote.')
    invalid: int = Field(default=0, description='Citations that could not be verified.')
    warnings: list[str] = Field(default_factory=list, description='One line per invalid citation.')


async def verify(inputs, deps) -> Verified:
    return verify_policy(deps.run_dir)


def verify_policy(run_dir: Path) -> Verified:
    """Check the run's current policy.rego and its citations, write check.json and citations.json and sum them up."""
    policy_file = run_dir / 'policy.rego'
    for stale in ('check.json', 'citations.json'):
        (run_dir / stale).unlink(missing_ok=True)
    if not policy_file.is_file():
        return Verified()
    policy, version = policy_file.read_text(encoding='utf-8'), current_version(run_dir)
    task = read_task(run_dir / 'input')
    problem = check_policy(task, policy)
    rules = citation_map(policy, {d.name: d.lines for d in task.documents})
    write_json(run_dir / 'check.json', {'passed': problem is None, 'feedback': problem, 'version': version})
    write_json(run_dir / 'citations.json', {'version': version, 'rules': rules})
    citations = [c for r in rules for c in r['citations']]
    count = lambda status: sum(c['status'] == status for c in citations)  # noqa: E731
    return Verified(
        has_policy=True,
        passed=problem is None,
        feedback=problem,
        rules=len(rules),
        cited=sum(bool(r['citations']) for r in rules),
        valid=count(Status.VALID),
        repaired=count(Status.REPAIRED),
        invalid=count(Status.INVALID),
        warnings=warnings(rules),
    )


def warnings(rules: list[dict]) -> list[str]:
    """One line per invalid citation of a citation map, in policy order."""
    return [
        f'line {r["line"]} {r["head"]}: [[{c["document"]}:{c["cited_from"]}-{c["cited_to"]}]] {c["reason"]}'
        for r in rules
        for c in r['citations']
        if c['status'] == Status.INVALID
    ]
