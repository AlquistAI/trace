"""Provider file: no model call. The answer is a file on disk ($LLM_ANSWER_FILE or `path`), so a policy written
elsewhere (another tool, a person, an earlier run) goes through the same pipeline and review."""

from __future__ import annotations

from pathlib import Path

from . import Reply, setting


class FileProvider:
    def __init__(self, path: Path | str | None = None, **_):
        self.path = Path(setting('LLM_ANSWER_FILE', str(path) if path else None))

    def complete(self, messages: list[dict]) -> Reply:
        return Reply(text=self.path.read_text(encoding='utf-8'), model=f'file:{self.path.name}', stop='stop')
