# Connecting your LLM

Trace reads its settings from environment variables and from a `.env` file in the working directory: copy
`.env.example` to `.env` and fill it in. Variables already set in the environment win over `.env`. Choose the
provider with `LLM_PROVIDER` or, on the command line, with `--provider`. All settings are in the
[configuration reference](configuration.md).

## OpenAI-compatible (`openai`, the default)

Any chat-completions endpoint: OpenAI itself, a router, or a local server such as vLLM.

```bash
LLM_PROVIDER=openai
LLM_BASE_URL=http://localhost:8001/v1   # leave empty for api.openai.com
LLM_API_KEY=...                         # may stay empty for a local server with a custom LLM_BASE_URL
LLM_MODEL=Qwen/Qwen3-32B
```

Retrieval also embeds the norm text with `text-embedding-3-small` on the same endpoint by default. If your endpoint
has no embedding model, set `TRACE_EMBEDDINGS` to one it has, point `EMBED_BASE_URL`/`EMBED_API_KEY` elsewhere, or
use `TRACE_EMBEDDINGS=none` (keyword search only). When embeddings fail, retrieval falls back to keyword search and
records why in `retrieval.json`.

## Anthropic (`anthropic`)

Set `ANTHROPIC_API_KEY` and `LLM_MODEL`.

## A file (`file`)

No model call: the answer is read from `LLM_ANSWER_FILE`. A policy written elsewhere (by another tool, a person or
an earlier run) then goes through the same checks and review. The file is a model answer: the policy in a
```` ```rego ```` block, with or without prose around it (see `examples/t1_loan_answer.md`).

## Your own provider

A provider is a class with `__init__(**options)` and `complete(messages) -> Reply`. `messages` are OpenAI-style
dicts (`role` system, user or assistant):

```python
from alquist_trace import providers
from alquist_trace.providers import Reply


class MyProvider:
    def __init__(self, **options):
        pass

    def complete(self, messages: list[dict]) -> Reply:
        text = call_my_model(messages)  # your code
        return Reply(text=text, model='my-model', usage={'input_tokens': 0, 'output_tokens': 0})


providers.register('mine', MyProvider)
```

To show its answer in the review web while it is written, a provider can also have
`stream(messages, on_delta) -> Reply`: it calls `on_delta(answer, reasoning)` with each new piece of the answer (and
of any reasoning it gets apart from the answer) as it arrives, and returns the whole reply as `complete` does. The
`openai` provider streams; the others write the answer at the end. A server that rejects `stream_options` gets the
stream without it (the run then has no token counts), and one that rejects streaming gets a plain completion, whose
answer shows at the end; the provider remembers what worked for the later turns.

To make it built in, add one line to `PROVIDERS` in `src/alquist_trace/providers/__init__.py`, e.g.
`'mine': 'mypackage.mine:MyProvider'`. The module is imported only when the provider is used.
