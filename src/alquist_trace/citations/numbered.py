"""Documents with line numbers, as text for a prompt: the model cites `id | first-last line | quote`, and
quotes.locate checks the citation against the same lines.

  <document id="03" file="travel-policy.md" lines="412">
  1│ # Travel policy
  2│
  3│ Economy class is required for flights under 6 hours.
  </document>
"""


def numbered_document(doc_id: str, name: str, lines: list[str]) -> str:
    body = '\n'.join(f'{i}│ {line}' for i, line in enumerate(lines, 1))
    return f'<document id="{doc_id}" file="{name}" lines="{len(lines)}">\n{body}\n</document>'


def numbered_documents(documents: list[tuple[str, str, list[str]]]) -> str:
    """`documents`: (id, file name, lines) of each document, in the order they should be read."""
    return '\n\n'.join(numbered_document(*d) for d in documents)
