"""The prompt for one task, and how the policy is read back from the model's answer.

One user message holds every norm document with line numbers, the task statement, the input schema, the public
examples and the output contract. Hidden tests are never part of it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .citations.numbered import numbered_documents
from .packs import Task

SYSTEM = (
    'You are a policy-as-code engineer. You translate the written norms of an organisation into an Open Policy Agent '
    '(OPA) Rego policy that implements them exactly and completely.'
)

TEMPLATE = """Implement part of the norms of {organisation} as an OPA Rego policy.

# Norm documents

These {n_docs} documents are the complete, current norms. Each line starts with its line number. Later documents
may amend earlier ones, and definitions apply to every document unless one states otherwise.

{documents}

# Task

{statement}

# Input schema

The policy's `input` conforms to this JSON Schema:

```json
{schema}
```

# Public examples

{examples}

{rego_card}

# Output contract

- One Rego module in OPA v1 syntax: `if` before rule bodies, `contains` for multi-value rules.
- `package {package}`, defining these rules:
{rules}
- Every rule must have a value for every input that conforms to the schema: use `default` or `else` for single
  values; a multi-value rule is empty when nothing applies.
- Read only `input`. Do not use `data` (except your own rules), `http.send`, `time.now_ns`, `rand.*` or any other
  external call; the date to treat as today is in the input.
- Helper rules and functions are allowed.

Reply with the complete policy in a single ```rego code block."""

# a one-page Rego v1 summary written from the OPA documentation, part of every prompt
REGO_CARD = Path(__file__).with_name('rego_reference.md').read_text(encoding='utf-8').strip()

_REGO_BLOCK = re.compile(r'```[ \t]*rego[^\n]*\n(.*?)```', re.DOTALL | re.IGNORECASE)
_ANY_BLOCK = re.compile(r'```[^\n]*\n(.*?)```', re.DOTALL)
_OPEN_REGO_BLOCK = re.compile(r'```[ \t]*rego[^\n]*\n(.*)\Z', re.DOTALL | re.IGNORECASE)
_PACKAGE = re.compile(r'^\s*package\s', re.MULTILINE)


def _examples(task: Task) -> str:
    return '\n\n'.join(
        f'Example {i} input:\n```json\n{json.dumps(ex["input"], indent=1)}\n```\n'
        f'Expected rule values:\n```json\n{json.dumps(ex["expected"], indent=1)}\n```'
        for i, ex in enumerate(task.examples, 1)
    )


def _rules(task: Task) -> str:
    lines = []
    for output in task.meta['outputs']:
        kind = output['type'] if isinstance(output['type'], str) else json.dumps(output['type'])
        if output.get('fields'):
            kind += ' with fields ' + ', '.join(f'`{f}` ({t})' for f, t in output['fields'].items())
        lines.append(f'  - `{output["name"]}` ({kind}): {output.get("description", "")}')
    return '\n'.join(lines)


def build_messages(task: Task) -> list[dict]:
    """Chat messages (system, user) for one task."""
    # packs mark their organisation as '(fictional)'; that remark is not part of the name the norms use
    organisation = re.sub(r'\s*\([^)]*fictional[^)]*\)', '', task.pack.get('organisation', 'the organisation'))
    documents = numbered_documents([(f'{i:02d}', d.name, d.lines) for i, d in enumerate(task.documents, 1)])
    user = TEMPLATE.format(
        organisation=organisation,
        n_docs=len(task.documents),
        documents=documents,
        statement=task.statement.strip(),
        schema=json.dumps(task.schema, indent=1),
        examples=_examples(task),
        rego_card=REGO_CARD,
        package=task.package,
        rules=_rules(task),
    )
    return [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]


def as_markdown(messages: list[dict]) -> str:
    """The messages as one readable file."""
    return '\n\n'.join(f'----- {m["role"]} -----\n\n{m["content"]}' for m in messages) + '\n'


def extract_rego(answer: str) -> str | None:
    """The policy in an answer, or None: the last ```rego block; else the last fenced block that declares a
    package (models sometimes leave out the language), an unclosed trailing ```rego block (the answer was cut
    off), or the bare answer when it declares a package."""
    blocks = _REGO_BLOCK.findall(answer) or [b for b in _ANY_BLOCK.findall(answer) if _PACKAGE.search(b)]
    if blocks:
        return blocks[-1]
    unclosed = _OPEN_REGO_BLOCK.search(answer)
    if unclosed:
        return unclosed.group(1)
    return answer if _PACKAGE.search(answer) else None
