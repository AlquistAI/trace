"""Stage verify: check the citations of the policy against the norm documents.

RUN_DIR/citations.json   the citation map: {rules: [{rule, head, line, status, citations: [{document, from, to,
                         cited_from, cited_to, quote, status, reason}]}]}; status is valid, repaired, invalid or
                         (for a rule) uncited. Absent when there is no policy.

An invalid citation is a warning, never a failed run.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from ..citations.rego import citation_map
from ..files import write_json
from ..packs import read_task


class Verified(BaseModel):
    has_policy: bool = Field(default=False, description='There was a policy (policy.rego) to verify.')
    rules: int = Field(default=0, description='Rules in the policy.')
    cited: int = Field(default=0, description='Rules with at least one citation.')
    valid: int = Field(default=0, description='Citations that hold as cited.')
    repaired: int = Field(default=0, description='Citations whose line numbers were repaired from the quote.')
    invalid: int = Field(default=0, description='Citations that could not be verified.')
    warnings: list[str] = Field(default_factory=list, description='One line per invalid citation.')


async def verify(inputs, deps) -> Verified:
    return verify_policy(deps.run_dir)


def verify_policy(run_dir: Path) -> Verified:
    """Check the citations of the run's current policy.rego, write citations.json and sum it up."""
    policy_file = run_dir / 'policy.rego'
    (run_dir / 'citations.json').unlink(missing_ok=True)
    if not policy_file.is_file():
        return Verified()
    documents = {d.name: d.lines for d in read_task(run_dir / 'input').documents}
    rules = citation_map(policy_file.read_text(encoding='utf-8'), documents)
    write_json(run_dir / 'citations.json', {'rules': rules})
    citations = [c for r in rules for c in r['citations']]
    count = lambda status: sum(c['status'] == status for c in citations)  # noqa: E731
    return Verified(
        has_policy=True,
        rules=len(rules),
        cited=sum(bool(r['citations']) for r in rules),
        valid=count('valid'),
        repaired=count('repaired'),
        invalid=count('invalid'),
        warnings=warnings(rules),
    )


def warnings(rules: list[dict]) -> list[str]:
    """One line per invalid citation of a citation map, in policy order."""
    return [
        f'line {r["line"]} {r["head"]}: [[{c["document"]}:{c["cited_from"]}-{c["cited_to"]}]] {c["reason"]}'
        for r in rules
        for c in r['citations']
        if c['status'] == 'invalid'
    ]
