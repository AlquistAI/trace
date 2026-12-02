"""Provider openai: any OpenAI-compatible chat completions endpoint.

LLM_BASE_URL   e.g. http://localhost:8000/v1 for vLLM, or a router; unset = api.openai.com
LLM_API_KEY    the key of that endpoint (falls back to OPENAI_API_KEY)
LLM_MODEL      the model name the endpoint knows
LLM_TIMEOUT    seconds to wait for one answer (default 1800: local models that think can take many minutes)

The answer is streamed: `stream` hands each piece of it to a callback as it arrives, together with any reasoning a
server sends apart from the answer (vLLM's `reasoning_content`); hosted APIs that hide the reasoning send none.
"""

from __future__ import annotations

import os
from collections.abc import Callable

from . import ProviderError, Reply, setting


class OpenAIProvider:
    def __init__(self, model: str | None = None, base_url: str | None = None, api_key: str | None = None, temperature: float | None = None, **_):
        import openai

        self.model = setting('LLM_MODEL', model)
        base_url = setting('LLM_BASE_URL', base_url, required=False)
        key = setting('LLM_API_KEY', api_key, required=False) or os.environ.get('OPENAI_API_KEY')
        if not key and not base_url:
            raise ProviderError('LLM_API_KEY is not set (only a custom LLM_BASE_URL, e.g. a local server, may go without one)')
        timeout = float(setting('LLM_TIMEOUT', required=False) or 1800)
        self.client = openai.OpenAI(base_url=base_url, api_key=key or 'none', timeout=timeout, max_retries=1)
        self.temperature = temperature

    def complete(self, messages: list[dict]) -> Reply:
        return self.stream(messages, lambda answer, reasoning: None)

    def stream(self, messages: list[dict], on_delta: Callable[[str, str], None]) -> Reply:
        """The reply to `messages`; `on_delta(answer, reasoning)` gets the new text of each as it arrives."""
        extra = {} if self.temperature is None else {'temperature': self.temperature}
        chunks = self.client.chat.completions.create(
            model=self.model, messages=messages, stream=True, stream_options={'include_usage': True}, **extra
        )
        text, model, stop, usage = [], '', '', {}
        for c in chunks:
            model = c.model or model
            if c.usage:  # the last chunk, with no choices
                usage = {'input_tokens': c.usage.prompt_tokens, 'output_tokens': c.usage.completion_tokens}
            for choice in c.choices[:1]:
                answer, reasoning = choice.delta.content or '', getattr(choice.delta, 'reasoning_content', None) or ''
                if answer or reasoning:
                    text.append(answer)
                    on_delta(answer, reasoning)
                stop = choice.finish_reason or stop
        return Reply(text=''.join(text), model=model, stop=stop, usage=usage)
