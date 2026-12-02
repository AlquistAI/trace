"""Provider openai: any OpenAI-compatible chat completions endpoint.

LLM_BASE_URL   e.g. http://localhost:8000/v1 for vLLM, or a router; unset = api.openai.com
LLM_API_KEY    the key of that endpoint (falls back to OPENAI_API_KEY)
LLM_MODEL      the model name the endpoint knows
LLM_TIMEOUT    seconds to wait for one answer (default 1800: local models that think can take many minutes)
"""

from __future__ import annotations

import os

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
        extra = {} if self.temperature is None else {'temperature': self.temperature}
        r = self.client.chat.completions.create(model=self.model, messages=messages, **extra)
        u = r.usage
        usage = {'input_tokens': u.prompt_tokens, 'output_tokens': u.completion_tokens} if u else {}
        return Reply(text=r.choices[0].message.content or '', model=r.model, stop=r.choices[0].finish_reason or '', usage=usage)
