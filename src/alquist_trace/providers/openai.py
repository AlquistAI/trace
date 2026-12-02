"""Provider openai: any OpenAI-compatible chat completions endpoint.

LLM_BASE_URL   e.g. http://localhost:8000/v1 for vLLM, or a router; unset = api.openai.com
LLM_API_KEY    the key of that endpoint (falls back to OPENAI_API_KEY)
LLM_MODEL      the model name the endpoint knows
LLM_TIMEOUT    seconds to wait for one answer (default 1800: local models that think can take many minutes)

The answer is streamed: `stream` hands each piece of it to a callback as it arrives, together with any reasoning a
server sends apart from the answer (vLLM's `reasoning_content`); hosted APIs that hide the reasoning send none.

Not every server takes the whole of that. One that rejects `stream_options` gets the stream without it (the reply
then has no usage); one that rejects streaming gets a plain completion, whose answer arrives at the end. The provider
remembers what worked, so later turns ask for it straight away.
"""

from __future__ import annotations

import os
from collections.abc import Callable

from . import ProviderError, Reply, setting

# What a request asks for, from the most to the least: a stream with usage, a stream, a plain completion.
VARIANTS = ('stream+usage', 'stream', 'plain')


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
        self.variant = VARIANTS[0]
        self.settled = False  # a request in self.variant has gone through

    def complete(self, messages: list[dict]) -> Reply:
        return self.stream(messages, lambda answer, reasoning: None)

    def stream(self, messages: list[dict], on_delta: Callable[[str, str], None]) -> Reply:
        """The reply to `messages`; `on_delta(answer, reasoning)` gets the new text of each as it arrives."""
        while True:
            try:
                reply = self._request(self.variant, messages, on_delta)
            except Exception as e:
                if not self._rejects_variant(e):
                    raise
                self.variant = VARIANTS[VARIANTS.index(self.variant) + 1]
                continue
            self.settled = True
            return reply

    def _rejects_variant(self, error: Exception) -> bool:
        """Whether `error` is the server turning down what self.variant asks for, so a lesser variant may do."""
        import openai

        if self.variant == VARIANTS[-1] or not isinstance(error, openai.APIStatusError) or error.status_code not in (400, 422):
            return False
        message = str(error).lower()
        if self.variant == 'stream+usage':
            return 'stream_options' in message or 'include_usage' in message or (error.status_code == 400 and not self.settled)
        return 'stream' in message or not self.settled

    def _request(self, variant: str, messages: list[dict], on_delta: Callable[[str, str], None]) -> Reply:
        extra = {} if self.temperature is None else {'temperature': self.temperature}
        if variant == 'plain':
            r = self.client.chat.completions.create(model=self.model, messages=messages, **extra)
            usage = {'input_tokens': r.usage.prompt_tokens, 'output_tokens': r.usage.completion_tokens} if r.usage else {}
            choice = r.choices[0]
            return Reply(text=choice.message.content or '', model=r.model, stop=choice.finish_reason or '', usage=usage)
        if variant == 'stream+usage':
            extra['stream_options'] = {'include_usage': True}
        chunks = self.client.chat.completions.create(model=self.model, messages=messages, stream=True, **extra)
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
