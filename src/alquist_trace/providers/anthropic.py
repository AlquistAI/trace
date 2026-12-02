"""Provider anthropic: the Anthropic Messages API (ANTHROPIC_API_KEY, LLM_MODEL). System messages become the
system prompt; the rest of the conversation is passed as it is."""

from __future__ import annotations

from . import Reply, setting

MAX_TOKENS = 32000
USAGE_FIELDS = ('input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')


class AnthropicProvider:
    def __init__(self, model: str | None = None, api_key: str | None = None, max_tokens: int = MAX_TOKENS, **_):
        import anthropic

        self.model = setting('LLM_MODEL', model)
        self.client = anthropic.Anthropic(api_key=setting('ANTHROPIC_API_KEY', api_key, required=False))
        self.max_tokens = max_tokens

    def complete(self, messages: list[dict]) -> Reply:
        system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        turns = [m for m in messages if m['role'] != 'system']
        extra = {'system': system} if system else {}
        with self.client.messages.stream(model=self.model, max_tokens=self.max_tokens, messages=turns, **extra) as stream:
            r = stream.get_final_message()
        text = ''.join(b.text for b in r.content if b.type == 'text')
        return Reply(text=text, model=r.model, stop=r.stop_reason or '', usage={k: getattr(r.usage, k, None) for k in USAGE_FIELDS})
