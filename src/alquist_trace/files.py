"""Files of a run folder: JSON in and out, written atomically so a reader never sees half a file; the versions of
its policy.

RUN_DIR/policy.rego       the current policy
RUN_DIR/versions/NN.rego  the policy versions (1-based) once a reviewer saved an edit: 01 is the generated one
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def read_json(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path: Path | str, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def policy_versions(run_dir: Path) -> list[Path]:
    """The saved policy versions in order; empty until the first edit (the generated policy is then version 1)."""
    return sorted((Path(run_dir) / 'versions').glob('*.rego'))


def current_version(run_dir: Path) -> int | None:
    """The number of the current policy version; None while there is no policy."""
    if not (Path(run_dir) / 'policy.rego').is_file():
        return None
    return len(policy_versions(run_dir)) or 1
