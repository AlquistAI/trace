"""Citations in a Rego policy: read them from the comments above each rule and check them against the norm documents.

A citation is a comment directly above the rule it supports; several may precede one rule, and a quote may go on
over further comment lines:

  # [[01_equipment_policy.md:15-15]] "A loan of Equipment shall not exceed 14 calendar days."
  max_days := 14

  rules       the rules of a policy with the citations above each (plain parsing, no OPA)
  check       one citation against the norm documents: valid, repaired (line numbers fixed from the quote) or invalid
  citation_map  every rule of a policy with its checked citations; rules without one are uncited
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

from . import quotes

SYNTAX = '# [[<document file name>:<from>-<to>]] "<quoted text>"'


class Status(StrEnum):
    """The status of a citation in the citation map; a rule's is uncited without citations, else the worst of
    its citations' (invalid > repaired > valid)."""

    VALID = 'valid'
    REPAIRED = 'repaired'
    INVALID = 'invalid'
    UNCITED = 'uncited'  # a rule's only


HOLDS = (Status.VALID, Status.REPAIRED)  # a citation that holds: as cited, or once its line numbers are repaired

_CITATION = re.compile(r'\[\[([^\]:]+):(\d+)-(\d+)\]\][ \t]*"(.*?)"(?=[ \t]*(?:\n|\Z))', re.DOTALL)
_RULE_START = re.compile(r'^(?:default\s+)?[A-Za-z_][\w.\[\]"]*')
_NOT_RULES = ('package', 'import', 'else')


@dataclass
class Citation:
    document: str
    start: int
    end: int
    quote: str
    malformed: str = ''  # the comment text when it opens a citation that does not parse


@dataclass
class Rule:
    name: str
    head: str  # the first line of the rule, without a trailing `{`
    line: int  # 1-based line of the policy where the rule starts
    citations: list[Citation] = field(default_factory=list)


def _citations(comment: list[str]) -> list[Citation]:
    text = '\n'.join(re.sub(r'^#[ \t]?', '', line) for line in comment)
    found, covered = [], []
    for m in _CITATION.finditer(text):
        found.append(Citation(m.group(1).strip(), int(m.group(2)), int(m.group(3)), m.group(4)))
        covered.append(m.span())
    for m in re.finditer(r'\[\[', text):  # an opening that no citation covers
        if not any(a <= m.start() < b for a, b in covered):
            found.append(Citation('', 0, 0, '', malformed=text[m.start() :].split('\n', 1)[0]))
    return found


def rules(policy: str) -> list[Rule]:
    """The rules of a policy, in order: each starts at a line without indentation; the comment lines right above it
    are where its citations are."""
    out: list[Rule] = []
    lines = policy.splitlines()
    for i, line in enumerate(lines):
        if not line or line[0].isspace() or line.startswith(('#', '}')) or not _RULE_START.match(line):
            continue
        if line.split(None, 1)[0] in _NOT_RULES:
            continue
        comment, j = [], i - 1
        while j >= 0 and lines[j].lstrip().startswith('#'):
            comment.insert(0, lines[j].strip())
            j -= 1
        name = re.sub(r'^default\s+', '', line).split()[0]
        name = re.split(r'[\[(:=]', name, maxsplit=1)[0]
        out.append(Rule(name=name, head=line.strip().rstrip('{').strip(), line=i + 1, citations=_citations(comment)))
    return out


def check(citation: Citation, documents: dict[str, list[str]]) -> dict:
    """The citation as an entry of the citation map: where it really is and whether it holds."""
    entry = {
        'document': citation.document,
        'from': citation.start,
        'to': citation.end,
        'cited_from': citation.start,
        'cited_to': citation.end,
        'quote': citation.quote,
        'status': Status.INVALID,
        'reason': '',
    }
    if citation.malformed:
        entry['reason'] = f'malformed citation, expected {SYNTAX}: {citation.malformed}'
        return entry
    lines = documents.get(citation.document)
    if lines is None:
        entry['reason'] = f'no norm document {citation.document!r}; documents: {", ".join(documents)}'
        return entry
    if not citation.quote.strip():
        entry['reason'] = 'no quoted text'
        return entry
    found = quotes.locate(citation.quote, lines, citation.start, citation.end)
    if found is None:
        in_range = 1 <= citation.start <= citation.end <= len(lines)
        entry['reason'] = (
            f'quote not found in {citation.document}'
            if in_range
            else f'lines {citation.start}-{citation.end} are outside {citation.document} ({len(lines)} lines) and the quote is not in it'
        )
        return entry
    start, end, exact = found
    known = quotes.numbers(exact)  # a near-verbatim quote must not change a number
    wrong = [n for n in quotes.NUMBER.findall(citation.quote) if not quotes.numbers(n) <= known]
    if wrong:
        entry['reason'] = f'the quote gives {", ".join(wrong)}; {citation.document} lines {start}-{end} do not'
        return entry
    entry.update({'from': start, 'to': end, 'quote': exact})
    if citation.start <= start and end <= citation.end:
        entry['status'] = Status.VALID
    else:
        entry['status'] = Status.REPAIRED
        entry['reason'] = f'cited lines {citation.start}-{citation.end}, the quote is on lines {start}-{end}'
    return entry


def citation_map(policy: str, documents: dict[str, list[str]]) -> list[dict]:
    """Every rule of `policy` with its checked citations. A rule's status is uncited without citations, else the
    worst of its citations (invalid > repaired > valid)."""
    out = []
    for rule in rules(policy):
        cited = [check(c, documents) for c in rule.citations]
        statuses = {c['status'] for c in cited}
        status = next((s for s in (Status.INVALID, Status.REPAIRED, Status.VALID) if s in statuses), Status.UNCITED)
        out.append({'rule': rule.name, 'head': rule.head, 'line': rule.line, 'status': status, 'citations': cited})
    return out
