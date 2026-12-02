"""Stage generate: the prompt to the model, then up to MAX_TURNS turns of answer and feedback, and the policy. The
prompt shows the clauses chosen in retrieval.json when the retrieve stage ran, else every norm document in full.

After each answer the policy is checked (see feedback.py: a policy at all, `opa check`, the package, the public
examples); a failure goes back to the model as the next user message. The loop ends with the first passing answer or
after MAX_TURNS turns. Hidden tests are never used.

RUN_DIR/prompt.json         the first turn's messages (or those that would be sent, in a dry run)
RUN_DIR/prompt.md           the same, readable
RUN_DIR/turns/NN/prompt.json   the messages of turn NN (1-based): the prompt plus earlier answers and feedback
RUN_DIR/turns/NN/answer.md     the model's answer in turn NN
RUN_DIR/turns/NN/answer.partial.md       while a streaming provider writes turn NN: its answer so far (at most
                                         every PARTIAL_EVERY seconds); removed once answer.md is there
RUN_DIR/turns/NN/reasoning.partial.json  {characters}: how much reasoning it sent so far, when it sends any; removed too
RUN_DIR/turns/NN/check.json    {passed, feedback}: the check of that answer; feedback is the message sent back
RUN_DIR/answer.md           the last answer
RUN_DIR/policy.rego         the policy in the last answer; absent when it has none
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from pydantic import BaseModel, Field

from .. import providers
from ..feedback import feedback
from ..files import read_json, write_json
from ..packs import read_task
from ..prompt import as_markdown, build_messages, extract_rego
from ..retrieval import excerpts

MAX_TURNS = 4
PARTIAL_EVERY = 0.5  # seconds between two writes of a turn's partial answer


class Partial:
    """The answer of a turn as a streaming provider sends it: `on_delta(answer, reasoning)` with the new text of
    each, written to the turn folder at most every PARTIAL_EVERY seconds and at the end (`flush`)."""

    def __init__(self, turn_dir: Path):
        self.answer_file, self.reasoning_file = turn_dir / 'answer.partial.md', turn_dir / 'reasoning.partial.json'
        self.answer, self.reasoning, self.written = '', 0, float('-inf')

    def on_delta(self, answer: str, reasoning: str) -> None:
        self.answer += answer
        self.reasoning += len(reasoning)
        if time.monotonic() - self.written >= PARTIAL_EVERY:
            self.flush()

    def flush(self) -> None:
        self.written = time.monotonic()
        tmp = self.answer_file.with_name(self.answer_file.name + '.tmp')
        tmp.write_text(self.answer, encoding='utf-8')
        tmp.replace(self.answer_file)  # atomically: the API never reads half a write
        if self.reasoning:
            write_json(self.reasoning_file, {'characters': self.reasoning})

    def remove(self) -> None:
        self.answer_file.unlink(missing_ok=True)
        self.reasoning_file.unlink(missing_ok=True)


class Generated(BaseModel):
    dry_run: bool = Field(description='Only the prompt was written; no model was called.')
    model: str = Field(default='', description='The model that answered, as the provider reports it.')
    stop: str = Field(default='', description="The last turn's finish reason, as the provider reports it.")
    usage: dict = Field(default_factory=dict, description='Token counts summed over the turns, when the provider gives them.')
    has_policy: bool = Field(default=False, description='The last answer contained a policy (written to policy.rego).')
    turns: int = Field(default=0, description='Model turns taken (at most MAX_TURNS).')
    passed: bool = Field(default=False, description='The last policy compiles, has the right package and passes the public examples.')
    feedback: list[str] = Field(default_factory=list, description='The check result of each turn that failed, in order.')


async def generate(inputs, deps) -> Generated:
    request = inputs['request']
    run_dir = deps.run_dir
    task = read_task(run_dir / 'input')
    retrieval = run_dir / 'retrieval.json'  # written by the retrieve stage; without it every document goes in full
    messages = build_messages(task, excerpts(task, read_json(retrieval)) if retrieval.is_file() else None)
    write_json(run_dir / 'prompt.json', messages)
    (run_dir / 'prompt.md').write_text(as_markdown(messages), encoding='utf-8')
    for stale in ('answer.md', 'policy.rego', 'check.json', 'citations.json'):  # nor the previous answer, nor its verification
        (run_dir / stale).unlink(missing_ok=True)
    shutil.rmtree(run_dir / 'turns', ignore_errors=True)
    if request.dry_run:
        return Generated(dry_run=True)

    provider = providers.make(request.provider)
    result = Generated(dry_run=False)
    for turn in range(1, MAX_TURNS + 1):
        turn_dir = run_dir / 'turns' / f'{turn:02d}'
        turn_dir.mkdir(parents=True)
        write_json(turn_dir / 'prompt.json', messages)
        reply = ask(provider, messages, turn_dir)
        problem = feedback(task, reply.text)
        write_json(turn_dir / 'check.json', {'passed': problem is None, 'feedback': problem})
        result.turns, result.model, result.stop, result.passed = turn, reply.model, reply.stop, problem is None
        for key, count in reply.usage.items():
            if isinstance(count, int):
                result.usage[key] = result.usage.get(key, 0) + count
        if problem is None:
            break
        result.feedback.append(problem)
        messages = [*messages, {'role': 'assistant', 'content': reply.text}, {'role': 'user', 'content': problem}]

    (run_dir / 'answer.md').write_text(reply.text, encoding='utf-8')
    policy = extract_rego(reply.text)
    if policy is not None:
        (run_dir / 'policy.rego').write_text(policy, encoding='utf-8')
    result.has_policy = policy is not None
    return result


def ask(provider, messages: list[dict], turn_dir: Path) -> providers.Reply:
    """The provider's reply to `messages`, written to turn_dir/answer.md. A provider that streams (has `stream`)
    shows its answer in turn_dir while it writes (see Partial); the partial files go once answer.md is there."""
    if not hasattr(provider, 'stream'):
        reply = provider.complete(messages)
        (turn_dir / 'answer.md').write_text(reply.text, encoding='utf-8')
        return reply
    partial = Partial(turn_dir)
    try:
        reply = provider.stream(messages, partial.on_delta)
        partial.flush()  # the whole answer
        (turn_dir / 'answer.md').write_text(reply.text, encoding='utf-8')
    finally:
        partial.remove()  # also when the provider fails: the run then shows its error, not half an answer
    return reply
