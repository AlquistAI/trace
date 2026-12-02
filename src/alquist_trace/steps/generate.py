"""Stage generate: one prompt to the model, its answer and the policy extracted from it. The prompt shows the
clauses chosen in retrieval.json when the retrieve stage ran, else every norm document in full.

RUN_DIR/prompt.json    the messages sent (or that would be sent, in a dry run)
RUN_DIR/prompt.md      the same, readable
RUN_DIR/answer.md      the model's answer
RUN_DIR/policy.rego    the policy in the answer; absent when the answer has none
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from .. import providers
from ..files import read_json, write_json
from ..packs import read_task
from ..prompt import as_markdown, build_messages, extract_rego
from ..retrieval import excerpts


class Generated(BaseModel):
    dry_run: bool = Field(description='Only the prompt was written; no model was called.')
    model: str = Field(default='', description='The model that answered, as the provider reports it.')
    stop: str = Field(default='', description='The finish reason, as the provider reports it.')
    usage: dict = Field(default_factory=dict, description='Token counts, when the provider gives them.')
    has_policy: bool = Field(default=False, description='The answer contained a policy (written to policy.rego).')


async def generate(inputs, deps) -> Generated:
    request = inputs['request']
    run_dir = deps.run_dir
    task = read_task(run_dir / 'input')
    retrieval = run_dir / 'retrieval.json'  # written by the retrieve stage; without it every document goes in full
    messages = build_messages(task, excerpts(task, read_json(retrieval)) if retrieval.is_file() else None)
    write_json(run_dir / 'prompt.json', messages)
    (run_dir / 'prompt.md').write_text(as_markdown(messages), encoding='utf-8')
    for stale in ('answer.md', 'policy.rego'):  # a repeated step must not leave the previous answer behind
        (run_dir / stale).unlink(missing_ok=True)
    if request.dry_run:
        return Generated(dry_run=True)

    reply = providers.make(request.provider).complete(messages)
    (run_dir / 'answer.md').write_text(reply.text, encoding='utf-8')
    policy = extract_rego(reply.text)
    if policy is not None:
        (run_dir / 'policy.rego').write_text(policy, encoding='utf-8')
    return Generated(dry_run=False, model=reply.model, stop=reply.stop, usage=reply.usage, has_policy=policy is not None)
